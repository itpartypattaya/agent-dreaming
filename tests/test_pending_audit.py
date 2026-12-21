"""An answer recorded as the person's is checked on the first night that reads every session (thread of PR #29).

Before, a night with partial coverage counted the check as held back and dropped it: `questions.json` is replaced every
night. Now the check waits, ids and dates only, as long as the messages around the answer can still be read.
"""
import io
import json
import time
from datetime import datetime

import pytest

from dreamem import review, run
from test_guards_091 import CHECKED, VERSION, night, person_says, quiet, unbacked

DAY = 86400


def answered(world, answer="yes", text=None, *, ago=0.0):
    """An answer recorded as the person's, with nothing of theirs near it, *ago* seconds back. (fact id, question id)."""
    fid = world.fact(VERSION, origin="inferred", days_old=2)
    q = next(q for q in night(world)["questions"] if q.get("fact_id") == fid)
    review.decide(world.homes, q["qid"], answer, text=text, out=quiet)
    review.mark(world.homes, q["qid"], "applied", out=quiet)
    path = world.homes.profile("global") / "questions.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    for x in doc["questions"]:
        if x["qid"] == q["qid"]:
            x["decided_at"] = datetime.fromtimestamp(time.time() - ago).astimezone().isoformat(timespec="seconds")
    path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return fid, q["qid"]


class Broken:
    """A Codex session that cannot be read: tonight's coverage is partial. ``mend`` makes it whole again."""

    def __init__(self, world, ts=None):
        self.path = world.rollout([(ts or time.time() - 3600, "user", "касса сошлась")], zst=True, plain=False)[0]
        self.whole = self.path.read_bytes()
        self.path.write_bytes(b"(\xb5/\xfd broken")

    def mend(self):
        self.path.write_bytes(self.whole)


def about(doc):
    return [q["about"]["qid"] for q in unbacked(doc)]


def test_a_check_put_off_by_partial_nights_is_made_on_the_first_whole_one_and_once(world):
    fid, qid = answered(world)
    session = Broken(world)
    for _ in range(3):  # partial nights in a row, the last a second run by hand
        doc = night(world)
        assert about(doc) == [] and doc["skipped"].get("unbacked:coverage") == 1
    session.mend()
    assert about(night(world)) == [qid]
    doc = night(world)  # not answered yet: the same question, not a second one
    assert about(doc) == [qid] and unbacked(doc)[0]["fact_id"] == fid
    person_says(world, "да, это был мой ответ", ago=30)
    review.decide(world.homes, unbacked(doc)[0]["qid"], "mine", out=quiet)
    assert about(night(world)) == []


def test_answers_of_several_partial_nights_wait_together(world):
    _, first = answered(world)
    session = Broken(world)
    night(world)
    other = world.fact("Дашборд бота открывается на порту 8080", origin="inferred", days_old=2)
    q = next(q for q in night(world)["questions"] if q.get("fact_id") == other)
    review.decide(world.homes, q["qid"], "yes", out=quiet)
    review.mark(world.homes, q["qid"], "applied", out=quiet)
    assert night(world)["skipped"].get("unbacked:coverage") == 2
    session.mend()
    assert about(night(world)) == [first, q["qid"]]


def test_what_waits_is_ids_and_dates(world):
    new = "Плагин holographic на сервере — версии 0.31.7"
    fid, qid = answered(world, "changed", new)
    Broken(world)
    waiting = night(world)["unaudited"]
    assert [w["fact_id"] for w in waiting] == [fid] and waiting[0]["about"]["qid"] == qid
    assert set(waiting[0]) == {"fact_id", "about"}
    assert set(waiting[0]["about"]) == {"qid", "night", "section", "answer", "decided_at"}
    assert waiting[0]["about"]["answer"] == "changed"
    assert "holographic" not in json.dumps(waiting, ensure_ascii=False)


