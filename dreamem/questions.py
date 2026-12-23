"""The night's questions and the protocol of an answer.

A question goes ``generated`` (the pass wrote it) → ``shown`` (``dreamem show`` printed it to a session) →
``decided`` (``dreamem decide``: the person's answer) → ``applied`` (``dreamem applied``: the memory tool call it needs
succeeded) — or ``failed`` (the call was refused: the fact changed since it was shown; the question comes back).

The engine's cooldowns follow the answers, not the showing:

- before the next pass, every question of the last night that was not decided has its cooldown mark removed from the
  engine's state (``seen.json`` buckets, ``asked.json`` for notes), so it is asked again;
- a night with at least one decision is handed to the engine as acknowledged, with an answer naming the decided
  "merge?" numbers (``D-17``) — the engine keeps the marks of an acknowledged night and reopens a merge question whose
  number the answer does not name; a night with none is not acknowledged, and the engine reopens all of it itself.

An answer never changes memory by itself: it says which memory tool call the agent makes (and what it must check
first). Only ``reject`` and ``not-duplicates`` write — the engine's reject list and proposals, in the profile's state.

An answer is the person's, or the review agent's own (0.9.0, ``by_agent``: what it checked). The agent may close only
what a check can settle and a store can undo (``AGENT_ANSWERS``); its "it holds" writes nothing to memory — it is not
the person's confirmation — and rests the text in ``agent-checked.json`` instead. A question counts as answered for the
engine's rests only once its call succeeded (``settled``).
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

from . import engineapi, providers
from . import said as said_mod
from .providers import holographic
from .providers.base import HISTORY, NOT_DUPLICATES, NOTHING, REJECT
from .fsutil import read_json, write_json

GENERATED, SHOWN, DECIDED, APPLIED, FAILED, DEFERRED = "generated", "shown", "decided", "applied", "failed", "deferred"
GONE = "gone"  # its message is no longer there as it was, or its fact was forgotten: never shown, nothing to answer
OPEN = (GENERATED, SHOWN, FAILED, DEFERRED)
NOT_HELD = ("ended", "merged")  # a fact's head version: its row is over, or left for the fact it was merged into
CLOSED = (DECIDED, APPLIED)

# Asked first: what may be wrong in memory now, then what may be missing, then the notes.
ORDER = ("unbacked", "duplicate", "external_duplicate", "said_otherwise", "conflict", "outcome", "fact_decay", "review", "new_fact", "promotion", "confirm", "trust_feedback",
         "note_duplicate", "note_decay", "new_candidate", "exchange")
NOTE_KEYS = ("id", "project", "path", "name", "sha256")
BUCKET = {"duplicate": "duplicate_pairs", "conflict": "conflicts", "fact_decay": "fact_decays", "review": "promotions",
          "new_fact": "new_facts", "promotion": "promotions", "confirm": "confirm", "trust_feedback": "trust_feedback"}


# The answers each section takes and the call each makes are the store's own (``providers``); holographic-memory's
# table, the reference, is kept here under its old name.
ANSWERS = holographic.ANSWERS
LATER = "later"  # any section: not now, ask again tomorrow

PERSON, AGENT = "person", "agent"  # who answered (``by``); a question decided before 0.9.0 names nobody
# What the review agent may close on its own check (Anton, 16.11 and 26.11.2026: a technical fact — a version, a path,
# a config, the state of code or a server — the agent checks and confirms or corrects by the result, whoever stored
# it; two facts it compared and found no contradiction in, it merges). Which facts are technical is the skill's rule:
# nothing here tells a version from a preference. Never: forget, reject, no, wrong (a correction leaves no past), a
# promotion or a confirmation (their point is the person's word), a new candidate (judged as before), a note's
# deletion or a rewrite of one.
AGENT_ANSWERS = {
    "duplicate": {"yes", "not-duplicates"},
    "external_duplicate": {"drop-copy", "keep-both"},
    "note_duplicate": {"drop-note", "keep-both"},
    "conflict": {"keep", "changed", "outdated"},
    "said_otherwise": {"keep", "changed", "outdated"},
    "fact_decay": {"keep", "changed", "outdated"},
    "outcome": {"keep", "changed", "outdated"},
    "review": {"yes", "changed", "outdated"},
    "new_fact": {"yes", "changed", "outdated"},
    "note_decay": {"keep"},
}
HOLDS = ("keep", "yes")             # the agent's "it holds": no memory call, a rest in AGENT_FILE
# Only in a store that keeps the old text (the person can see and revert it). The fact's version is read again right
# before the call (review.decide): a fact changed since the night is not rewritten on a check of its old text.
REWRITES = ("changed", "outdated")
VERIFIED_CHARS = 300
AGENT_FILE = "agent-checked.json"  # in a profile's state: texts the agent checked (digests, ids — no words)
AGENT_REST_DAYS = 30
# The sections a rest silences: not outcome, a new report of an answer gone wrong is new (the agent's answer to one is
# recorded all the same: the text it gave must not come back as a new fact).
RESTING = ("conflict", "fact_decay", "review", "new_fact")


def _flat(text) -> str:
    """The text with its spaces evened out — case and every word kept: `/srv/API` is not `/srv/api`."""
    return " ".join(str(text or "").split())


def same_text(a, b) -> bool:
    """Whether two texts say exactly the same: the only copy deleted where no old text is kept (an MCP observation, a
    Claude Code note)."""
    return bool(_flat(a)) and _flat(a) == _flat(b)


def _agent_may(q: dict, answer: str, writer, text: str | None = None) -> None:
    """Raise unless the review agent may give *answer* to *q* on its own check."""
    section = q.get("section")
    person = f"{q.get('qid')}: only the person can answer {section} with '{answer}'"
    if answer not in AGENT_ANSWERS.get(section, ()):
        raise ValueError(person)
    if answer in REWRITES and HISTORY not in writer.capabilities:
        raise ValueError(f"{person}: {writer.title or writer.name} keeps no old text")
    if section == "duplicate" and answer == "yes" and not text and (q.get("copy") or {}).get("covered") is False:
        # A merge keeps the first text: what only the second says would leave memory. The agent gives the text that
        # holds both (--text), or the second one's.
        extra = ", ".join((q.get("copy") or {}).get("extra_words") or [])
        raise ValueError(f"{q.get('qid')}: the second fact has words the first lacks ({extra}); merge with --text \"the "
                         "text that keeps both\"")
    if answer == "drop-copy" and not same_text(q["copy"].get("content"), q["keep"].get("content")):
        raise ValueError(f"{person}: the two texts are not the same word for word")
    if answer == "drop-note":
        kept = q.get("other_content") if q.get("other") else (q.get("fact") or {}).get("content")
        if not same_text(q.get("content"), kept):
            raise ValueError(f"{person}: the note is not the same text as what is kept")


def _same_text(item: dict, current) -> bool:
    """Whether the text the night judged is the current version's. An item the engine cut (200 characters) or hid
    carries the fingerprint of its whole text; the rest are compared whole. A prefix is never enough: a change past
    the cut is a change (Codex review of 0.2.0)."""
    if current is None:
        return True
    if item.get("fingerprint"):
        return item["fingerprint"] == engineapi.fingerprint(current)
    return (item.get("content") or "") == current


def _seen_key(item: dict) -> str:
    return item.get("fingerprint") or engineapi.fingerprint(item.get("content") or "")


def build(result: dict, *, store: str | None, facts: dict, notes_index: dict, coverage_ok: bool,
          max_questions: int, profile: str, night_tag: str | None = None, went_wrong: list[dict] | None = None,
          answered: set | None = None, rejected: set | None = None,
          candidates: list[dict] | None = None, provider=None, note_pairs: list[dict] | None = None,
          notes: list | None = None, external_pairs: list[dict] | None = None,
          checked: set | None = None, unbacked: list[dict] | None = None,
          exchange: list[dict] | None = None, said: list[dict] | None = None) -> tuple[list[dict], dict]:
    # Question ids carry the night: an answer meant for "Q1" of one night never lands on "Q1" of the next. The tag is
    # the caller's (unique per published night; two nights may share a `generated_at` second).
    night = night_tag or hashlib.sha1(str(result.get("generated_at") or "").encode("utf-8")).hexdigest()[:4]
    """The night's questions from the engine's JSON, and what was left out and why."""
    qs: list[dict] = []
    skipped: dict[str, int] = {}
    provider = provider or providers.get(None, store)

    def skip(why):
        skipped[why] = skipped.get(why, 0) + 1

    def fact_q(section, item, **extra):
        fid = item.get("fact_id")
        state = facts.get(int(fid)) if str(fid).isdigit() else None
        if state is not None and state.get("status") in NOT_HELD:
            skip("ended_since")  # it no longer holds, by the person's own answer or an agent's: nothing to ask
            return
        if state is not None and not _same_text(item, state.get("content")):
            # Changed by another session while the night ran: the version read now is not the text the night
            # judged. Asked about tomorrow, with the text and the version that go together.
            skip("changed_during_pass")
            return
        if section in RESTING and checked and rest_key(
                fid, (state or {}).get("content") or item.get("content"),
                extra.get("conflicts") if section == "conflict" else None) in checked:
            skip("agent_checked")  # the agent checked this very text (against this very contradiction) lately
            return
        q = {"section": section, "bucket": BUCKET[section], "seen_key": _seen_key(item), "fact_id": fid,
             "version_id": (state or {}).get("version_id"), "origin": (state or {}).get("origin"),
             "content": item.get("content"), "why": item.get("why"), "store": store}
        if (state or {}).get("locator") is not None:
            q["locator"] = state["locator"]  # where the fact lives in its system (no numeric id there)
        q.update(extra)
        qs.append(q)

    for item in result.get("duplicate_pairs") or []:
        qs.append({"section": "duplicate", "bucket": "duplicate_pairs", "seen_key": None, "proposal": item["proposal"],
                   "keep": item["keep"], "copy": item["copy"], "keywords_after": item.get("keywords_after"),
                   "why": item.get("why"), "store": item.get("store") or store})
    for pair in external_pairs or []:
        qs.append({"section": "external_duplicate", "bucket": None, "seen_key": None, "pair": pair["key"],
                   "keep": pair["keep"], "copy": pair["copy"], "store": store})
    for item in result.get("conflicts") or []:
        fact_q("conflict", item, conflicts=item.get("conflicts"))
    for item in said or []:
        state = facts.get(int(item["fact_id"])) or {}
        if state.get("content") is None or state.get("status") in NOT_HELD:
            continue  # ended or forgotten while the night ran
        if said_mod.pair_key(state["content"], item["clause"]) != item["pair"]:
            skip("changed_during_pass")
            continue
        qs.append({"section": "said_otherwise", "bucket": None, "seen_key": None, "fact_id": item["fact_id"],
                   "version_id": state.get("version_id"), "origin": state.get("origin"), "content": state["content"],
                   "store": store, "pair": item["pair"], "ref": item["ref"], "clause": item["clause"]})
    for item in went_wrong or []:
        state = facts.get(int(item["fact_id"]))
        if all((item["fact_id"], e) in (answered or ()) or (None, e) in (answered or ()) for e in item["events"]):
            skip("outcome:answered")
        elif state is None or state.get("content") is None or state.get("status") in NOT_HELD:
            skip("outcome:gone")  # ended, merged into another or forgotten since
        elif state.get("version_id") != item["version_id"]:
            skip("outcome:changed_since")  # changed after the answer went wrong: the problem is likely handled
        elif engineapi.fingerprint(state["content"]) in (rejected or set()):
            skip("outcome:rejected")
        elif engineapi.classify(state["content"]):
            skip("outcome:unsafe")  # a secret or an instruction to an agent: quarantined, as in every other section
        else:
            correction = item.get("correction")
            if correction and engineapi.classify(correction):
                correction = None  # a secret or an instruction to an agent in the agent's line: not shown
            qs.append({"section": "outcome", "bucket": None, "seen_key": None, "fact_id": item["fact_id"],
                       "version_id": state.get("version_id"), "origin": state.get("origin"),
                       "content": state["content"], "store": store,
                       "outcome": {"events": item["events"], "named": item["named"], "attempts": item["attempts"],
                                   "last_at": item["last_at"], "correction": correction}})
    for item in result.get("fact_decays") or []:
        if not coverage_ok:
            skip("fact_decay:coverage")
            continue
        if not provider.can_decay():
            skip("fact_decay:no_retrievals")  # nothing tells "nobody used it" from "nobody needed it yet"
            continue
        fact_q("fact_decay", item)
    for item in result.get("promotions") or []:
        state = facts.get(int(item["fact_id"])) if str(item.get("fact_id")).isdigit() else None
        origin = (state or {}).get("origin")
        if origin is None:
            # Without a known origin the engine lets corroboration alone decide; here a person decides.
            fact_q("review", item, days=item.get("ref_days"), mentions=item.get("mentions"))
        else:
            fact_q("promotion", item, days=item.get("ref_days"), mentions=item.get("mentions"))
    for item in result.get("new_facts") or []:
        state = facts.get(int(item["fact_id"])) if str(item.get("fact_id")).isdigit() else None
        if (state or {}).get("origin") in ("said", "confirmed"):
            skip("new_fact:person_stands_behind")
            continue
        fact_q("new_fact", item)
    for item in result.get("confirm") or []:
        fact_q("confirm", item, days=item.get("days"))
    for item in result.get("trust_feedback") or []:
        fact_q("trust_feedback", item)
    for item in result.get("md_decays") or []:
        if not coverage_ok:
            skip("note_decay:coverage")
            continue
        note = notes_index.get(int(item["index"])) if "index" in item else None
        if note is None:
            skip("note_decay:unmapped")
            continue
        # The engine's entry is the start of the note (or a line that says it is hidden: a secret, an instruction). An
        # answer deletes or replaces the whole note, so the question holds all of it.
        entry, whole = item.get("entry") or "", note.get("text") or ""
        qs.append({"section": "note_decay", "bucket": None, "seen_key": None, "entry_key": note["entry_key"],
                   "note": {k: note.get(k) for k in NOTE_KEYS}, "content": whole if whole.startswith(entry) else entry, "whole": True,
                   "why": item.get("reason"), "last_mention_days": item.get("last_mention_days")})
    for pair in note_pairs or []:
        a = pair["note"]
        other = pair.get("other_note")
        q = {"section": "note_duplicate", "bucket": None, "seen_key": None, "pair": pair["key"],
             "note": {k: getattr(a, k) for k in NOTE_KEYS}, "content": a.text}
        if other is not None:
            q.update(other={k: getattr(other, k) for k in NOTE_KEYS}, other_content=other.text)
        else:
            q.update(fact=pair["fact"], store=store)
        qs.append(q)
    for q in qs:  # a conflict with a Claude Code note: the note may be what no longer holds
        if q["section"] == "conflict" and notes:
            note = note_of(q.get("conflicts") or [], notes)
            if note is not None:
                q.update(note={k: getattr(note, k) for k in NOTE_KEYS}, note_content=note.text, whole=True)
    for item in unbacked or []:  # an answer recorded as the person's with no message or pick of theirs near it
        qs.append({"section": "unbacked", "bucket": None, "seen_key": None, "fact_id": item.get("fact_id"),
                   "about": item["about"], "store": store})
    for item in candidates or []:  # references and digests only: the review reads the words again
        qs.append({"section": "new_candidate", "bucket": None, "seen_key": None, "ref": item["ref"],
                   "clause": item["clause"], "days": item["days"], "store": store})
    for item in exchange or []:  # counts and the pair's name only: the review shows the facts with holomem
        qs.append({"section": "exchange", "bucket": None, "seen_key": None, "pair": item["pair"],
                   "send": item["send"], "move": item["move"]})
    for q in qs:  # what was merged into the fact by tonight: a forget is asked for with these and no others
        copies = (facts.get(q["fact_id"]) or {}).get("copies") if isinstance(q.get("fact_id"), int) else None
        if copies:
            q["copies"] = copies
    qs.sort(key=lambda q: ORDER.index(q["section"]))
    # One question about a fact a night: a pair may hold a fact that is also new or said again, and the engine may offer a fact both as "people keep saying it" and as "said again
    # on different days". The first by ORDER is asked; the other waits (deferred: it comes back if not answered).
    first_of: dict = {}
    shown = 0
    for i, q in enumerate(qs, 1):
        q["qid"] = f"Q{i}-{night}"
        q["profile"] = profile
        if q["section"] not in ("note_decay", "note_duplicate"):
            q["provider"] = provider.name
        q["answer"] = None
        if q["section"] in ("new_candidate", "exchange"):
            q["status"] = GENERATED  # outside max_questions: one candidate is asked at most; an exchange is one pair's
            continue
        # A pair holds both its facts: after the merge an answer about either would land on another text. An answer to
        # check (unbacked) and a note's copy hold no question back.
        about = [] if q["section"] in ("unbacked", "note_duplicate") else sorted(fact_ids(q))
        taken = next((first_of[f] for f in about if f in first_of), None)
        if taken is not None:
            q["status"], q["same_fact_as"] = DEFERRED, taken
            skipped["same_fact"] = skipped.get("same_fact", 0) + 1
            continue
        first_of.update(dict.fromkeys(about, q["qid"]))
        shown += 1
        q["status"] = GENERATED if shown <= max_questions else DEFERRED
    return qs, skipped


def note_of(hits: list[dict], notes: list):
    """The Claude Code note a conflict was found in: the engine compares whole notes and names the one by the digest of
    its text. Never by the preview: two notes may start alike, and the answer edits the file (review of 2026-12-23).
    An entry that is hidden, or is not a note, has none."""
    by_digest = {engineapi.entry_digest(n.text): n for n in reversed(notes)}
    return next((by_digest[h["entry_digest"]] for h in hits if h.get("entry_digest") in by_digest), None)


PAIRS_FILE = "note-pairs.json"  # in a profile's state: pairs of notes a person kept both of (digests only)


def pair_key(a: str, b: str) -> str:
    return hashlib.sha256("\x00".join(sorted([entry_key(a), entry_key(b)])).encode("utf-8")).hexdigest()[:32]


def pair_rests(state_dir: Path, key: str) -> bool:
    data = read_json(state_dir / PAIRS_FILE, {})
    return isinstance(data, dict) and key in data


def answer_pair(state_dir: Path, q: dict, answered: bool) -> None:
    """Record (or, on undo, drop) a "keep both": the same two texts are not offered again."""
    if q.get("section") not in ("note_duplicate", "external_duplicate") or not q.get("pair"):
        return
    data = read_json(state_dir / PAIRS_FILE, {}) or {}
    data = data if isinstance(data, dict) else {}
    if answered and q.get("answer") == "keep-both":
        data[q["pair"]] = {"at": datetime.now().astimezone().isoformat(timespec="seconds")}
    else:
        data.pop(q["pair"], None)
    write_json(state_dir / PAIRS_FILE, data)


def fact_ids(q: dict) -> set[int]:
    """Every fact a question names: its own, a merge's two, a note's duplicate."""
    ids = {q.get("fact_id")} | {(q.get(s) or {}).get("fact_id") for s in ("keep", "copy", "fact")}
    return {i for i in ids if isinstance(i, int)}


# -- between nights ------------------------------------------------------------------------------------------------


def entry_key(entry: str) -> str:
    return engineapi.entry_key(entry)


def open_sections(qs: list[dict]) -> dict[str, int]:
    """Open questions by section, as the session line counts them: the candidates as one (one is asked at most)."""
    sections: dict[str, int] = {}
    for q in qs:
        if q["status"] in OPEN and q["status"] != DEFERRED:
            sections[q["section"]] = sections.get(q["section"], 0) + 1
    if sections.get("new_candidate"):
        sections["new_candidate"] = 1
    return sections


CANDIDATES_FILE = "candidates.json"  # in a profile's state: clause digests a person answered about
CANDIDATE_REST_DAYS = 30


def candidate_rests(state_dir: Path, clause: str) -> bool:
    """Whether the clause with this digest is not to be offered: answered for good, or "no" less than
    CANDIDATE_REST_DAYS ago."""
    data = read_json(state_dir / CANDIDATES_FILE, {})
    rec = data.get(clause) if isinstance(data, dict) else None
    if not isinstance(rec, dict):
        return False
    if rec.get("answer") != "no":
        return True
    at = _stamp(rec.get("at"))
    return at is not None and (datetime.now().astimezone() - at).days < CANDIDATE_REST_DAYS


def answer_candidate(state_dir: Path, q: dict, answered: bool) -> None:
    """Record (or, on undo, drop) the answer about a candidate's clause — its digest, never its words."""
    if q.get("section") != "new_candidate" or not q.get("clause"):
        return
    data = read_json(state_dir / CANDIDATES_FILE, {}) or {}
    data = data if isinstance(data, dict) else {}
    if answered:
        data[q["clause"]] = {"answer": q.get("answer"), "at": datetime.now().astimezone().isoformat(timespec="seconds")}
    else:
        data.pop(q["clause"], None)
    write_json(state_dir / CANDIDATES_FILE, data)


