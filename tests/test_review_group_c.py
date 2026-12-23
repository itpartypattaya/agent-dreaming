"""The small findings of the full review of 2026-12-23 (group C): what stays after a forget, a command run during a pass,
dates, settings in another encoding, which of two facts stays."""
import io
import json
import subprocess
from datetime import datetime, timezone

import pytest
from test_exchange import fake_holomem, pair
from test_live_holomem import live  # noqa: F401 - the fixture
from world import World, days_ago

from dreamem import bridge, candidates, cli, config, hooks, questions, report, review, run
from dreamem.engine import dream
from dreamem.fsutil import read_json
from dreamem.lock import Lock

SECRET = "Кладовщик Семён живёт над пекарней на втором этаже"
FRIDAY = "Магазин закрывается в девять вечера по пятницам"


def night(world):
    assert run.run(world.homes, out=io.StringIO()) == 0
    return world.questions()


def quiet(*_):
    return None


def printed(fn, *args, **kw):
    out = []
    return fn(*args, out=out.append, **kw), "\n".join(out)


def opened(world):
    return read_json(world.homes.summary)["profiles"]["global"]["open"]


def session_line(world):
    out = io.StringIO()
    assert hooks.session_start(world.homes, "codex", out=out) == 0
    return out.getvalue()


# -- what stays after a forget ---------------------------------------------------------------------------------------

def test_a_review_leaves_no_copy_of_a_fact_forgotten_since_the_night(world):
    """The person forgot it in another session; nobody ran `forget-sweep`, and no night followed."""
    fid = world.fact(SECRET, origin="inferred", days_old=2)
    night(world)
    assert SECRET.encode() in (world.homes.profile("global") / "dream.json").read_bytes()
    world.forget(fid)
    assert printed(review.show, world.homes)[0] == 0
    assert SECRET.encode() not in world.our_bytes()


def test_an_answered_forget_leaves_no_copy(world):
    fid = world.fact(SECRET, origin="inferred", days_old=2)
    (q,) = [q for q in night(world)["questions"] if q.get("fact_id") == fid]
    assert review.decide(world.homes, q["qid"], "forget", out=quiet) == 0
    world.forget(fid)
    code, text = printed(review.mark, world.homes, q["qid"], "applied", detail=f"forgotten: {SECRET}")
    assert code == 0 and text == f"{q['qid']}: applied"
    assert SECRET.encode() not in world.our_bytes()


def test_a_forget_swept_before_it_was_marked_is_still_carried_out(world):
    """`memory_forget`, then `dreamem show` in another session, then `dreamem applied`."""
    fid = world.fact(SECRET, origin="inferred", days_old=2)
    (q,) = [q for q in night(world)["questions"] if q.get("fact_id") == fid]
    review.decide(world.homes, q["qid"], "forget", out=quiet)
    world.forget(fid)
    review.show(world.homes, out=quiet)
    assert review.mark(world.homes, q["qid"], "applied", out=quiet) == 0
    assert questions.find(world.questions(), q["qid"])["status"] == questions.APPLIED


@pytest.mark.parametrize("how", ["show", "forget-sweep"])
def test_a_question_about_a_forgotten_fact_is_not_counted_as_waiting(world, how):
    fid = world.fact(SECRET, origin="inferred", days_old=2)
    night(world)
    assert opened(world) == 1 and "1 memory question" in session_line(world)
    world.forget(fid)
    if how == "show":
        review.show(world.homes, out=quiet)
    else:
        run.forget_sweep(world.homes, out=io.StringIO())
    assert opened(world) == 0
    summary = read_json(world.homes.summary)
    assert report.summary_line(summary["profiles"]) is None


def test_the_other_questions_stay_open_after_a_forget(world):
    fid = world.fact(SECRET, origin="inferred", days_old=2)
    other = world.fact(FRIDAY, origin="inferred", days_old=2)
    night(world)
    world.forget(fid)
    text = printed(review.show, world.homes)[1]
    assert FRIDAY in text and opened(world) == 1
    (q,) = [q for q in world.questions()["questions"] if q.get("fact_id") == other]
    assert q["status"] == questions.SHOWN and q["content"] == FRIDAY


@pytest.mark.parametrize("act", ["decide", "failed", "undo"])
def test_a_question_about_a_forgotten_fact_takes_nothing_and_does_not_come_back(world, act):
    fid = world.fact(SECRET, origin="inferred", days_old=2)
    (q,) = [q for q in night(world)["questions"] if q.get("fact_id") == fid]
    world.forget(fid)
    run.forget_sweep(world.homes, out=io.StringIO())
    code, text = printed(review.decide, world.homes, q["qid"], "yes") if act == "decide" else \
        printed(review.mark, world.homes, q["qid"], act)
    assert code == (1 if act == "decide" else 2) and "forgotten" in text  # 1: changed since the night, as elsewhere
    assert q["qid"] not in printed(review.show, world.homes)[1] and opened(world) == 0


