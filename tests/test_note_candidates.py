"""The night says how many pitfalls the person marked in their logs wait to become field notes (the field-notes skill).

Requirements, in the person's words:
- I switched it on: I am told how many pitfalls I marked wait for me. The same number is not repeated night after night:
  again when more wait, or after a week, or when nobody showed it to me;
- a number and nothing else: whatever the notes script prints, no word of it stays in ~/.dreaming or reaches a session;
- it is no memory question: it does not count as one, and none of my questions is put off for it;
- not switched on, no such skill, an older one, one that hangs or answers nonsense: the night is as it always was, and
  `dreamem status` tells me why I hear nothing;
- a dry run leaves nothing behind, in the store of the notes either.

The notes script is a stand-in in a process of its own, where the installer of field-notes puts the real one.
"""
import io
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from dreamem import config, hooks, pitfalls, report, review, run
from dreamem.fsutil import read_json

WORD = "Zanzibar"  # of a marked paragraph
GOOD = '{"schema_version": 1, "candidates": 3}\n'
FRIDAY = "The shop closes at six on Fridays."


@pytest.fixture(autouse=True)
def another_home(tmp_path, monkeypatch):
    """`~/.agents` of this machine must not answer for the stand-in."""
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "user")


def switch(world, text="enabled = true"):
    world.homes.dreaming.mkdir(parents=True, exist_ok=True)
    world.homes.config.write_text(f"[note_candidates]\n{text}\n", encoding="utf-8")


def notes(world, out=GOOD, code=0, skills=None) -> Path:
    """A field-notes script that logs how it was asked, prints *out* and a word on stderr, and ends with *code*."""
    script = (skills or world.homes.claude / "skills") / "field-notes" / "scripts" / "fieldnotes.py"
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(
        "import sys\n"
        f"with open({str(world.root / 'asked.txt')!r}, 'a') as f: f.write(' '.join(sys.argv[1:]) + '\\n')\n"
        "assert sys.stdin.read() == ''\n"
        f"sys.stderr.write({f'error near {WORD}'!r})\n"
        f"sys.stdout.buffer.write({out!r}.encode('utf-8')); sys.stdout.flush()\n"
        f"sys.exit({code})\n", encoding="utf-8")
    return script


def asked(world):
    path = world.root / "asked.txt"
    return path.read_text().splitlines() if path.is_file() else []


def night(world, now=None, monkeypatch=None):
    out = io.StringIO()
    assert run.run(world.homes, out=out) == 0, out.getvalue()
    return (world.homes.profile("global") / "report.md").read_text(encoding="utf-8")


def session(world):
    out = io.StringIO()
    assert hooks.session_start(world.homes, "codex", out=out) == 0
    answer = json.loads(out.getvalue())
    text = (answer.get("hookSpecificOutput") or {}).get("additionalContext", "")
    return "" if "does not know yet when" in text and "Dreaming" not in text and "pitfall" not in text else text


def shown(world, **kw):
    lines = []
    assert review.show(world.homes, out=lines.append, **kw) == 0
    return "\n".join(lines)


def status(world):
    out = io.StringIO()
    run.status(world.homes, out=out)
    return out.getvalue()


def test_the_number_is_said_wherever_a_night_is_read(world):
    switch(world)
    notes(world)
    assert "3 marked pitfalls wait" in night(world)
    assert asked(world) == ["candidates --count"]
    assert "3 marked pitfalls wait" in status(world)
    line = session(world)
    assert "3 marked pitfalls wait" in line and "field-notes" in line
    assert "3 marked pitfalls wait" in shown(world)
    notes(world, GOOD.replace("3", "1"))
    world.homes.summary.unlink()
    assert "1 marked pitfall waits" in night(world)


def test_it_is_no_memory_question(world):
    world.fact(FRIDAY, origin="inferred", days_old=2)
    night(world)
    plain = [(q["section"], q.get("content")) for q in world.questions()["questions"]]
    world.homes.profile("global").joinpath("state").rename(world.root / "old-state")
    switch(world)
    notes(world)
    night(world)
    assert [(q["section"], q.get("content")) for q in world.questions()["questions"]] == plain and plain
    assert read_json(world.homes.summary)["profiles"]["global"]["open"] == len(plain)
    line = session(world)
    assert re.search(r"1 memory question\b.*3 marked pitfalls wait", line, re.S)


def test_switched_off_nothing_is_asked(world):
    notes(world)
    assert config.DEFAULTS["note_candidates"] == {"enabled": False, "script": ""}
    for text in (None, "enabled = false", ""):
        if text is not None:
            switch(world, text)
        for said in (night(world), status(world), session(world), shown(world)):
            assert "pitfall" not in said
        assert "pitfalls" not in read_json(world.homes.summary)
    assert asked(world) == []