OUTCOMES_FILE = "outcomes.json"  # in a profile's state: journal events a person has answered about


def outcomes_answered(state_dir: Path) -> set:
    """{(fact_id, event)}: one report may name several facts, and each is its own question. (None, event): a record
    of 0.11 and before, which kept the event only."""
    data = read_json(state_dir / OUTCOMES_FILE, {}) or {}
    return {(f, e) for e, rec in (data.items() if isinstance(data, dict) else ())
            for f in (rec.get("facts") if isinstance(rec, dict) else None) or [None]}


def answer_outcomes(state_dir: Path, q: dict, answered: bool) -> None:
    """Record (or, on undo, drop) the journal events an ``outcome`` question was about: an event a person answered is
    not asked about again; a new one about the same fact is."""
    events = (q.get("outcome") or {}).get("events") or []
    if q.get("section") != "outcome" or not events:
        return
    data = read_json(state_dir / OUTCOMES_FILE, {}) or {}
    data = data if isinstance(data, dict) else {}
    for e in events:
        facts = set((data.get(e) or {}).get("facts") or []) - {q["fact_id"]}
        if answered:
            data[e] = {"qid": q["qid"], "answer": q.get("answer"), "at": q.get("decided_at"),
                       "facts": sorted(facts | {q["fact_id"]})}
        elif facts:
            data[e]["facts"] = sorted(facts)
        else:
            data.pop(e, None)
    write_json(state_dir / OUTCOMES_FILE, data)


