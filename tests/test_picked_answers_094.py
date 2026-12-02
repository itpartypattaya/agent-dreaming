"""0.9.4: an answer the person picked in the agent's question is theirs (Anton, 02.12.2026).

In Claude Code the review asks with the question tool (AskUserQuestion: buttons in the app and over Remote Control),
and the person answers by picking. Claude Code writes that pick as a tool result, which the reader skipped as the
harness's line. So a review answered with picks left no message of the person's near the answers, and the next night
asked "was this your answer?" about every one of them — on 01.12 four answers of 28.11, all of them Anton's.

Requirements:
- An answer recorded right after the person's pick is backed: the next night does not ask about it.
- Only a real pick counts: a subagent's line, a question the person declined, or a tool's output that happens to
  hold the same words does not.
- A pick is the person's act, not their words: its text is never read as a message of theirs (no corroboration, no
  possible new fact), and it does not change what coverage counts.
- A pick in a transcript read through the position cache is found as without it, also with a cache an earlier
  version wrote before picks were read at all.
"""
import io
import json
import time

import pytest

from dreamem import review, run
from dreamem.sources import claude_code

VERSION = "Плагин holographic на сервере — версии 0.30.2"
QUESTION = "Агент сохранил факт: «Плагин holographic на сервере — версии 0.30.2». Верно?"


def night(world):
    assert run.run(world.homes, out=io.StringIO()) == 0
    return world.questions()


def quiet(*_):
    return None


def unbacked(doc):
    return [q for q in doc["questions"] if q["section"] == "unbacked"]


def review_session(world, *picks, session="review"):
    """A review as on 01.12: the person typed something an hour before, started the review with the slash command
    (a command, not words: never the person's message), then only picked answers."""
    lines = [world.claude_line("обнови зависимости lead-api", ts=time.time() - 3600, session=session),
             world.claude_line("<command-message>agent-dreaming:dream</command-message>\n"
                               "<command-name>/agent-dreaming:dream</command-name>", ts=time.time() - 400,
                               origin=None, source=None, session=session),
             *picks]
    return world.claude_file(lines, session=session)


def answered_with(world, pick):
    """The night asks about an agent's fact; the person answers with *pick*; the agent records "yes" and makes the
    call. Returns the next night's checks."""
    world.fact(VERSION, origin="inferred", days_old=2)
    q = night(world)["questions"][0]
    assert q["section"] == "new_fact"
    if pick is not None:
        review_session(world, pick)
    review.decide(world.homes, q["qid"], "yes", out=quiet)
    review.mark(world.homes, q["qid"], "applied", out=quiet)
    return unbacked(night(world))


def test_an_answer_recorded_after_the_persons_pick_is_not_asked_about(world):
    assert answered_with(world, world.claude_pick(QUESTION, "Да", ts=time.time() - 10)) == []


def test_without_any_pick_the_answer_is_still_asked_about(world):
    found = answered_with(world, None)
    assert len(found) == 1 and found[0]["about"]["answer"] == "yes"


def test_a_pick_long_before_the_answer_does_not_back_it(world):
    found = answered_with(world, world.claude_pick(QUESTION, "Да", ts=time.time() - 2 * 3600))
    assert len(found) == 1


def errored(w):
    line = w.claude_pick(QUESTION, "Да")
    line["message"]["content"][0]["is_error"] = True  # a hook or the harness refused the call
    return line


def interrupted(w):
    line = w.claude_pick(QUESTION, "Да")
    line["toolUseResult"]["interrupted"] = True
    return line