def test_an_answered_forget_leaves_the_questions_when_the_store_is_away(world):
    """The project's disk was unplugged between `memory_forget` and `dreamem applied`."""
    fid = world.fact(SECRET, origin="inferred", days_old=2)
    (q,) = [q for q in night(world)["questions"] if q.get("fact_id") == fid]
    review.decide(world.homes, q["qid"], "forget", out=quiet)
    world.forget(fid)
    away = world.db.with_suffix(".away")
    world.db.rename(away)
    code, text = printed(review.mark, world.homes, q["qid"], "applied", detail=SECRET)
    assert code == 0 and "forget-sweep" in text  # what only the store can find is owed, and said
    for name in ("questions.json", "report.md", "dream.json"):
        path = world.homes.profile("global") / name
        assert not path.exists() or SECRET.encode() not in path.read_bytes()
    away.rename(world.db)
    assert run.forget_sweep(world.homes, out=io.StringIO()) == 0
    assert SECRET.encode() not in world.our_bytes()


def test_a_forget_marked_applied_but_not_made_removes_nothing(world):
    fid = world.fact(SECRET, origin="inferred", days_old=2)
    (q,) = [q for q in night(world)["questions"] if q.get("fact_id") == fid]
    review.decide(world.homes, q["qid"], "forget", out=quiet)
    review.mark(world.homes, q["qid"], "applied", out=quiet)
    assert (world.homes.profile("global") / "dream.json").exists()


def test_a_reason_that_says_forgotten_does_not_pass_for_a_sweep(world):
    fid = world.fact(SECRET, origin="inferred", days_old=2)
    (q,) = [q for q in night(world)["questions"] if q.get("fact_id") == fid]
    review.decide(world.homes, q["qid"], "yes", out=quiet)
    review.mark(world.homes, q["qid"], "failed", detail="forgotten", out=quiet)
    assert SECRET in printed(review.show, world.homes)[1]  # nobody forgot it: the question comes back
    world.forget(fid)
    review.show(world.homes, out=quiet)
    assert SECRET.encode() not in world.our_bytes() and opened(world) == 0


@pytest.mark.parametrize("section", ["new_fact", "duplicate"])
def test_a_question_an_older_version_swept_is_closed_too(world, section):
    """0.12 left it `failed`, and took a merge's two facts away with their ids."""
    fid = world.fact(SECRET, origin="inferred", days_old=2)
    doc = night(world)
    world.forget(fid)
    (q,) = doc["questions"]
    for k in questions.FACT_WORDS:
        q.pop(k, None)
    q.update(section=section, status="failed", failure="forgotten", content=None)
    if section == "duplicate":
        q.pop("fact_id")
    (world.homes.profile("global") / "questions.json").write_text(json.dumps(doc), encoding="utf-8")
    assert "No open memory questions" in printed(review.show, world.homes)[1]
    assert opened(world) == 0


def test_an_answer_about_a_fact_forgotten_after_it_was_shown_is_refused(world):
    fid = world.fact(SECRET, origin="inferred", days_old=2)
    (q,) = [q for q in night(world)["questions"] if q.get("fact_id") == fid]
    review.show(world.homes, out=quiet)
    world.forget(fid)  # another session
    code, text = printed(review.decide, world.homes, q["qid"], "yes")
    assert code == 1 and "forgotten" in text and "memory_feedback" not in text  # 1: changed since it was shown
    assert SECRET.encode() not in world.our_bytes()


def test_an_answer_whose_fact_was_forgotten_before_its_call_is_not_an_answer(world):
    fid = world.fact(SECRET, origin="inferred", days_old=2)
    (q,) = [q for q in night(world)["questions"] if q.get("fact_id") == fid]
    review.decide(world.homes, q["qid"], "yes", out=quiet)
    world.forget(fid)
    review.show(world.homes, out=quiet)
    assert "Answered" not in (world.homes.profile("global") / "report.md").read_text(encoding="utf-8")
    assert questions.settled(questions.find(world.questions(), q["qid"])) is False


def test_a_copy_that_cannot_be_deleted_is_said_not_a_crash(world, monkeypatch):
    """On Windows a file another program holds open cannot be deleted."""
    from pathlib import Path
    fid = world.fact(SECRET, origin="inferred", days_old=2)
    night(world)
    world.forget(fid)
    real = Path.unlink

    def held(self, *a, **kw):
        if self.name == "dream.json":
            raise PermissionError(13, "in use")
        return real(self, *a, **kw)

    monkeypatch.setattr(Path, "unlink", held)
    code, text = printed(review.show, world.homes)
    assert code == 0 and "forget-sweep" in text and SECRET not in text
    assert run.forget_sweep(world.homes, out=io.StringIO()) == 1