def rest_key(fact_id, text: str, conflicts=None) -> str:
    """The key of a rest the review agent earned: the fact, its exact text and — for a conflict — what it was set
    against: the memory entry (cut to 160 characters by the engine) and the numbers and negations that differ, which
    may stand past the cut. Another version, another text or a new contradiction is another key: asked again."""
    sides = sorted(json.dumps({k: v for k, v in c.items() if k != "entry_digest"}, sort_keys=True, ensure_ascii=False)
                   for c in conflicts or [])
    raw = "\x00".join([str(fact_id), str(text or ""), *sides])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def _rests(state_dir: Path) -> dict:
    data = read_json(state_dir / AGENT_FILE, {}) or {}
    return data if isinstance(data, dict) else {}


def _fresh(rec, now, days=AGENT_REST_DAYS) -> bool:
    at = _stamp(rec.get("at")) if isinstance(rec, dict) else None
    return at is not None and (now - at).days < days


def agent_checked(state_dir: Path, days: int = AGENT_REST_DAYS) -> set:
    """Keys (``rest_key``) of what the review agent checked within *days*: a question about one is not asked."""
    now = datetime.now().astimezone()
    return {k for k, rec in _rests(state_dir).items() if _fresh(rec, now, days)}


def note_agent_check(state_dir: Path, q: dict, on: bool) -> None:
    """Record (``on``: its answer is settled) or drop (undo, failed) the rest of the review agent's own answer about a
    fact: its "it holds" or the new text it gave — not an "outdated" (the fact no longer holds: nothing to ask). The
    key and the fact's id only, never the words or the check (they may quote the fact); rests past their days go. A
    merge with the text that keeps both rests that text of the fact that stays."""
    merged = q.get("section") == "duplicate" and q.get("answer") == "yes" and q.get("text")
    fid = holographic.sides(q, q["text"])[0].get("fact_id") if merged else q.get("fact_id")
    if q.get("by") != AGENT or (
            q.get("section") not in (*RESTING, "outcome", "said_otherwise") and not merged) or fid is None:
        return
    now = datetime.now().astimezone()
    data = {k: rec for k, rec in _rests(state_dir).items() if _fresh(rec, now) and rec.get("qid") != q.get("qid")}
    text = q.get("text") if q.get("answer") == "changed" or merged else \
        q.get("content") if q.get("answer") in HOLDS else None
    if on and text:
        data[rest_key(fid, text, q.get("conflicts") if q.get("section") == "conflict" else None)] = {
            "fact_id": fid, "qid": q["qid"], "at": now.isoformat(timespec="seconds")}
    write_json(state_dir / AGENT_FILE, data)