@pytest.mark.parametrize("make", [
    # a subagent cannot speak for the person
    lambda w: w.claude_pick(QUESTION, "Да", isSidechain=True),
    # nor a scheduled job, a background task, another program driving the session, a summary of a compacted one
    lambda w: w.claude_pick(QUESTION, "Да", turnOrigin="scheduled"),
    lambda w: w.claude_pick(QUESTION, "Да", turnOrigin="sdk"),
    lambda w: w.claude_pick(QUESTION, "Да", promptSource="system"),
    lambda w: w.claude_pick(QUESTION, "Да", isCompactSummary=True),
    # the person closed the question without picking, or the call never reached them
    lambda w: {**w.claude_pick(QUESTION, "Да"), "toolUseResult": "User declined to answer questions"},
    lambda w: w.claude_pick(QUESTION, "Да", answers={}),
    errored,
    interrupted,
    # a command's output that holds the same words is the harness's, not a pick
    lambda w: {**w.claude_pick(QUESTION, "Да"),
               "toolUseResult": {"stdout": '{"questions": [1], "answers": {"q": "Да"}}', "stderr": "",
                                 "interrupted": False, "isImage": False, "noOutputExpected": False}},
    # another tool's result of the same keys, not the question tool's
    lambda w: {**w.claude_pick(QUESTION, "Да"), "toolUseResult": {"questions": [1], "answers": {"q": "Да"}}},
    lambda w: w.claude_pick(QUESTION, "Да", answers={"another question": "Да"}),
], ids=["subagent", "scheduled", "sdk", "system", "compact-summary", "declined", "empty", "error", "interrupted",
        "command-output", "other-tool-shape", "answer-to-no-question"])
def test_only_a_real_pick_backs_an_answer(world, make):
    assert len(answered_with(world, make(world))) == 1


def test_a_pick_of_several_options_backs_the_answer_too(world):
    pick = world.claude_pick(QUESTION, "Да", answers={QUESTION: ["Да", "Позже"]})
    assert answered_with(world, pick) == []


def test_a_pick_is_the_persons_act_not_their_words(world):
    review_session(world, world.claude_pick(QUESTION, "Да, сохрани навсегда", ts=time.time() - 10))
    msgs, cov = claude_code.read(world.homes.claude_projects, time.time() - 86400)
    assert [m.text for m in msgs] == ["обнови зависимости lead-api"]
    assert not any("сохрани" in m.text or "holographic" in m.text for m in msgs)
    assert len(cov.acts) == 1 and abs(cov.acts[0] - (time.time() - 10)) < 5
    assert cov.kinds.get("human") == 1  # coverage counts what it counted before: one typed line
    assert "acts" not in cov.as_dict() and "Да" not in json.dumps(cov.as_dict(), ensure_ascii=False)


def test_no_word_of_a_pick_is_kept_anywhere_by_a_night(world):
    label = "Да, это верно про сервер hr-ovh"
    world.fact(VERSION, origin="inferred", days_old=2)
    q = night(world)["questions"][0]
    review_session(world, world.claude_pick(QUESTION, label, ts=time.time() - 10))
    review.decide(world.homes, q["qid"], "yes", out=quiet)
    review.mark(world.homes, q["qid"], "applied", out=quiet)
    assert unbacked(night(world)) == []
    for path in world.homes.dreaming.rglob("*"):
        if path.is_file():
            raw = path.read_bytes()
            for word in ("hr-ovh", "Да, это верно"):
                assert word.encode() not in raw and word.encode("unicode_escape") not in raw, path


def test_a_pick_is_found_through_the_position_cache(world, tmp_path):
    cache = tmp_path / "claude-lines.json"
    since = time.time() - 86400
    path = review_session(world)
    _, first = claude_code.read(world.homes.claude_projects, since, cache=cache)
    assert first.acts == []
    with path.open("ab") as f:  # the review goes on in the same session after the pass
        f.write(json.dumps(world.claude_pick(QUESTION, "Да"), ensure_ascii=False).encode("utf-8") + b"\n")
    for _ in range(2):  # the next pass reads from where it stopped; the one after that, at the kept positions
        _, cov = claude_code.read(world.homes.claude_projects, since, cache=cache)
        assert len(cov.acts) == 1
    assert "Да" not in cache.read_text(encoding="utf-8") and "holographic" not in cache.read_text(encoding="utf-8")


def test_a_cache_written_before_picks_were_read_is_not_trusted(world, tmp_path, monkeypatch):
    cache = tmp_path / "claude-lines.json"
    since = time.time() - 86400
    review_session(world, world.claude_pick(QUESTION, "Да"))
    with monkeypatch.context() as m:  # the pass of 0.9.3 left this cache: it skipped the pick's line for good
        m.setattr(claude_code, "CACHE_VERSION", 1)
        m.setattr(claude_code, "_maybe_user", lambda raw: b'"user"' in raw and b'"tool_use_id"' not in raw)
        claude_code.read(world.homes.claude_projects, since, cache=cache)
    _, cov = claude_code.read(world.homes.claude_projects, since, cache=cache)
    assert len(cov.acts) == 1