# -- a command run during a pass --------------------------------------------------------------------------------------

@pytest.mark.parametrize("argv", [["show"], ["decide", "{q}", "yes"], ["applied", "{q}"], ["verify", "{q}"], ["forget-sweep"]])
def test_a_command_during_a_pass_says_so_and_does_nothing(world, monkeypatch, capsys, argv):
    world.fact(FRIDAY, origin="inferred", days_old=2)
    qid = night(world)["questions"][0]["qid"]
    for name, value in world.env.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr("dreamem.review.Lock", lambda path, wait=0: Lock(path, wait=0.1))
    monkeypatch.setattr("dreamem.run.Lock", lambda path, wait=0: Lock(path, wait=0.1))
    before = world.questions()
    with Lock(world.homes.lock):
        code = cli.main([a.format(q=qid) for a in argv])
    assert code == 3 and "try again in a minute" in capsys.readouterr().out
    assert world.questions() == before


# -- settings ---------------------------------------------------------------------------------------------------------

def test_settings_in_another_encoding_are_named_not_a_crash(world):
    (world.homes.holomem / "config.toml").write_bytes('# моя память\nscope = "global"\n'.encode("cp1251"))
    out = io.StringIO()
    assert run.status(world.homes, out=out) == 0
    assert "config.toml" in out.getvalue() and "UnicodeDecodeError" in out.getvalue()
    out = io.StringIO()
    assert run.run(world.homes, out=out) == 0  # the night is not lost
    assert "UnicodeDecodeError" in out.getvalue()


def test_settings_saved_by_notepad_are_read(world, tmp_path):
    other = World.make_store(tmp_path / "elsewhere" / "facts.db")
    (world.homes.holomem / "config.toml").write_bytes(f"db_path = '{other}'\n".encode("utf-8-sig"))
    store = config.holomem_store(world.homes)
    assert store.path == other and store.problems == []
    world.homes.config.parent.mkdir(parents=True, exist_ok=True)
    world.homes.config.write_bytes('max_questions = 3\n'.encode("utf-8-sig"))
    assert config.load(world.homes)[0]["max_questions"] == 3 and config.load(world.homes)[1] == []
    config.set_time(world.homes, "23:00")
    settings, problems = config.load(world.homes)
    assert (settings["max_questions"], settings["dream_time"], problems) == (3, "23:00", [])


def test_a_store_with_a_hash_in_its_path_keeps_its_confirmations(world, tmp_path):
    db = World.make_store(tmp_path / "a#b" / "memory#1.db")
    said = world.fact(FRIDAY, origin="confirmed", db=db)
    bare = world.fact(SECRET, origin="inferred", db=db)
    world.sql("insert into fact_confirmations (fact_id, confirmed_at) values (?, '2026-12-01 10:00:00')", (bare,), db)
    assert dream.confirmed_facts(str(db)) == {said, bare}
    assert set(dream.last_confirmations(str(db))) == {bare}
    assert [p.name for p in tmp_path.rglob("*") if p.name in ("a", "memory")] == []  # SQLite made one beside it


# -- dates ------------------------------------------------------------------------------------------------------------

NIGHT = datetime(2026, 12, 22, 17, 30, 47, tzinfo=timezone.utc)  # 00:30 of the 23rd seven hours ahead


@pytest.fixture
def seven_ahead(monkeypatch):
    """The person's computer is seven hours ahead of UTC, whatever the one that runs the tests is."""
    from datetime import timedelta
    here = timezone(timedelta(hours=7))

    class Local(datetime):
        def astimezone(self, tz=None):
            return super().astimezone(tz or here)

    monkeypatch.setattr(report, "datetime", Local)


def test_the_date_of_the_night_is_the_persons(world, seven_ahead):
    line = report.summary_line({"global": {"open": 1, "generated_at": NIGHT.isoformat(), "sections": {"new_fact": 1}}})
    assert line.startswith("Dreaming 2026-12-23: 1 memory question")
    world.fact(FRIDAY, origin="inferred", days_old=2)
    night(world)
    path = world.homes.profile("global") / "questions.json"
    path.write_text(json.dumps({**world.questions(), "generated_at": NIGHT.isoformat()}), encoding="utf-8")
    assert "Night of 2026-12-23 00:30" in printed(review.show, world.homes)[1]


def said(world, *lines):
    from dreamem.sources import claude_code
    world.claude_file([world.claude_line(t, ts=ts) for t, ts in lines])
    return claude_code.read(world.homes.claude_projects, days_ago(60), days_ago(-1))[0]