def drop_rests(state_dir: Path, fact_ids: set) -> int:
    """After a forget: the rests of the forgotten facts go too (their key is a digest of the text). How many."""
    data = _rests(state_dir)
    keep = {k: rec for k, rec in data.items() if not (isinstance(rec, dict) and rec.get("fact_id") in fact_ids)}
    if len(keep) != len(data):
        write_json(state_dir / AGENT_FILE, keep)
    return len(data) - len(keep)


def settled(q: dict) -> bool:
    """Answered for good: its memory call succeeded, or it needed none. A decided call that was never made (the
    session ended, the store refused) is not: its question comes back."""
    return q.get("status") == APPLIED or (q.get("status") == DECIDED and not to_apply(q))


def _stamp(value):
    try:
        when = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    return when if when.tzinfo else when.astimezone()


def reopen_undecided(state_dir: Path, previous: dict | None) -> dict:
    """Keep only the rests a person earned. A cooldown mark of the engine stays when it predates the last published
    night, or belongs to a question of that night the person decided; every other one goes — the marks of questions
    left open, of items the night held back (partial coverage, the same fact twice) and of a night that died before it
    was published (its marks are newer than the last published one). Returns the counts of marks removed."""
    out = {"seen": 0, "asked": 0}
    seen_path, asked_path = state_dir / "seen.json", state_dir / "asked.json"
    seen = read_json(seen_path, {}) or {}
    asked = read_json(asked_path, {}) or {}
    published = _stamp((previous or {}).get("generated_at"))
    decided = [q for q in (previous or {}).get("questions") or [] if settled(q)]
    for q in (previous or {}).get("questions") or []:
        if q.get("section") == "outcome" and q.get("status") in CLOSED and not settled(q):
            answer_outcomes(state_dir, q, False)  # decided under 0.8, its call never made: the reports stay open
    keep_seen = {(q.get("bucket"), q.get("seen_key")) for q in decided if q.get("seen_key")}
    keep_pairs = {q.get("proposal") for q in decided if q.get("section") == "duplicate"}
    keep_asked = {q.get("entry_key") for q in decided if q.get("section") == "note_decay"}

    def earned(record) -> bool:
        at = _stamp(record.get("at")) if isinstance(record, dict) else None
        return at is None or (published is not None and at < published)

    for bucket, records in seen.items():
        if bucket.startswith("_") or bucket == "dup_not" or not isinstance(records, dict):
            continue
        for key in list(records):
            rec = records[key]
            if earned(rec) or (bucket, key) in keep_seen or (
                    bucket == "duplicate_pairs" and isinstance(rec, dict) and rec.get("proposal") in keep_pairs):
                continue
            records.pop(key)
            out["seen"] += 1
    for key in list(asked):
        if earned(asked[key]) or key in keep_asked:
            continue
        asked.pop(key)
        out["asked"] += 1
    if out["seen"]:
        write_json(seen_path, seen)
    if out["asked"]:
        write_json(asked_path, asked)
    return out