def test_an_answer_the_whole_night_finds_backed_raises_nothing(world):
    answered(world)
    session = Broken(world, ts=time.time() - 60)  # the person's message is in the session that could not be read
    assert about(night(world)) == []
    session.mend()
    assert about(night(world)) == []


def test_the_agents_own_answer_does_not_wait(world):
    world.fact(VERSION, origin="inferred", days_old=2)
    q = night(world)["questions"][0]
    review.decide(world.homes, q["qid"], "yes", verified=CHECKED, out=quiet)
    session = Broken(world)
    assert "unbacked:coverage" not in night(world)["skipped"]
    session.mend()
    assert about(night(world)) == []


MINUTES = 60
AGES = [(None, 30 * DAY - 40 * MINUTES, True), (None, 30 * DAY - 10 * MINUTES, False), (None, 31 * DAY, False),
        (7, 7 * DAY - 40 * MINUTES, True), (7, 7 * DAY - 10 * MINUTES, False), (60, 31 * DAY, False)]


@pytest.mark.parametrize("window, ago, asked", AGES)
def test_a_check_waits_only_while_the_messages_before_the_answer_are_read(world, window, ago, asked):
    """A message 20 minutes before the answer backs it. Once the window no longer reaches that far back, "nothing of
    the person's there" may only mean "not read": the check is dropped, and never kept longer than 30 days."""
    if window:
        world.homes.dreaming.mkdir(parents=True, exist_ok=True)
        world.homes.config.write_text(f"[windows]\ncorroboration_days = {window}\n", encoding="utf-8")
    _, qid = answered(world, ago=ago)
    session = Broken(world)
    assert night(world)["skipped"].get("unbacked:coverage", 0) == int(asked)
    session.mend()
    assert about(night(world)) == ([qid] if asked else [])


def test_an_answer_older_than_the_window_is_not_asked_about_after_a_long_pause(world):
    answered(world, ago=31 * DAY)  # the computer was off for a month: nothing around the answer is read any more
    assert about(night(world)) == []


@pytest.mark.parametrize("sweep", [True, False], ids=["forget-sweep", "next-night"])
def test_forgetting_the_fact_removes_the_waiting_check(world, sweep):
    fid, _ = answered(world)
    session = Broken(world)
    night(world)
    world.forget(fid)
    if sweep:
        assert run.forget_sweep(world.homes, out=io.StringIO()) == 0
        assert not world.questions().get("unaudited")
    doc = night(world)
    assert not doc.get("unaudited") and "unbacked:coverage" not in doc["skipped"]
    session.mend()
    assert about(night(world)) == []


def test_forgetting_the_fact_ends_a_check_already_asked(world):
    fid, qid = answered(world)
    assert about(night(world)) == [qid]
    world.forget(fid)
    run.forget_sweep(world.homes, out=io.StringIO())
    assert about(night(world)) == []


@pytest.mark.parametrize("since", ["changed", "ended", "merged"])
def test_a_fact_changed_ended_or_merged_since_is_still_asked_about(world, since):
    """The question is about the answer, not about whether the fact holds: an "outdated" nobody gave ends the fact."""
    fid, qid = answered(world)
    session = Broken(world)
    night(world)
    if since == "changed":
        world.change(fid, "Плагин holographic на сервере — версии 0.33.0")
    elif since == "ended":
        world.end(fid)
    else:
        keep = world.fact("Плагин holographic на сервере обновлён до версии 0.30.2", origin="said", days_old=40)
        world.sql("update fact_versions set status='merged', closed_at='2026-10-31' where fact_id=?", (fid,))
        world.sql("insert into fact_merges values (?, ?, ?, '2026-10-31')", (fid, keep, world.version(keep)))
        world.sql("delete from facts where fact_id=?", (fid,))
    session.mend()
    assert about(night(world)) == [qid]


def test_a_night_of_an_earlier_version_loads(world):
    _, qid = answered(world)
    path = world.homes.profile("global") / "questions.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc.pop("unaudited", None)
    path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    assert about(night(world)) == [qid]