@pytest.mark.parametrize("first, second", [
    ("I have 2 dogs in my apartment", "I have 3 dogs in my apartment"),
    ("У меня дома живёт кот", "У меня дома живёт пёс"),
    ("Я ем мясо каждый день", "Я не ем мясо каждый день"),
    ("I have a brother named Alexander", "I have a brother named Alexandra"),
    ("Мой брат живёт в Новосибирске", "Мой брат живёт в Новороссийске"),
])
def test_two_different_things_said_are_two_candidates(world, first, second):
    found = candidates.find(said(world, (first, days_ago(3)), (second, days_ago(1))), [], b"key")
    assert sorted(c["days"] for c in found) == [1, 1]


def test_the_same_thing_said_on_two_days_is_one_candidate(world):
    found = candidates.find(said(world, ("I have 2 dogs in my apartment", days_ago(3)),
                                 ("In my apartment I have 2 dogs", days_ago(1))), [], b"key")
    assert [c["days"] for c in found] == [2]


def test_the_days_of_a_candidate_are_counted_where_the_person_lives(world):
    """23:00 and 01:00 seven hours ahead of UTC: two days for them, one in UTC."""
    from zoneinfo import ZoneInfo
    evening = datetime(2026, 12, 20, 16, 0, tzinfo=timezone.utc).timestamp()
    from dreamem.sources import Message
    msgs = [Message(**{**m.__dict__, "ts": ts}) for m, ts in
            zip(said(world, ("I have 2 dogs in my apartment", days_ago(1)), ("I have 2 dogs in my apartment", days_ago(2))),
                (evening, evening + 2 * 3600))]
    assert [c["days"] for c in candidates.find(msgs, [], b"key", ZoneInfo("Etc/GMT-7"))] == [2]
    assert [c["days"] for c in candidates.find(msgs, [], b"key", timezone.utc)] == [1]


# -- which of two facts stays -----------------------------------------------------------------------------------------

def test_what_the_person_said_stays_over_an_agents_longer_conclusion(world):
    said_ = world.fact("Алексей живёт в Лиссабоне в районе Алфама с семьёй", origin="said", days_old=40)
    guess = world.fact("Алексей живёт в Лиссабоне в районе Алфама с семьёй и собакой", origin="inferred", days_old=3)
    (q,) = [q for q in night(world)["questions"] if q["section"] == "duplicate"]
    assert (q["keep"]["fact_id"], q["copy"]["fact_id"]) == (said_, guess)
    assert q["copy"]["covered"] is False and any("собак" in w for w in q["copy"]["extra_words"])
    code, text = printed(review.decide, world.homes, q["qid"], "yes", verified="сравнил оба текста")
    assert code == 2 and "собак" in text  # the agent may not drop, or slip in, what only the conclusion says


@pytest.mark.parametrize("more, shown", [(" с 2019", "2019"), (", дом 12", "12")])
def test_a_number_only_the_conclusion_says_is_shown_too(world, more, shown):
    """holographic-memory refuses such a merge; the question must not look as if nothing would be lost."""
    text = "Алексей живёт в Лиссабоне в районе Алфама с семьёй"
    world.fact(text, origin="said", days_old=40)
    world.fact(text + more, origin="inferred", days_old=3)
    (q,) = [q for q in night(world)["questions"] if q["section"] == "duplicate"]
    assert q["copy"]["covered"] is False and shown in q["copy"]["extra_words"]
    assert shown in report.question_text(q).split("only the second has:")[1]
    assert review.decide(world.homes, q["qid"], "yes", verified="сравнил оба текста", out=quiet) == 2


def test_of_two_facts_the_person_said_the_fuller_one_stays(world):
    world.fact("Алексей живёт в Лиссабоне в районе Алфама с семьёй", origin="said", days_old=40)
    fuller = world.fact("Алексей живёт в Лиссабоне в районе Алфама с семьёй и собакой", origin="confirmed", days_old=3)
    (q,) = [q for q in night(world)["questions"] if q["section"] == "duplicate"]
    assert q["keep"]["fact_id"] == fuller and q["copy"]["covered"] is True


# -- the bridge, the texts ----------------------------------------------------------------------------------------------

def test_the_bridge_is_asked_without_a_console_window(world, monkeypatch):
    fake_holomem(world)
    pair(world)
    seen = []
    real = subprocess.run
    monkeypatch.setattr(subprocess, "CREATE_NO_WINDOW", 0x08000000, raising=False)
    monkeypatch.setattr(bridge.subprocess, "run", lambda *a, **kw: seen.append(kw.get("creationflags")) or
                        real(*a, **{k: v for k, v in kw.items() if k != "creationflags"}))
    bridge.count(world.homes, config.load(world.homes)[0])
    assert seen == [0x08000000]
