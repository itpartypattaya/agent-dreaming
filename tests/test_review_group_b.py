"""What a night missed, answers that did not do what they say, and what a partial or missing source must not hide
(full review of 2026-12-23, group B)."""
import io
import json

import pytest
from test_live_holomem import FACT, live  # noqa: F401 - the fixture
from world import days_ago

from dreamem import questions, report, review, run
from dreamem.sources import codex

HOME = "Алексей живёт в Лиссабоне в районе Алфама"
MOVED = "Мы переехали, я теперь живу в Порту, а не в Лиссабоне"
MEETING = "Встречи клуба проходят по четвергам в баре"
GUESS = "Марина преподаёт испанский в языковой школе"


def night(world):
    assert run.run(world.homes, out=io.StringIO()) == 0
    return world.questions()


def of(doc, section):
    return [q for q in doc["questions"] if q["section"] == section]


def quiet(*_):
    return None


def printed(fn, *args, **kw):
    out = []
    return fn(*args, out=out.append, **kw), "\n".join(out)


# -- the person said otherwise ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("fact, message", [
    (HOME, MOVED),
    (MEETING, "Встречи клуба теперь проходят по средам, а не по четвергам"),
    ("В ноутбуке Алексея 8 ГБ оперативной памяти", "Поставил в ноутбук 16 ГБ оперативной памяти вместо 8"),
    ("Сайт клуба работает на WordPress", "Сайт клуба больше не работает на WordPress, мы снесли его"),
    ("Абонемент в зал стоит 1200 рублей в месяц", "Абонемент в зал теперь стоит 1500 рублей в месяц"),
    ("Марина ест арахис и орехи", "Марина не ест арахис, у неё аллергия"),
    ("The team meets on Thursdays at the bar", "The team now meets on Wednesdays, not Thursdays"),
])
def test_a_fact_the_person_contradicted_is_asked_about(world, fact, message):
    fid = world.fact(fact, origin="said", days_old=20)
    world.say({2: [message]})
    doc = night(world)
    (q,) = of(doc, "said_otherwise")
    assert q["fact_id"] == fid and q["status"] == questions.GENERATED
    assert message.encode() not in world.our_bytes()  # a reference, never the words
    code, text = printed(review.show, world.homes)
    assert code == 0 and message in text and fact in text
    assert message.encode() not in world.our_bytes()  # nor after it was shown


@pytest.mark.parametrize("fact, message", [
    (HOME, "Мы едем на выходные в Лиссабон, а не в Мадрид"),                       # says nothing against it
    (HOME, "Я живу в Лиссабоне, а не в Мадриде"),                                  # says the same
    (MEETING, "Сегодня встреча клуба в баре в среду, а не в четверг"),            # one day only
    (MEETING, "Встречи клуба проходят по четвергам, пришло 14 человек"),          # another number, of something else
    (MEETING, "Перенеси встречи клуба на среду, можешь? Не по четвергам"),        # a request
    ("Сервер клуба слушает порт 8095", "Дашборд открылся на порту 8096"),         # another thing
    ("Абонемент в зал стоит 1200 рублей в месяц", "Если бы абонемент в зал стоил 1500 рублей в месяц, я бы не ходил"),
])
def test_what_only_resembles_a_contradiction_is_not_asked_about(world, fact, message):
    world.fact(fact, origin="said", days_old=20)
    world.say({2: [message]})
    assert of(night(world), "said_otherwise") == []


def test_a_message_older_than_the_fact_or_its_confirmation_says_nothing_against_it(world):
    fid = world.fact(HOME, origin="said", days_old=20)
    world.say({2: [MOVED]})
    world.sql("insert into fact_confirmations (fact_id, confirmed_at) values (?, datetime('now', '-1 day'))", (fid,))
    assert of(night(world), "said_otherwise") == []
    world.sql("delete from fact_confirmations")
    world.sql("update facts set updated_at = datetime('now', '-1 day')")
    assert of(night(world), "said_otherwise") == []