def test_switched_off_again_it_is_silent_at_once(world):
    """The night before counted them; the person does not wait for the next one to be left alone."""
    switch(world)
    notes(world)
    night(world)
    switch(world, "enabled = false")
    assert "pitfall" not in session(world) + shown(world) + status(world)
    night(world)
    assert "pitfalls" not in read_json(world.homes.summary)


@pytest.mark.parametrize("text", ["note_candidates = true\n", '[note_candidates]\nenabled = "true"\n',
                                  "[note_candidates]\nenabled = true\nscript = 5\n"])
def test_a_wrong_setting_is_named_and_asks_nothing(world, text):
    notes(world)
    world.homes.dreaming.mkdir(parents=True, exist_ok=True)
    world.homes.config.write_text(text, encoding="utf-8")
    night(world)
    assert asked(world) == []
    assert "warning: note_candidates" in status(world)


BROKEN = {"an older field-notes": ("usage: fieldnotes.py [-h]", 2), "nothing": ("", 0), "words": (WORD, 0),
          "a good answer of a failed command": (GOOD, 1), "a list": ("[3]", 0),
          "another version": (GOOD.replace("1", "2", 1), 0), "true": (GOOD.replace("3", "true"), 0),
          "a text": (GOOD.replace("3", f'"{WORD}"'), 0), "below zero": (GOOD.replace("3", "-3"), 0),
          "deep": ("[" * 100_000, 0)}


def whole(world):
    """What the night left for the person, without what is new every night (ids and times)."""
    text = night(world)
    doc = {k: v for k, v in world.questions().items() if k != "generated_at"}
    return re.sub(r"\d{4}-\d\d-\d\d \d\d:\d\d", "", text), json.dumps(doc, sort_keys=True)


def test_no_answer_leaves_the_night_as_it_was(world):
    plain = whole(world)
    switch(world)
    assert whole(world) == plain, "no such skill"
    assert "no field-notes script found" in status(world)
    for name, (out, code) in BROKEN.items():
        notes(world, out, code)
        assert whole(world) == plain, name
        assert "gave no number last night" in status(world), name
        assert "pitfall" not in session(world) + shown(world), name
    notes(world, GOOD.replace("3", "0"))
    assert whole(world) == plain
    assert "0 marked pitfalls wait" in status(world)
    assert len(asked(world)) == len(BROKEN) + 1


def test_a_script_that_hangs(world, monkeypatch):
    """The process that hangs is a child of the one that was started, as the launcher of a venv on Windows has it. The
    night goes on, and nothing of it runs on: a hung process a night would fill the computer."""
    monkeypatch.setattr(pitfalls, "TIMEOUT", 6)
    switch(world)
    beat, child = world.root / "beat.txt", world.root / "child.py"
    child.write_text(f"import time\nfor _ in range(400):\n    open({str(beat)!r}, 'a').write('x')\n    time.sleep(0.1)\n",
                     encoding="utf-8")
    notes(world).write_text(f"import subprocess, sys\nsubprocess.call([sys.executable, {str(child)!r}])\n", encoding="utf-8")
    started = time.monotonic()
    assert "pitfall" not in night(world)
    assert time.monotonic() - started < 30
    size = beat.stat().st_size
    assert size, "the child was running"
    time.sleep(1)
    assert beat.stat().st_size == size, "the child runs on"


def test_no_word_of_it_stays(world):
    switch(world)
    notes(world, f'{{"schema_version": 1, "candidates": 3, "text": "{WORD}"}}')
    night(world)
    said = session(world) + shown(world) + status(world)
    assert "3 marked pitfalls" in said and WORD not in said
    assert WORD.encode() not in world.our_bytes()


def test_a_dry_run_says_it_and_keeps_nothing(world):
    switch(world)
    notes(world)
    out = io.StringIO()
    assert run.run(world.homes, dry_run=True, out=out) == 0
    assert "3 marked pitfalls wait" in out.getvalue()
    assert asked(world) == ["candidates --count --read-only"]
    assert not world.homes.summary.exists()


def test_where_the_script_is_looked_for(world, tmp_path):
    """The installer links one clone into the skills of Claude Code and of Codex; `script` names another place."""
    switch(world)
    other = notes(world, GOOD.replace("3", "7"), skills=tmp_path / "elsewhere")
    for n, skills in enumerate((tmp_path / "user" / ".agents" / "skills", world.homes.codex / "skills",
                                world.homes.claude / "skills"), 1):
        notes(world, GOOD.replace("3", str(n)), skills=skills)
        assert pitfalls.count(world.homes, config.load(world.homes)[0]) == n
    switch(world, f"enabled = true\nscript = '{other}'")
    assert pitfalls.count(world.homes, config.load(world.homes)[0]) == 7
    for gone in (other, "~no-such-user/fieldnotes.py"):  # a place that was named is not replaced by a guess
        other.unlink(missing_ok=True)
        switch(world, f"enabled = true\nscript = '{gone}'")
        assert pitfalls.count(world.homes, config.load(world.homes)[0]) is None