UNBACKED_WINDOW = 20 * 60  # seconds before an answer in which the person's own message is looked for
UNBACKED_DAYS = 30  # a check put off by partial coverage is dropped after them


def _not_mine(q: dict, text: str | None):
    """"Not my answer": what it did is undone where the store can (a change, a correction, an end); anything else cannot
    be undone by a call."""
    return providers.for_question(q).undo_call(q.get("about") or {}, q.get("fact_id"))


UNBACKED = {"mine": NOTHING, "not-mine": _not_mine}  # only the person answers (not in AGENT_ANSWERS)
# The fact bridge («мост», ``exchange``): the session keeps the unimportant back and the person's one answer per shown
# batch is recorded by `holomem bridge resolve` in the review; this question closes when they went through what they
# wanted to. Only the person (not in AGENT_ANSWERS).
EXCHANGE = {"done": NOTHING}


def unbacked_answers(previous: dict | None, times: list[float], sessions_complete: bool, since: float,
                     gone: set) -> tuple[list[dict], list[dict]]:
    """Answers of the last night recorded as the person's (``by: person``) with no message of the person's read
    within UNBACKED_WINDOW before them — dreamem cannot tell the person from the agent when an answer is recorded,
    so it looks afterwards (0.9.1). Open checks of that night are carried on. Returns the items and the answers not
    checked because the sessions were read only in part (a message may be in what was not read): the night keeps them
    as ``unaudited`` (ids and dates) for the first one that reads everything. Neither holds an answer about a fact
    *gone* since, nor one so old that messages before it are no longer read (*since*: where the reading starts)."""
    import bisect

    items, waiting = [], list((previous or {}).get("unaudited") or [])
    stamps = sorted(times)
    oldest = max(since, datetime.now().timestamp() - UNBACKED_DAYS * 86400) + UNBACKED_WINDOW

    def backed(at) -> bool:
        """The person wrote, or picked an answer, in the 20 minutes before *at* or the minute after it."""
        t = at.timestamp()
        i = bisect.bisect_left(stamps, t - UNBACKED_WINDOW)
        return i < len(stamps) and stamps[i] <= t + 60

    for q in (previous or {}).get("questions") or []:
        if q.get("section") == "unbacked":
            if q.get("status") in OPEN:
                at = _stamp((q.get("about") or {}).get("decided_at"))
                if sessions_complete and at is not None and backed(at):
                    continue  # an older reader missed what backs it (0.9.3 read no picks): not asked again
                items.append({"about": q["about"], "fact_id": q.get("fact_id")})
            continue
        if q.get("by") != PERSON or not settled(q):  # a call never made changed nothing: it comes back anyway
            continue
        ids = sorted(fact_ids(q))
        waiting.append({"fact_id": (q.get("keep") or {}).get("fact_id") or (ids[0] if ids else None),
                        "about": {"qid": q["qid"], "night": previous.get("generated_at"), "section": q.get("section"),
                                  "answer": q.get("answer"), "decided_at": q.get("decided_at"),
                                  **({"version_id": q["left_version"]} if q.get("left_version") is not None else {})}})
    put_off = []
    for item in waiting:
        at = _stamp(item["about"]["decided_at"])
        if at is None or at.timestamp() < oldest:
            continue
        if not sessions_complete:
            put_off.append(item)
        elif not backed(at):  # else the person wrote just before (or as) it was recorded
            items.append(item)
    return tuple([i for i in found if i["fact_id"] not in gone] for found in (items, put_off))


