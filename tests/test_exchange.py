"""The fact exchange with a Hermes agent (holographic-memory's fact bridge, ``holomem bridge``).

Requirements, in the user's words:
- when a pair of the exchange is set up and facts wait for the person's decision, the night asks about them — even a
  night with nothing else to ask (T-APR-10);
- the night only counts them, through holomem's own command: nothing of the facts — no text, no address, no
  fingerprint — lands in ~/.dreaming (5.1, 14);
- without a pair the night says nothing about it and runs nothing;
- when holomem cannot be run or fails, the night still runs and carries one alert with a code, never what the command
  printed;
- only the person closes the question; the agent cannot answer it on its own check.
"""
import io
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from dreamem import bridge, config, hooks, questions, review, run

ADDRESS = "0123456789abcdef0123456789abcdef:12"
FINGERPRINT = "f1:9a8b7c6d5e4f"
MARKER = "Marker 7g7g: the spare key hangs in the shed."  # what a broken holomem might print: never kept


def fake_holomem(world, *, exit_code=0, stdout=None) -> Path:
    """A holomem that logs its arguments and prints *stdout* (default: counts and one batch of addresses)."""
    stdout = stdout if stdout is not None else json.dumps({
        "pair": "p1", "send": {"pending": 3, "batches": [{"store": "global", "topic": "entity",
                                                           "items": [[1, ADDRESS, FINGERPRINT]]}]},
        "move": {"pending": 1, "held": 2, "batches": [], "note": MARKER}})
    script = world.root / "fake-holomem.py"
    log = world.root / "fake-holomem.log"
    script.write_text(
        "import json, sys\n"
        f"open({str(log)!r}, 'a', encoding='utf-8').write(json.dumps(sys.argv[1:]) + '\\n')\n"
        f"sys.stdout.write({stdout!r})\n"
        f"sys.exit({exit_code})\n", encoding="utf-8")
    world.homes.dreaming.mkdir(parents=True, exist_ok=True)
    world.homes.config.write_text(f"[bridge]\nholomem = ['{sys.executable}', '{script}']\n", encoding="utf-8")
    return log


def pair(world, name="p1"):
    folder = world.homes.holomem / "bridge" / name
    folder.mkdir(parents=True)
    (folder / "journal.db").write_bytes(b"")
    return folder


def calls(log: Path) -> list[list[str]]:
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []


def night(world) -> dict:
    assert run.run(world.homes, out=io.StringIO()) == 0
    return world.questions()


def exchange(doc) -> list[dict]:
    return [q for q in doc["questions"] if q["section"] == "exchange"]


def test_t_apr_10_a_night_with_only_facts_waiting_for_the_exchange_asks(world):
    log = fake_holomem(world)
    pair(world)
    doc = night(world)
    assert calls(log) == [["bridge", "candidates", "p1", "--json"]]
    (q,) = exchange(doc)
    assert (q["pair"], q["send"], q["move"], q["status"]) == ("p1", 3, 1, questions.GENERATED)
    assert [x["section"] for x in doc["questions"]] == ["exchange"], "nothing else to ask tonight"
    summary = json.loads(world.homes.summary.read_text(encoding="utf-8"))
    assert summary["profiles"]["global"]["open"] == 1 and summary["profiles"]["global"]["sections"] == {"exchange": 1}
    out = io.StringIO()
    hooks.session_start(world.homes, "claude-code", out=out)
    assert "1 memory question" in out.getvalue() and "1 fact bridge" in out.getvalue()
    printed = []
    review.show(world.homes, out=printed.append)
    assert any("pair p1: 3 fact(s) of memory may go to the Hermes agent, 1 fact(s) it sent" in p and "done, later" in p
               for p in printed)


def test_the_night_keeps_counts_only(world):
    fake_holomem(world)
    pair(world)
    night(world)
    review.show(world.homes, out=lambda _line: None)
    kept = world.our_bytes()
    for needle in (ADDRESS, FINGERPRINT, MARKER, ADDRESS.split(":")[0]):
        assert needle.encode("utf-8") not in kept