def test_the_answer_changes_the_fact_and_the_same_words_are_not_asked_about_again(world):
    fid = world.fact(HOME, origin="said", days_old=20)
    world.say({2: [MOVED]})
    (q,) = of(night(world), "said_otherwise")
    assert of(world.questions(), "new_candidate") == []  # the same message is not a second question
    world.reply()
    code, out = printed(review.decide, world.homes, q["qid"], "changed", text="Алексей живёт в Порту")
    call = json.loads(out)["call"]
    assert code == 0 and call["tool"] == "memory_change" and call["args"]["expect"] == {str(fid): q["version_id"]}
    review.mark(world.homes, q["qid"], "failed", detail="busy", out=quiet)
    (q,) = of(night(world), "said_otherwise")  # the call was not made: the question comes back
    review.decide(world.homes, q["qid"], "keep", out=quiet)
    review.mark(world.homes, q["qid"], "applied", out=quiet)
    assert of(night(world), "said_otherwise") == []


def test_words_no_longer_in_the_session_are_not_guessed_at(world):
    world.fact(HOME, origin="said", days_old=20)
    path = world.say({2: [MOVED]})
    night(world)
    path.unlink()
    _, text = printed(review.show, world.homes)
    assert HOME not in text and of(world.questions(), "said_otherwise")[0]["status"] == questions.GONE


# -- still true? -----------------------------------------------------------------------------------------------------

def test_what_the_person_said_long_ago_is_asked_about_one_a_night_the_oldest_first(world):
    world.fact("Поставщик привозит зерно по вторникам утром", origin="said", days_old=120)
    oldest = world.fact(MEETING, origin="confirmed", days_old=200, rc=9)
    world.fact("Бухгалтер Ольга присылает отчёт в пятницу", origin="said", days_old=60)
    world.say({2: ["проверь отчёт по продажам"]})
    (q,) = of(night(world), "fact_decay")
    assert q["fact_id"] == oldest and "200 days" in report.question_text(q)


def test_a_fact_that_is_alive_is_not_asked_whether_it_still_holds(world):
    confirmed = world.fact(MEETING, origin="said", days_old=200)
    world.sql("insert into fact_confirmations (fact_id, confirmed_at) values (?, datetime('now', '-60 day'))", (confirmed,))
    world.fact(GUESS, origin="said", days_old=200)
    rule = world.fact("Алексей предпочитает короткие ответы без вступлений", origin="said", days_old=200)
    world.sql("update facts set category = 'user_pref' where fact_id = ?", (rule,))
    world.say({2: ["Марина преподаёт испанский и сегодня в языковой школе"]})
    assert of(night(world), "fact_decay") == []


# -- what the queue held back ----------------------------------------------------------------------------------------

def test_facts_the_person_said_do_not_crowd_out_an_agents_conclusion(world):
    names = ["Астана", "Берлин", "Вена", "Глазго", "Дублин", "Ереван", "Женева", "Загреб", "Измир", "Йорк", "Краков",
             "Лион", "Мадрид", "Неаполь", "Осло", "Прага", "Рига", "София", "Таллин", "Ульм", "Флоренция", "Хельсинки",
             "Цюрих", "Чикаго", "Шанхай", "Эдинбург", "Юрмала", "Ярославль", "Архангельск", "Бостон", "Варшава"]
    for i, n in enumerate(names):
        world.fact(f"{n} — город, куда возил сувениры продавец номер {i + 100}", origin="said", days_old=1)
    fid = world.fact(GUESS, origin="inferred", days_old=4)
    assert [q["fact_id"] for q in of(night(world), "new_fact")] == [fid]


def test_a_report_about_an_old_text_is_not_held_against_the_new_one(world):
    fid = world.fact(MEETING, origin="said", days_old=40)
    world.outcome("corrected", "stale_version", named=[fid], correction="по средам", days_old=3)
    world.change(fid, "Встречи клуба проходят по средам в баре")
    world.outcome("dead_end", "other", emitted=[fid], days_old=1)
    assert of(night(world), "outcome") == []
    world.outcome("corrected", "stale_version", named=[fid], correction="по субботам", days_old=0.5)
    (q,) = of(night(world), "outcome")  # a report about the text it has now is
    assert q["outcome"]["correction"] == "по субботам" and q["outcome"]["attempts"] == 2


def test_a_confirmed_text_is_not_offered_for_a_confirmation_again(world):
    fid = world.fact(GUESS, origin="said", days_old=55)
    world.sql("insert into fact_confirmations (fact_id, confirmed_at) values (?, datetime('now', '-35 day'))", (fid,))
    world.say({3: [GUESS], 2: [GUESS]})
    assert [q for q in night(world)["questions"] if q["section"] in ("confirm", "promotion")] == []