def acks_for(state_dir: Path, previous: dict | None) -> dict | None:
    """{generated_at: [answer]} for the engine, or None: only for the night the engine last published (its
    ``_pending``) and only when a person decided at least one of its questions."""
    if not previous:
        return None
    pending = (read_json(state_dir / "seen.json", {}) or {}).get("_pending") or {}
    generated = previous.get("generated_at")
    if not generated or pending.get("generated_at") != generated:
        return None
    decided = [q for q in previous.get("questions") or [] if settled(q)]
    if not decided:
        return None
    named = [q["proposal"] for q in decided if q.get("section") == "duplicate"]
    said = [f"{q['qid']} {q.get('answer')}" for q in decided if q.get("by") != AGENT]
    checked = [f"{q['qid']} {q.get('answer')}" for q in decided if q.get("by") == AGENT]
    answer = " ".join(f"{head}: {', '.join(parts)}." for head, parts in
                      (("Answered by the person", said), ("Closed by the agent on its own check", checked)) if parts)
    if named:
        answer += " Merge proposals answered: " + ", ".join(named) + "."
    return {generated: [answer]}


# -- the review ----------------------------------------------------------------------------------------------------


def find(doc: dict, qid: str) -> dict:
    """The question with exactly this id (night tag included)."""
    qid = qid.strip()
    for q in doc.get("questions") or []:
        if q["qid"].lower() == qid.lower():
            return q
    raise KeyError(f"no question {qid} in the night of {doc.get('generated_at')}")