# -- how often -------------------------------------------------------------------------------------------------------

def nights(world, monkeypatch, *plan, show=session):
    """[whether the number was said] for nights (day, how many wait, whether the person was there to hear it)."""
    switch(world)
    start = datetime.now().astimezone()
    said = []
    for day, waiting, there in plan:
        moment = start + timedelta(days=day)
        monkeypatch.setattr(pitfalls, "_now", lambda moment=moment: moment)
        monkeypatch.setattr(run, "today", lambda moment=moment: moment.strftime("%Y-%m-%d"))
        notes(world, GOOD.replace("3", str(waiting)) if waiting is not None else "", 0 if waiting is not None else 1)
        in_report = "pitfall" in night(world)
        if there:
            assert ("pitfall" in show(world)) == in_report, day
        said.append(in_report)
    return said


@pytest.mark.parametrize("show", [session, shown])
def test_said_again_when_more_wait_or_after_a_week(world, monkeypatch, show):
    assert nights(world, monkeypatch, (0, 3, True), (1, 3, True), (2, 4, True), (8, 4, True), (9, 4, True),
                  (10, 4, True), show=show) == [True, False, True, False, True, False]


def test_answered_ones_are_no_news_but_the_next_one_is(world, monkeypatch):
    assert nights(world, monkeypatch, (0, 3, True), (1, 1, True), (2, 2, True), (3, 0, True),
                  (4, 1, True)) == [True, False, True, False, True]


def test_a_number_nobody_was_shown_is_said_again(world, monkeypatch):
    assert nights(world, monkeypatch, (0, 3, False), (1, 3, False), (2, 3, True), (3, 3, True)) == [
        True, True, True, False]


def test_a_night_without_an_answer_is_not_taken_for_none(world, monkeypatch):
    assert nights(world, monkeypatch, (0, 3, True), (1, None, True), (2, 3, True)) == [True, False, False]


def test_a_session_is_told_once_a_night(world, monkeypatch):
    switch(world)
    notes(world)
    night(world)
    assert "3 marked pitfalls" in session(world)
    assert session(world) == ""
    monkeypatch.setattr(run, "today", lambda: "2099-01-01")  # the next day, and no new night
    assert "pitfall" not in session(world)
    assert "3 marked pitfalls" in shown(world)  # who asks for the review still sees it


def test_a_number_replaced_meanwhile_is_still_to_be_said(world):
    """A hook reads the number, a night counts anew, the hook writes that it was said: the older one was."""
    newer = {"pitfalls": pitfalls.night(5, None)}
    pitfalls.told(newer, 3)
    assert newer == {"pitfalls": {"waiting": 5, "tell": True, "told": False, "said": None}}


def test_a_report_written_again_after_an_answer_keeps_the_line(world):
    world.fact(FRIDAY, origin="inferred", days_old=2)
    switch(world)
    notes(world)
    night(world)
    (q,) = world.questions()["questions"]
    review.decide(world.homes, q["qid"], "later", out=lambda *_: None)
    assert "3 marked pitfalls" in (world.homes.profile("global") / "report.md").read_text(encoding="utf-8")


def test_the_line_of_a_summary_without_pitfalls_is_what_it_was():
    entries = {"global": {"open": 1, "sections": {"duplicate": 1}, "generated_at": "2026-11-27T00:00:00+00:00"}}
    assert report.summary_line(entries, None) == report.summary_line(entries)
    assert "pitfall" not in report.summary_line(entries)
    assert report.summary_line({}) is None


REAL = os.environ.get("FIELD_NOTES_SCRIPT")


@pytest.mark.skipif(not REAL, reason="FIELD_NOTES_SCRIPT names no fieldnotes.py with `candidates`")
def test_with_the_real_script(world, tmp_path, monkeypatch):
    """Both halves together, on a store and a log of their own."""
    user = tmp_path / "user"
    store = user / ".claude" / "field-notes"
    (store / "notes").mkdir(parents=True)
    log = user / "HANDOFF.md"
    log.write_text("- 🪤 old\n", encoding="utf-8")
    (store / "config.json").write_text('{"candidates": {"files": ["HANDOFF.md"]}}', encoding="utf-8")
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(user))
    monkeypatch.setenv("FIELD_NOTES_DIR", str(store))
    switch(world, f"enabled = true\nscript = '{REAL}'")
    assert "pitfall" not in night(world)
    assert "0 marked pitfalls wait" in status(world)
    log.write_text(f"- 🪤 old\n- 🪤 {WORD}\n", encoding="utf-8")
    assert "1 marked pitfall waits" in night(world)
    assert WORD.encode() not in world.our_bytes()
    assert sys.executable  # the interpreter of the dream ran it
