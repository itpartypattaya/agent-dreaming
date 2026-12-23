"""holographic-memory: the reference system. Everything the night asks and every call the review prints were made for
it; this module only gathers them behind the provider seam (every call: ``tests/fixtures/holomem-0.10.1-calls.json``)."""
from __future__ import annotations

from .. import store as db
from .base import (CONFIRMATIONS, EXPECT, HISTORY, JOURNAL, MERGES, NOT_DUPLICATES, NOTHING, ORIGIN, REJECT, TRUST,
                   VERSIONS, Provider)


def _feedback(action):
    return lambda q, text: {"tool": "memory_feedback", "args": {"fact_id": q["fact_id"], "action": action}}


def _change(tool):
    def make(q, text):
        if not text:
            raise ValueError(f"'{tool}' needs the new text: --text \"...\"")
        # The text is the person's: `said` (holographic-memory 0.10.0+). Without it a change reads as the agent's own
        # claim and a correction keeps the agent's `inferred` — the next night asked "an agent stored this" about it.
        return {"tool": tool, "args": {"fact_id": q["fact_id"], "content": text, "origin": "said"}}
    return make


def _add(q, text):
    if not text:
        raise ValueError("'save' needs the fact as one short sentence: --text \"...\"")
    return {"tool": "memory_add", "args": {"content": text, "origin": "said"}}


def _end(q, text):
    return {"tool": "memory_end", "args": {"fact_id": q["fact_id"]}}


def _forget(q, text):
    return {"tool": "memory_forget", "args": {"fact_id": q["fact_id"]}}


def sides(q, text):
    """(the fact that stays, the one that goes). A text the person or the agent chose that is the second fact's own,
    word for word, keeps the second: the store holds that text already and gives it to no other fact."""
    keep, copy = q["keep"], q["copy"]
    return (copy, keep) if text and text.strip() == (copy.get("content") or "").strip() else (keep, copy)


def _merge(q, text):
    keep, copy = sides(q, text)
    args = {"fact_id": keep["fact_id"], "from": [copy["fact_id"]],
            "expect": {str(keep["fact_id"]): keep["version_id"], str(copy["fact_id"]): copy["version_id"]}}
    if q.get("keywords_after"):
        args["keywords"] = q["keywords_after"]
    merge = {"tool": "memory_merge", "args": args}
    if not text or text.strip() == (keep.get("content") or "").strip():
        return merge
    # The text that keeps what both said (0.9.0) goes first: holographic-memory refuses a merge that would drop a path,
    # a host or a number only the copy says (0.12), and with the text in place nothing is dropped. A correction and not a
    # change: nothing moved on in the world, and the fact keeps its keywords for the merge to join. The correction made a
    # new version, so the merge expects only the copy's. The person's text is `said`.
    args["expect"] = {str(copy["fact_id"]): copy["version_id"]}
    return [{"tool": "memory_correct", "args": {"fact_id": keep["fact_id"], "content": text, "origin": "said",
                                                "expect": {str(keep["fact_id"]): keep["version_id"]}}}, merge]


# "is it right?" — "no": it stops being recalled (before 0.12 the answer lowered its trust to the very limit of recall,
# and it kept coming). `memory_end` keeps the text in the history, and `memory_revert` brings it back.
_FACT_ANSWERS = {"yes": _feedback("confirmed"), "no": _end, "outdated": _end,
                 # changed (0.9.0): it was so and is no longer — a version moved on; before, only "wrong" took a text
                 "changed": _change("memory_change"), "wrong": _change("memory_correct"), "forget": _forget,
                 "reject": REJECT}
