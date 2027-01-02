"""What a person and a session read: ``report.md`` per profile, the questions as text, and the one-line summary the
SessionStart hook prints (numbers only — never a fact's text: the hook's output goes into every session's context)."""
from __future__ import annotations

from datetime import datetime

from .questions import CLOSED, DEFERRED, OPEN, forgotten, settled

SECTION_TITLE = {
    "unbacked": "recorded as the person's, but no message or pick of theirs was read near it — was it their answer?",
    "duplicate": "look like one fact — merge?",
    "external_duplicate": "observations look alike — drop the second or keep both?",
    "conflict": "conflicts with what memory says",
    "said_otherwise": "the person has said otherwise since — what holds now?",
    "outcome": "an answer that used it went wrong — still true?",
    "fact_decay": "not mentioned for long — still true?",
    "review": "corroborated, but nobody said it is so — confirm?",
    "new_fact": "an agent stored this lately — is it right?",
    "promotion": "people keep saying this — mark as confirmed?",
    "confirm": "said again on different days — mark as confirmed?",
    "trust_feedback": "rejected earlier, still recalled — lower its trust?",
    "note_decay": "a Claude Code memory note nobody mentioned lately — still relevant?",
    "note_duplicate": "a Claude Code memory note says what is already kept — drop it?",
    "new_candidate": "something the person said that memory may not hold — a new fact?",
    "exchange": "the fact bridge with the Hermes agent waits for the person's decisions",
}


ENTRY_PREVIEW = 160  # the engine cuts a memory entry to this many characters


def _q(text, n=None):
    """*text* on one line, whole; with *n*, its first n characters and a mark that it goes on."""
    text = (text or "").replace("\n", " ").strip()
    return f"«{text if n is None or len(text) <= n else text[:n] + '…'}»"


def question_text(q: dict) -> str:
    s = q["section"]
    if forgotten(q):
        return f"{q['qid']} [removed: a forgotten fact]"
    if s == "duplicate":
        keep, copy = q["keep"], q["copy"]
        line = f"{q['qid']} [{q['proposal']}] {_q(keep['content'], 2000)} and {_q(copy['content'], 2000)} — {SECTION_TITLE[s]}"
        if copy.get("covered") is False and copy.get("extra_words"):
            line += f" (only the second has: {', '.join(copy['extra_words'])})"
        return line
    if s == "external_duplicate":
        return f"{q['qid']} {_q(q['keep']['content'], 2000)} and {_q(q['copy']['content'], 2000)} — {SECTION_TITLE[s]}"
    if s == "unbacked":
        a = q.get("about") or {}
        fact = f", fact #{q['fact_id']}" if q.get("fact_id") is not None else ""
        return (f"{q['qid']} the answer '{a.get('answer')}' to {a.get('qid')} ({a.get('section')}{fact}) on "
                f"{local_time(a.get('decided_at'))} — {SECTION_TITLE[s]}")
    if s == "exchange":  # counts only: the review shows the facts with `holomem bridge show`
        return (f"{q['qid']} pair {q['pair']}: {q.get('send', 0)} fact(s) of memory may go to the Hermes agent, "
                f"{q.get('move', 0)} fact(s) it sent may move into memory — {SECTION_TITLE[s]}")
    if s == "new_candidate":  # no words here: the review reads the clause again from the session file
        return f"{q['qid']} said on {q.get('days', 1)} day(s) — {SECTION_TITLE[s]} (shown in the review)"
    if s == "note_duplicate":
        note = q["note"]
        if q.get("other"):
            other = f"note '{q['other']['name']}' of {q['other']['project']}: {_q(q.get('other_content'))}"
        else:
            other = f"fact #{(q.get('fact') or {}).get('fact_id')}: {_q((q.get('fact') or {}).get('content'))}"
        return (f"{q['qid']} note '{note['name']}' of {note['project']}: {_q(q.get('content'))} and {other} — "
                f"{SECTION_TITLE[s]}")
    if s == "note_decay":
        note = q["note"]
        return (f"{q['qid']} note '{note['name']}' of project {note['project']}: {_q(q.get('content'))} — "
                f"{SECTION_TITLE[s]} ({q.get('why')})")
    line = f"{q['qid']} fact #{q['fact_id']}: {_q(q.get('content'))} — {SECTION_TITLE[s]}"
    if s == "conflict" and q.get("conflicts"):
        if q.get("note"):  # whole: note-changed replaces it, note-outdated deletes it
            line += (f" Memory: {_q(q.get('note_content') or q['conflicts'][0].get('entry'))} "
                     f"(Claude Code note '{q['note']['name']}' of {q['note']['project']})")
        else:
            entry = q["conflicts"][0].get("entry") or ""
            line += f" Memory: {_q(entry + ('…' if len(entry) >= ENTRY_PREVIEW else ''))}"
    if s == "said_otherwise":  # their words are not kept: the review reads the sentence again from the session file
        day = local_time_of((q.get("ref") or {}).get("ts"))
        line += f" On {day}: {_q(q['said_text'])}" if q.get("said_text") else f" (said on {day}; shown in the review)"
    if q.get("why") and s in ("review", "promotion", "fact_decay"):
        line += f" ({q['why']})"
    if s == "outcome" and q.get("outcome"):
        line += f" ({outcome_why(q['outcome'])})"
    return line