def test_without_a_pair_nothing_runs_and_nothing_is_said(world, monkeypatch):
    log = fake_holomem(world)
    (world.homes.holomem / "bridge" / "half").mkdir(parents=True)  # a folder with no journal is no pair
    doc = night(world)
    assert calls(log) == [] and exchange(doc) == [] and not doc["alerts"]
    world.homes.config.unlink()
    monkeypatch.setattr(bridge.shutil, "which", lambda _name: None)  # no holomem at all: still silent
    doc = night(world)
    assert exchange(doc) == [] and not doc["alerts"]


def test_nothing_waiting_asks_nothing(world):
    fake_holomem(world, stdout=json.dumps({"pair": "p1", "send": {"pending": 0, "batches": []},
                                           "move": {"pending": 0, "held": 4, "batches": []}}))
    pair(world)
    doc = night(world)
    assert exchange(doc) == [] and not doc["alerts"]


@pytest.mark.parametrize("exit_code, stdout, code", [
    (2, "pair p1: wrong_store\n", "wrong_store"),
    (3, MARKER + "\n", "exit_3"),
    (0, MARKER, "bad_output"),
    (0, json.dumps({"send": {"pending": "3"}, "move": {"pending": 1}}), "bad_output"),
])
def test_a_failing_holomem_gives_one_alert_with_a_code(world, exit_code, stdout, code):
    fake_holomem(world, exit_code=exit_code, stdout=stdout)
    pair(world, "p1")
    pair(world, "p2")
    doc = night(world)
    alerts = [a for a in doc["alerts"] if a["kind"] == "exchange_unavailable"]
    assert len(alerts) == 1 and alerts[0]["code"] == code and f"p1 ({code}), p2 ({code})" in alerts[0]["message"]
    assert exchange(doc) == []
    assert "last_success" in json.loads(world.homes.summary.read_text(encoding="utf-8")), "the night still counts"
    assert MARKER.encode("utf-8") not in world.our_bytes()


def test_each_failed_pair_is_named_with_its_own_code(world):
    script = fake_holomem(world)  # p1 answers, p2 is refused, p3 prints nothing usable
    world.root.joinpath("fake-holomem.py").write_text(chr(10).join([
        "import sys",
        "pair = sys.argv[3]",
        "if pair == 'p2':",
        "    sys.stdout.write('pair p2: wrong_store' + chr(10))",
        "    sys.exit(2)",
        "if pair == 'p3':",
        "    sys.exit(5)",
        "sys.stdout.write('{\"send\": {\"pending\": 1}, \"move\": {\"pending\": 0}}')", ""]), encoding="utf-8")
    assert script
    for name in ("p1", "p2", "p3"):
        pair(world, name)
    doc = night(world)
    (alert,) = [a for a in doc["alerts"] if a["kind"] == "exchange_unavailable"]
    assert alert["pairs"] == {"p2": "wrong_store", "p3": "exit_5"}
    assert "p2 (wrong_store), p3 (exit_5)" in alert["message"]
    assert [q["pair"] for q in exchange(doc)] == ["p1"]


def test_holomem_not_found_is_one_alert(world, monkeypatch):
    monkeypatch.setattr(bridge.shutil, "which", lambda _name: None)
    pair(world)
    doc = night(world)
    assert [(a["kind"], a["code"]) for a in doc["alerts"]] == [("exchange_unavailable", "holomem_not_found")]


def test_only_the_person_closes_the_exchange_question(world):
    fake_holomem(world)
    pair(world)
    doc = night(world)
    (q,) = exchange(doc)
    with pytest.raises(ValueError):
        questions.decide(dict(q), "done", by_agent="checked the inbox")
    assert questions.decide(q, "done") == {} and q["status"] == questions.DECIDED and q["by"] == questions.PERSON


def test_the_skill_has_the_agent_pick_first_and_ask_once():
    """Anton, 10.12 and 12.12.2026: at the bridge the agent keeps technical and unimportant facts back itself and asks
    one question for the rest, never batch after batch of ten (holomem bridge revision 5)."""
    text = (Path(__file__).resolve().parents[1] / "dreamem" / "skill" / "SKILL.md").read_text(encoding="utf-8")
    step = text[text.index("   - `exchange`"):text.index("   - any: **later**")]
    assert "holomem bridge exclude <pair> <batch_id>" in step and "never sends" in step
    assert "ONE question" in step and "already_decided" in step and "holomem bridge undo" in step
    assert "at\n     most 10 facts" not in step and "most 10 facts of one topic" not in step