def answers(q: dict) -> dict:
    if q.get("section") == "unbacked":
        return UNBACKED
    if q.get("section") == "exchange":
        return EXCHANGE
    """{answer: action} a question takes: what its store can carry out (``later`` is always taken too)."""
    return providers.for_question(q).answers(q["section"])


def decide(q: dict, answer: str, text: str | None = None, by_agent: str | None = None) -> dict:
    """Record the person's *answer*; returns what to do: ``{"call": {...}, "check": {...}}`` for a memory tool call
    (``"calls"``: several, in that order; ``"edit"``: a change of a file the agent makes; ``"fallback"``: the same call
    for an older store that refuses an argument it does not know), ``{"local": "reject" |
    "not-duplicates"}`` for the engine's reject list, ``{}`` when nothing is to be done.

    *by_agent*: the review agent answers itself, and this is what it checked. Refused unless ``_agent_may``; its
    "it holds" makes no memory call, and a new text it gives is ``inferred``, not ``said``."""
    answer = answer.strip().lower()
    if q.get("status") == GONE:
        raise ValueError(f"{q['qid']} is gone: its message changed or went since the night; nothing to answer")
    if q.get("section") == "new_candidate" and answer != "save":
        text = None  # only a fact to save is worded; any other text would keep the person's words here
    if q.get("status") in CLOSED:
        raise ValueError(f"{q['qid']} is already {q['status']} ({q.get('answer')}); 'dreamem undo {q['qid']}' first")
    if answer == LATER:
        q["status"], q["answer"] = SHOWN, None
        if q.get("section") == "new_candidate":
            drop_words(q)
        return {}
    writer = providers.for_question(q)
    table = {"unbacked": UNBACKED, "exchange": EXCHANGE}.get(q.get("section")) or writer.answers(q["section"])
    if answer not in table:
        raise ValueError(f"{q['qid']} ({q['section']}) takes: {', '.join([*table, LATER])}")
    if by_agent is not None:
        _agent_may(q, answer, writer, text)
    action = table[answer]
    if by_agent is not None and answer in HOLDS and q.get("section") not in ("duplicate", "new_candidate"):
        action = NOTHING  # not the person's "confirmed", and no trust vote at every check: a rest of our own
    if action is REJECT:
        made, todo = writer.reject_call(q), {"local": REJECT}
    elif action is NOT_DUPLICATES:
        made, todo = None, {"local": NOT_DUPLICATES}
    elif action is NOTHING:
        made, todo = None, {}
    else:
        made, todo = action(q, text), {}  # raises before anything is recorded when the answer lacks its text
    if by_agent is not None:
        for call in made if isinstance(made, list) else [made] if isinstance(made, dict) else []:
            if (call.get("args") or {}).get("origin") == "said":
                call["args"]["origin"] = "inferred"  # the agent's conclusion from its check, not the person's words
    q["answer"], q["text"] = answer, text
    agent_own = q.get("section") == "new_candidate" and answer in ("not-a-fact", "already-stored")
    q["by"] = AGENT if by_agent is not None or agent_own else PERSON
    if by_agent is not None:
        q["verified"] = by_agent
    else:
        q.pop("verified", None)
    q["decided_at"] = datetime.now().astimezone().isoformat(timespec="seconds")
    q["status"] = DECIDED
    for k in ("call", "calls", "edit"):
        q.pop(k, None)
    q["call"] = None
    if q.get("section") == "new_candidate" and answer != "save":
        drop_words(q)  # an earlier save that failed: its error may quote the fact
    if made is None:
        return todo
    if isinstance(made, dict) and "edit" in made:
        q["edit"] = made["edit"]
        return {**todo, "edit": made["edit"], "check": writer.check(q)}
    if isinstance(made, list):
        q.pop("call")
        q["calls"] = [writer.finish(q, c) for c in made]
        return {**todo, "calls": q["calls"], "check": writer.check(q)}
    q["call"] = writer.finish(q, made)
    fallback = writer.fallback(q, q["call"])  # printed, not kept: the record is the call the answer asked for
    if fallback is not None:
        todo["fallback"] = fallback
    return {**todo, "call": q["call"], "check": writer.check(q)}