def test_a_fact_of_a_pair_is_in_no_other_question_that_night(world):
    a = world.fact("Поставщик кофе Arabica Beans привозит зерно по вторникам утром", origin="inferred", days_old=3)
    b = world.fact("Поставщик кофе Arabica Beans привозит зёрна по вторникам", origin="inferred", days_old=2)
    qs = night(world)["questions"]
    assert [q["section"] for q in qs if q["status"] == questions.GENERATED] == ["duplicate"]
    held = [q for q in qs if q.get("fact_id") in (a, b)]
    assert held and all(q["status"] == questions.DEFERRED for q in held)  # another night, if the pair stays


# -- answers that did not do what they say ---------------------------------------------------------------------------

def _answered(live, answer, **more):  # noqa: F811
    live.add(FACT, origin="inferred", days_old=2)
    (q,) = live.ask("new_fact")
    live.make(live.decide(q, answer, **more))
    review.mark(live.homes, q["qid"], "applied", out=quiet)
    return q["fact_id"]


def test_no_means_the_fact_is_no_longer_recalled(live):  # noqa: F811
    _answered(live, "no")
    assert live.call("memory_search", query="Helsinki schedules")["results"] == []


@pytest.mark.parametrize("answer, more", [("no", {}), ("outdated", {}), ("changed", {"text": "Helsinki opens at nine"}),
                                          ("wrong", {"text": "Helsinki opens at nine"})])
def test_an_answer_the_person_did_not_give_is_taken_back(live, answer, more):  # noqa: F811
    fid = _answered(live, answer, **more)
    (check,) = live.ask("unbacked")
    live.make(live.decide(check, "not-mine"))
    assert live.texts() == {fid: FACT}
    assert [r["fact_id"] for r in live.call("memory_search", query="Helsinki schedules")["results"]] == [fid]


def test_an_older_no_that_ended_nothing_has_nothing_to_take_back():
    """Before this version "no" lowered the trust only: a revert would undo whatever else last changed the fact."""
    q = {"qid": "Q1-ab12", "section": "unbacked", "fact_id": 7, "store": "x", "status": "shown",
         "about": {"qid": "Q2-cd34", "section": "new_fact", "answer": "no"}}
    assert questions.decide(q, "not-mine") == {}


def test_taking_an_answer_back_leaves_a_later_change_alone(live):  # noqa: F811
    fid = _answered(live, "changed", text="Helsinki opens at nine")
    later = "Helsinki opens at eleven"
    live.call("memory_change", fact_id=fid, content=later, origin="said")
    (check,) = live.ask("unbacked")
    call = live.decide(check, "not-mine")["call"]
    result, refused = live.tools.call(call["tool"], call["args"])
    assert refused or result.get("status") == "changed_since", result
    assert live.texts() == {fid: later}


def test_a_forget_names_what_was_merged_into_the_fact_by_the_night(live):  # noqa: F811
    """The fact and its merged copies are erased together: the call is held to the copies there were."""
    fid = live.add(FACT, origin="inferred", days_old=2)
    copy = live.add("Office schedules for Helsinki start at noon sharp", origin="inferred", days_old=2)
    live.call("memory_merge", **{"fact_id": fid, "from": [copy]})
    (q,) = live.ask("new_fact")
    todo = live.decide(q, "forget")
    assert set(todo["call"]["args"]["expect"]) == {str(fid), str(copy)}
    live.make(todo)
    assert live.texts() == {}


def test_a_save_the_store_did_not_make_is_not_recorded_as_saved(live):  # noqa: F811
    """memory_add answers with a fact's id and stores nothing when the text is that fact's past."""
    fid = live.add("Анна живёт в Тбилиси")
    live.call("memory_change", fact_id=fid, content="Анна живёт в Батуми", origin="said")
    live.world.say({1: ["Мы с мужем Олегом живём теперь в Тбилиси и рады"]})
    q = live.ask("new_candidate")[0]
    todo = live.decide(q, "save", text="Анна живёт в Тбилиси")
    (answer,) = live.make(todo)
    assert answer["stored"] is False
    code, out = printed(review.mark, live.homes, q["qid"], "applied", fact_id=answer["fact_id"])
    assert code == 2 and "stored" in out
    review.mark(live.homes, q["qid"], "failed", detail="not stored", out=quiet)
    assert live.ask("new_candidate") != []  # not lost: it comes back


