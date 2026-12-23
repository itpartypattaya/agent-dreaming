"""An answer about a Claude Code note deletes or replaces a file that has no history: it is the note the person was shown,
all of it was shown, and a copy goes only while the other one is there (review of 2026-12-23)."""
import io
import json
from pathlib import Path

import pytest

from dreamem import review, run

SAME = "The office printer on the second floor needs the blue cartridge and restarts itself every Monday morning"
START = ("The nightly deployment pipeline publishes project reports for regional marketing teams and sends detailed "
         "customer analytics to the development department every working week at ")


def night(world, section):
    assert run.run(world.homes, out=io.StringIO()) == 0
    return [q for q in world.questions()["questions"] if q["section"] == section]


def printed(fn, *a, **k):
    out = []
    return fn(*a, out=out.append, **k), "\n".join(out)


@pytest.fixture
def copies(world):
    """Two notes that say the same, and the question about them."""
    world.note("printer", "", SAME)
    world.note("cartridge", "", SAME)
    world.say({1: ["please check the sales report"]})
    (q,) = night(world, "note_duplicate")
    return q


@pytest.fixture
def note_and_fact(world):
    world.note("printer", "", SAME)
    fid = world.fact(SAME, origin="said")
    world.say({1: ["please check the sales report"]})
    (q,) = night(world, "note_duplicate")
    assert q["fact"]["fact_id"] == fid
    return q


BY = pytest.mark.parametrize("by", [{}, {"verified": "the same text in both"}], ids=["person", "agent"])


def rewrite(path):
    Path(path).write_text("---\nname: x\n---\n\nThe printer was given away\n", encoding="utf-8")


def remove(path):
    Path(path).unlink()


@BY
@pytest.mark.parametrize("happened", [rewrite, remove])
def test_a_note_is_not_dropped_when_the_other_copy_went_before_the_answer(world, copies, by, happened):
    happened(copies["other"]["path"])
    code, out = printed(review.decide, world.homes, copies["qid"], "drop-note", **by)
    assert code == 1 and "changed" in out and '"edit"' not in out


@BY
@pytest.mark.parametrize("happened", [rewrite, remove])
def test_a_note_is_not_dropped_when_the_other_copy_went_after_the_answer(world, copies, by, happened):
    """Minutes may pass between the answer and the edit: the last look is `verify`, right before it."""
    assert printed(review.decide, world.homes, copies["qid"], "drop-note", **by)[0] == 0
    happened(copies["other"]["path"])
    code, out = printed(review.verify, world.homes, copies["qid"])
    assert code == 1 and "ok" not in out


@BY
def test_a_note_is_not_dropped_when_the_fact_that_said_the_same_was_forgotten(world, note_and_fact, by):
    world.forget(note_and_fact["fact"]["fact_id"])
    code, out = printed(review.decide, world.homes, note_and_fact["qid"], "drop-note", **by)
    assert code == 1 and '"edit"' not in out


def test_a_note_is_not_dropped_when_the_fact_that_said_the_same_changed_after_the_answer(world, note_and_fact):
    assert printed(review.decide, world.homes, note_and_fact["qid"], "drop-note")[0] == 0
    world.change(note_and_fact["fact"]["fact_id"], "The office printer was given away")
    assert printed(review.verify, world.homes, note_and_fact["qid"])[0] == 1


@BY
def test_a_copy_is_dropped_while_the_other_is_as_shown(world, copies, by):
    code, out = printed(review.decide, world.homes, copies["qid"], "drop-note", **by)
    assert code == 0 and '"delete"' in out
    assert printed(review.verify, world.homes, copies["qid"])[0] == 0


# -- all of the note is shown ------------------------------------------------------------------------------------------

LONG = "The hosting panel is checked every week by the person on duty. " * 9 + "Only Vera keeps the recovery sheet."


def test_a_note_an_answer_may_replace_is_shown_to_its_last_word(world):
    world.note("ops", "", LONG)
    world.say({1: ["please check the sales report"]})
    (q,) = night(world, "note_decay")
    _, shown = printed(review.show, world.homes)
    assert q["content"].endswith("recovery sheet.") and "Only Vera keeps the recovery sheet." in shown


def test_two_long_copies_are_shown_whole_before_one_is_dropped(world):
    world.note("ops", "", LONG)
    world.note("ops-copy", "", LONG)
    world.say({1: ["please check the sales report"]})
    assert night(world, "note_duplicate")
    _, shown = printed(review.show, world.homes)
    assert shown.count("Only Vera keeps the recovery sheet.") >= 2


def test_a_long_fact_is_shown_whole(world):
    world.fact("The hosting panel is checked every week by the person on duty, " * 8 + "and Vera has the sheet",
               origin="inferred", days_old=2)
    assert night(world, "new_fact")
    assert "and Vera has the sheet" in printed(review.show, world.homes)[1]


def test_a_note_with_a_secret_is_still_not_shown(world):
    world.note("ops", "", LONG + " The panel password: Zx9abcd77qq")
    world.say({1: ["please check the sales report"]})
    night(world, "note_decay")
    assert "Zx9abcd77qq" not in printed(review.show, world.homes)[1]
    assert b"Zx9abcd77qq" not in world.our_bytes()


# -- the note is the one that contradicts the fact -----------------------------------------------------------------------

def test_of_two_notes_that_start_alike_the_contradicting_one_is_named_and_shown(world):
    world.note("a-noon", "", START + "noon")
    world.note("b-15", "", START + "15")
    world.fact(START + "12", origin="inferred", days_old=50)
    world.say({1: ["please check the sales report"]})
    (q,) = night(world, "conflict")
    assert q["note"]["name"] == "b-15"
    _, shown = printed(review.show, world.homes)
    line = next(x for x in shown.splitlines() if q["qid"] in x)
    assert "every working week at 15" in line and "b-15" in line
    code, out = printed(review.decide, world.homes, q["qid"], "note-outdated")
    assert code == 0 and "b-15.md" in out and "a-noon.md" not in out


def test_a_forgotten_fact_takes_the_note_shown_beside_it_out_of_the_questions(world):
    world.note("b-15", "", START + "15")
    fid = world.fact(START + "12", origin="inferred", days_old=50)
    world.say({1: ["please check the sales report"]})
    assert night(world, "conflict")
    world.forget(fid)
    review.show(world.homes, out=lambda *_: None)
    (q,) = [q for q in world.questions()["questions"] if q["section"] == "conflict"]
    assert "every working week" not in str(q)


@pytest.mark.parametrize("section, answer", [("conflict", "note-outdated"), ("conflict", "note-changed"),
                                             ("note_decay", "outdated"), ("note_decay", "changed")])
def test_a_note_question_of_an_earlier_version_edits_nothing(world, section, answer):
    """0.11.2 asked from the first 160 characters, and could name another note that starts alike. After the update the
    old questions are there until the next night."""
    world.note("b-15", "", START + "15")
    world.fact(START + "12", origin="inferred", days_old=50)
    world.say({1: ["please check the sales report"]})
    (q,) = night(world, section)
    path = world.homes.profile("global") / "questions.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    for old in doc["questions"]:  # as 0.11.2 wrote it
        old.pop("whole", None), old.pop("note_content", None)
    path.write_text(json.dumps(doc), encoding="utf-8")
    code, out = printed(review.decide, world.homes, q["qid"], answer, text="new text" if "changed" in answer else None)
    assert code == 2 and "dreamem run" in out
    (again,) = night(world, section)  # and the next pass asks it again, whole
    assert printed(review.decide, world.homes, again["qid"], answer, text="new text" if "changed" in answer else None)[0] == 0