def to_apply(q: dict) -> bool:
    """Whether a decided question has something for the agent to make: a call, calls or an edit."""
    return bool(q.get("call") or q.get("calls") or q.get("edit"))


def applied(q: dict, result: str | None = None, fact_id: int | None = None, left_version: int | None = None) -> None:
    """*left_version*: the version the call left the fact at, for an undo that touches nothing later."""
    if q.get("status") != DECIDED or not to_apply(q):
        raise ValueError(f"{q['qid']} has no decided call to mark applied (status {q.get('status')})")
    q["status"], q["result"] = APPLIED, result
    if left_version is not None:
        q["left_version"] = left_version
    if (q.get("edit") or {}).get("action") == "delete":
        # The note is gone at the person's word: its text leaves this file too (path and name stay, to say which).
        for k in ("content", "other_content", "note_content", "conflicts", "why"):
            q.pop(k, None)
    if q.get("section") == "new_candidate":
        # The fact now lives in memory; the person's words leave this file: only the new fact's id stays (so a forget
        # can find it), not the text, the call or what the tool answered.
        q["fact_id"] = fact_id
        drop_words(q)


WORDS = ("text", "call", "calls", "edit", "result", "failure", "verified")
# What of a question may hold a forgotten fact's text: removed when the fact is forgotten (or deleted) since. The
# agent's account of its check is among them: it may quote the fact.
FACT_WORDS = ("content", "keep", "copy", "why", "conflicts", "call", "calls", "edit", "text", "result", "note", "outcome",
              "locator", "fact", "other", "other_content", "note_content", "verified")  # what of a candidate may hold words: the fact, the call, tool answers


def drop_words(q: dict) -> None:
    """A candidate that reached its end keeps no words (only the open, approved save may hold its text)."""
    for k in WORDS:
        q.pop(k, None)


def gone(q: dict) -> None:
    q["status"] = GONE
    drop_words(q)


FORGOTTEN = "forgotten"


def forgotten(q: dict) -> bool:
    return q.get("failure") == FORGOTTEN


def forget(q: dict) -> None:
    """The question's fact was forgotten since the night: its words leave, and an open question ends. A decided "forget"
    is carried out: that is what the store shows. Any other answer whose call was not made never will be: it ends too."""
    waiting = q["status"] == DECIDED and to_apply(q)
    for k in FACT_WORDS:
        q.pop(k, None)
    q["failure"] = FORGOTTEN
    if waiting and q.get("answer") == "forget":
        q["status"] = APPLIED
    elif waiting or q["status"] in OPEN:
        q["status"] = GONE


def failed(q: dict, reason: str) -> None:
    # A reason is anybody's words; this one word is ours, and must not make an open question look swept.
    q["status"], q["failure"] = FAILED, "not found" if reason == FORGOTTEN else reason


def undo(q: dict) -> None:
    """Cancel the recorded decision (memory is not touched: a call already made is undone with memory_revert)."""
    for k in ("answer", "text", "call", "calls", "edit", "decided_at", "result", "failure", "by", "verified",
              "left_version"):
        q.pop(k, None)
    q["answer"] = None
    q["status"] = SHOWN