def test_later_does_not_reopen_an_answer_that_was_carried_out(world):
    world.fact(GUESS, origin="inferred", days_old=2)
    q = night(world)["questions"][0]
    review.decide(world.homes, q["qid"], "reject", out=quiet)
    review.mark(world.homes, q["qid"], "applied", out=quiet)
    code, out = printed(review.decide, world.homes, q["qid"], "later")
    after = world.questions()["questions"][0]
    assert code == 2 and "undo" in out and after["status"] == questions.APPLIED and after["answer"] == "reject"


# -- sources that cannot be read whole -------------------------------------------------------------------------------

def test_nothing_about_a_fact_is_shown_while_the_store_cannot_say_what_was_forgotten(world):
    fid = world.fact(GUESS, origin="inferred", days_old=2)
    night(world)
    world.forget(fid)
    away = world.db.with_name("offline.db")
    world.db.rename(away)
    for as_json in (False, True):
        _, text = printed(review.show, world.homes, as_json=as_json)
        assert GUESS not in text
    out = io.StringIO()
    assert run.forget_sweep(world.homes, out=out) == 1 and "cannot be read" in out.getvalue()
    away.rename(world.db)
    _, text = printed(review.show, world.homes)
    assert GUESS not in text and GUESS.encode() not in (world.homes.profile("global") / "questions.json").read_bytes()


@pytest.mark.parametrize("keep", ["between blocks", "inside a block"])
def test_an_archive_cut_off_is_a_partial_reading_with_what_it_still_holds(world, keep):
    import zstandard

    path = world.rollout([(days_ago(1), "user", "первая реплика")], zst=True, plain=False)[0]
    lines = zstandard.ZstdDecompressor().decompressobj().decompress(path.read_bytes())
    c = zstandard.ZstdCompressor().compressobj()
    head = c.compress(lines) + c.flush(zstandard.COMPRESSOBJ_FLUSH_BLOCK)
    tail = c.compress(lines.replace("первая".encode(), "вторая".encode())) + c.flush()
    path.write_bytes(head if keep == "between blocks" else head + tail[:-5])
    msgs, cov = codex.read(world.homes.codex_session_dirs(), 0)
    assert "первая реплика" in [m.text for m in msgs]
    assert cov.status == "partial" and "bad_zstd" in cov.reasons


def test_an_archive_of_two_frames_is_read_whole(world):
    import zstandard

    path = world.rollout([(days_ago(1), "user", "первая реплика")], zst=True, plain=False)[0]
    first = zstandard.ZstdDecompressor().decompressobj().decompress(path.read_bytes())
    last = first.splitlines(keepends=True)[-1].replace("первая".encode(), "вторая".encode())
    path.write_bytes(path.read_bytes() + zstandard.ZstdCompressor(write_checksum=True).compress(last))
    msgs, cov = codex.read(world.homes.codex_session_dirs(), 0)
    assert [m.text for m in msgs] == ["первая реплика", "вторая реплика"] and cov.status == "complete"


def test_a_run_of_no_profile_is_an_error_and_not_a_night(world):
    out = io.StringIO()
    assert run.run(world.homes, only=["typo"], out=out) == 2 and "typo" in out.getvalue()
    assert run.due(world.homes)
    assert run.run(world.homes, only=["global"], out=io.StringIO()) == 0  # the only one there is: a whole night
    assert not run.due(world.homes)


def test_a_run_of_some_profiles_leaves_the_night_due(world, monkeypatch):
    from dreamem import config

    whole = config.profiles(world.homes, config.load(world.homes)[0])
    other = config.Profile(**{**whole[0].__dict__, "name": "other"})
    monkeypatch.setattr(config, "profiles", lambda *_: [*whole, other])
    assert run.run(world.homes, only=["other"], out=io.StringIO()) == 0
    assert run.due(world.homes)


@pytest.mark.parametrize("what", ["failed", "applied"])
def test_what_a_tool_said_is_screened_before_it_is_kept(world, what):
    world.fact(GUESS, origin="inferred", days_old=2)
    q = night(world)["questions"][0]
    review.decide(world.homes, q["qid"], "yes", out=quiet)
    review.mark(world.homes, q["qid"], what, detail="refused: password=FAKE_123456789zz!", out=quiet)
    _, text = printed(review.show, world.homes, include_all=True)
    assert b"FAKE_123456789zz" not in world.our_bytes() and "FAKE_123456789zz" not in text