def outcome_why(o: dict) -> str:
    """Why an outcome question is asked: who named the fact, when, the agent's correction line."""
    try:
        days = max(0, int((datetime.now().timestamp() - float(o.get("last_at") or 0)) // 86400))
    except (TypeError, ValueError):
        days = 0
    when = "today" if days == 0 else "yesterday" if days == 1 else f"{days} days ago"
    head = (f"named by an agent's correction, the last {when}" if o.get("named") else
            f"offered in {o.get('attempts')} answers that went wrong, the last {when}")
    correction = f"; the correction: {_q(o['correction'], 200)}" if o.get("correction") else ""
    return f"{head}{correction}; the agent's report, not the person's"


def local_time_of(ts) -> str:
    try:
        return datetime.fromtimestamp(float(ts)).strftime("%Y-%m-%d")
    except (TypeError, ValueError, OSError, OverflowError):
        return "an unknown day"


def local_time(stamp: str) -> str:
    try:
        return datetime.fromisoformat(stamp).astimezone().strftime("%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        return str(stamp)[:16]


def coverage_line(coverage: dict) -> str:
    parts = []
    for c in coverage.values():
        if c["reasons"].get("not_used") and not c["files"]:
            continue
        extra = f" ({', '.join(sorted(k for k in c['reasons'] if k not in ('cut_last_line', 'duplicate_line')))})" \
            if c["status"] != "complete" else ""
        parts.append(f"{c['client']} {c['status']}{extra}: {c['messages']} messages in {c['read']} sessions")
    return " · ".join(parts) or "no sessions found"


def pitfalls_wait(n: int) -> str:
    return f"{n} marked pitfall{' waits' if n == 1 else 's wait'} to become field notes"


def render(doc: dict) -> str:
    qs = doc["questions"]
    open_qs = [q for q in qs if q["status"] in OPEN and q["status"] != DEFERRED and not forgotten(q)]
    lines = [f"# Dreaming — {local_time(doc['generated_at'])} · profile {doc['profile']}", "",
             f"Read: {coverage_line(doc['coverage'])}.",
             f"Facts in the store: {doc['stats'].get('facts', 0)}; messages that may corroborate: "
             f"{doc['stats'].get('messages_window', 0)}.", ""]
    if open_qs:
        lines.append(f"## Questions ({len(open_qs)})")
        lines += [question_text(q) for q in open_qs]
        deferred = sum(q["status"] == DEFERRED for q in qs)
        if deferred:
            lines.append(f"(+{deferred} more on another night)")
    else:
        lines.append("No questions tonight.")
    done = [q for q in qs if q["status"] in CLOSED and settled(q)]
    said = [q for q in done if q.get("by") != "agent"]
    checked = [q for q in done if q.get("by") == "agent"]
    waiting = [q for q in qs if q["status"] in CLOSED and not settled(q)]
    if waiting:
        lines += ["", f"Waiting for the memory call: {', '.join(q['qid'] + ' ' + str(q['answer']) for q in waiting)} "
                  "(asked again the next night unless it is made)."]
    if said:
        lines += ["", f"Answered: {', '.join(q['qid'] + ' ' + str(q['answer']) for q in said)}."]
    if checked:
        lines += ["", "Closed by the agent on its own check:"]
        lines += [f"- {q['qid']} {q['answer']}" + (f" — {q['verified']}" if q.get("verified") else "")
                  for q in checked]
    notes = []
    if doc.get("store_coverage"):
        notes.append(f"- the store was read only in part ({', '.join(doc['store_coverage'].get('problems') or [])}): "
                     "no \"still true?\" question tonight")
    for a in doc.get("alerts") or []:
        notes.append(f"- {a.get('kind')}: {a.get('message', '')[:300]}")
    for p in doc.get("index_pressure") or []:
        if max(p["lines_pct"], p["bytes_pct"]) >= 80:
            notes.append(f"- Claude Code memory index of {p['project']}: {p['lines']} lines / {p['bytes']} bytes "
                         f"({max(p['lines_pct'], p['bytes_pct'])}% of what loads at start)")
    screened = doc.get("screened") or {}
    if screened.get("secret") or screened.get("injection"):
        notes.append(f"- not read: {screened.get('secret', 0)} message(s) holding a secret, "
                     f"{screened.get('injection', 0)} holding instructions to an agent")
    if doc.get("skipped"):
        notes.append("- held back: " + ", ".join(f"{k} {v}" for k, v in sorted(doc["skipped"].items())))
    if notes:
        lines += ["", "## Notes", *notes]
    if doc.get("pitfalls"):
        lines += ["", f"{pitfalls_wait(doc['pitfalls'])}: ask your agent for them (the field-notes skill)."]
    return "\n".join(lines) + "\n"


PITFALLS_HOW = ("say so to the person in one short line; if they want to go through them, use the field-notes skill (its "
                "step for pitfalls marked in logs). Do not open or guess them before.")


def summary_line(entries: dict, pitfalls: int | None = None) -> str | None:
    """'Dreaming 2026-10-30: 3 memory questions are waiting (1 duplicate, 2 facts). …' or None when nothing waits.
    *pitfalls*: how many marked pitfalls to speak of too, or alone (``pitfalls.news``)."""
    lines = [_questions_line(entries), f"{pitfalls_wait(pitfalls)}: {PITFALLS_HOW}" if pitfalls else None]
    return "\n\n".join(line for line in lines if line) or None


def _questions_line(entries: dict) -> str | None:
    total, kinds, day = 0, {}, ""
    for e in entries.values():
        if not isinstance(e, dict):
            continue
        total += e.get("open", 0)
        if e.get("generated_at"):  # kept in UTC; a pass at 00:30 is not yesterday's for the person
            day = max(day, local_time(e["generated_at"])[:10])
        for k, v in (e.get("sections") or {}).items():
            kinds[k] = kinds.get(k, 0) + v
    if not total:
        return None
    parts = []
    for name, keys in (("recorded answer", ("unbacked",)), ("duplicate", ("duplicate", "external_duplicate")),
                       ("fact", ("said_otherwise", "conflict", "outcome", "fact_decay", "review", "new_fact", "promotion", "confirm", "trust_feedback")),
                       ("note", ("note_decay", "note_duplicate")), ("possible new fact", ("new_candidate",)),
                       ("fact bridge", ("exchange",))):
        n = sum(kinds.get(k, 0) for k in keys)
        if n:
            parts.append(f"{n} {name}{'s' if n != 1 else ''}")
    return (f"Dreaming {day}: {total} memory question{'s' if total != 1 else ''} wait for the person "
            f"({', '.join(parts)}). If they want to go through them: /agent-dreaming:dream in Claude Code, "
            f"$dreaming in Codex, the skill dreaming in Antigravity. Do not bring it up again in this session unless "
            f"asked.")