ANSWERS = {
    # a fact people stand behind, said again on different days
    "promotion": {"yes": _feedback("confirmed"), "no": REJECT, "outdated": _end, "forget": _forget},
    # a fact without a known origin, corroborated: only a person's "yes" gives it one
    "review": dict(_FACT_ANSWERS),
    # an agent stored it lately and nobody stood behind it yet
    "new_fact": dict(_FACT_ANSWERS),
    "confirm": {"yes": _feedback("confirmed"), "no": NOTHING},
    "trust_feedback": {"yes": _feedback("unhelpful"), "no": NOTHING},
    "fact_decay": {"keep": _feedback("confirmed"), "outdated": _end, "changed": _change("memory_change"),
                   "wrong": _change("memory_correct"), "forget": _forget},
    # an answer that used it went wrong, by the agent's own report in holographic-memory's journal
    "outcome": {"keep": _feedback("confirmed"), "outdated": _end, "changed": _change("memory_change"),
                "wrong": _change("memory_correct"), "forget": _forget},
    # the person's own later message says it otherwise
    "said_otherwise": {"changed": _change("memory_change"), "outdated": _end, "wrong": _change("memory_correct"),
                       "keep": _feedback("confirmed")},
    # "keep": the fact holds — confirmed, as a relevance question's "keep" (it wrote nothing before 0.8.4, so the
    # same conflict came back after its cooldown with nothing to tell it was answered)
    "conflict": {"changed": _change("memory_change"), "outdated": _end, "wrong": _change("memory_correct"),
                 "keep": _feedback("confirmed")},
    "duplicate": {"yes": _merge, "not-duplicates": NOT_DUPLICATES},
    # a possible new fact: the review agent judges it first; "save" adds the fact the agent worded and the person
    # approved; the rest are kept so the same clause is not offered again (`no` for CANDIDATE_REST_DAYS)
    "new_candidate": {"save": _add, "no": NOTHING, "not-a-fact": NOTHING, "never": NOTHING,
                      "already-stored": NOTHING},
}


class Holographic(Provider):
    name = "holographic"
    title = "holographic-memory"
    capabilities = frozenset({VERSIONS, HISTORY, ORIGIN, TRUST, CONFIRMATIONS, JOURNAL, MERGES, EXPECT})

    def facts(self):
        return None  # the engine reads the store itself, read-only

    def heads(self, ids):
        return db.facts_state(self.store, ids)

    def readable(self):
        return db.readable(self.store)

    def gone(self):
        return db.forgotten(self.store)

    def went_wrong(self):
        return db.went_wrong(self.store)

    def standing(self):
        return db.standing(self.store)

    def current_texts(self):
        return db.current_texts(self.store)

    def current_facts(self):
        return db.current_facts(self.store)

    def answers(self, section):
        return ANSWERS.get(section, {})

    def undo_call(self, about, fact_id):
        """`memory_revert` undoes the fact's last change, correction or end. With `expect` — the version that answer left —
        a later change by someone else is refused, not undone in its place (an ended fact needs `resume` with it). An
        answer recorded before 0.12 names no version: the review looks at the history first."""
        ends = ANSWERS.get(about.get("section"), {}).get(about.get("answer")) is _end
        if fact_id is None or not (ends or about.get("answer") in ("changed", "wrong")):
            return None
        if about.get("answer") == "no" and about.get("version_id") is None:
            return None  # recorded before 0.12, when "no" ended nothing: a revert would undo some other change
        args = {"fact_id": fact_id}
        if about.get("version_id") is not None:
            args["expect"] = {str(fact_id): about["version_id"]}
            if ends:
                args["resume"] = True
        return {"tool": "memory_revert", "args": args}

    def reject_call(self, q):
        # "Never ask again" is also "this fact is not useful": recall should stop offering it too (the engine would
        # ask for this very call as `trust_feedback` the next night).
        return _feedback("unhelpful")(q, None)

    def finish(self, q, call):
        if call["tool"] != "memory_merge" and q.get("version_id") is not None:
            # The store refuses the write when the fact is no longer at the version shown (holographic-memory 0.5.0+;
            # an older one ignores the argument and writes unchecked).
            call["args"]["expect"] = {str(q.get("fact_id")): q["version_id"]}
            if call["tool"] == "memory_forget":
                # A forget erases the facts merged into this one: another session's merge since the night is refused by
                # the store (holographic-memory after 0.19), not erased unseen.
                call["args"]["expect"].update(q.get("copies") or {})
        return call

    def fallback(self, q, call):
        # holographic-memory 0.6.0–0.9.x refuses an argument it does not know: the same call without `origin`.
        if call["tool"] in ("memory_change", "memory_correct") and "origin" in call["args"]:
            return {"tool": call["tool"], "args": {k: v for k, v in call["args"].items() if k != "origin"}}
        return None

    def check(self, q):
        return {"database": q.get("store")}