def test_the_skill_guards_the_persons_answer_at_the_bridge():
    """Fable review 12.12.2026: `undo` without numbers returns everything kept back, so "that one back, and all" would
    send facts the person never saw; "never such" leaves the rest of a batch open; moving into the PC's memory keeps
    technical facts; nothing more is kept back once the person answered."""
    text = (Path(__file__).resolve().parents[1] / "dreamem" / "skill" / "SKILL.md").read_text(encoding="utf-8")
    step = " ".join(text[text.index("   - `exchange`"):text.index("   - any: **later**")].split())
    assert "holomem bridge undo <pair> <batch_id> N… with exactly those numbers" in step.replace("`", "")
    assert "never carry their answer over" in step and "keep nothing more back" in step
    assert "technical facts are useful here" in step and "already_sent" in step
    assert "how many you kept back" in step and "do not `resolve`" in step and "keep_back_with" in step


def holomem_line(printed: list[str]) -> str:
    (block,) = [p for p in printed if "pair p1:" in p]
    (line,) = [x.strip() for x in block.splitlines() if x.strip().startswith("holomem command:")]
    return line


def test_the_review_runs_holomem_as_the_night_did(world):
    """Codex review of PR #33: with `[bridge] holomem` set (holomem not on PATH), the night counted the facts through
    that command, but the review was told to run a bare `holomem` that is not there, so the question could never be
    shown or answered. The question names the command; run as printed, it reaches the same holomem."""
    log = fake_holomem(world)
    pair(world)
    night(world)
    printed = []
    review.show(world.homes, out=printed.append)
    line = holomem_line(printed)
    prefix = re.fullmatch(r"holomem command: `([^`]+)`", line).group(1)
    assert shlex.split(prefix) == bridge.command(config.load(world.homes)[0])
    subprocess.run([*shlex.split(prefix), "bridge", "show", "p1", "--purpose", "send"], stdin=subprocess.DEVNULL,
                   capture_output=True, check=True)
    assert calls(log)[-1] == ["bridge", "show", "p1", "--purpose", "send"]


def test_without_the_setting_the_review_runs_plain_holomem(world, monkeypatch):
    fake_holomem(world)
    pair(world)
    night(world)
    world.homes.config.unlink()  # the setting gone: holomem on PATH, as before
    monkeypatch.setattr(bridge.shutil, "which", lambda _name: str(world.root / "bin" / "holomem"))
    printed = []
    review.show(world.homes, out=printed.append, include_all=True)
    assert holomem_line(printed) == "holomem command: `holomem`"
    monkeypatch.setattr(bridge.shutil, "which", lambda _name: None)  # neither: the review is told so, not a guess
    printed = []
    review.show(world.homes, out=printed.append, include_all=True)
    assert holomem_line(printed).startswith("holomem command: not found")


def test_the_skill_runs_holomem_as_the_question_says():
    text = (Path(__file__).resolve().parents[1] / "dreamem" / "skill" / "SKILL.md").read_text(encoding="utf-8")
    step = " ".join(text[text.index("   - `exchange`"):text.index("   - any: **later**")].split())
    assert "`holomem command:`" in step, "the step points at the line `dreamem show` prints"
    commands = " ".join(text[text.index("## Commands"):].split())
    assert "holomem command:" in commands


def test_the_alert_names_the_command_the_night_ran(world):
    """Same finding: the alert told to run a bare `holomem bridge candidates <pair>` too."""
    fake_holomem(world, exit_code=3, stdout="")
    pair(world)
    doc = night(world)
    (alert,) = [a for a in doc["alerts"] if a["kind"] == "exchange_unavailable"]
    how = shlex.join(bridge.command(config.load(world.homes)[0]))
    assert f"`{how} bridge candidates <pair>`" in alert["message"]
