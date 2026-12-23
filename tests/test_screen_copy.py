"""The filter of secrets is holographic-memory's own: what the memory refuses, the night does not read either (review of
2026-12-23: the copy kept here had fallen behind)."""
import io
from pathlib import Path

import pytest
from holomem.engine import screen as theirs

from dreamem import engineapi, review, run
from dreamem.engine import holo_screen as ours

SECRETS = ["Пароль почты Веры kotik2019", "Password of the club admin panel Zx9abcd77", "Пин-код карты 4821",
           "The staging credentials: admin/Hunter22x", "токен hf_" + "aB3dE5fG7hJ9kL1mN3pQ5rS7", "CVV карты 123"]
PLAIN = ["Пароль пользователя alex2024 сброшен", "Anchorage, AK 99501", "SORT_KEY=created_at orders the list",
         "Пароль от роутера хранится в менеджере паролей", "Магазин закрывается в девять вечера по пятницам"]


def test_the_copy_is_the_filter_of_the_memory_these_tests_run_with():
    """Raising the version of holographic-memory in pyproject.toml fails here until the file is copied again."""
    text = Path(ours.__file__).read_text(encoding="utf-8")
    note, start = text.split('"""', 1)
    assert note and all(line.startswith("#") for line in note.splitlines())
    assert '"""' + start == Path(theirs.__file__).read_text(encoding="utf-8")


@pytest.mark.parametrize("text", SECRETS)
def test_a_secret_said_in_a_sentence_is_one(text):
    assert engineapi.classify(text) == "secret"


@pytest.mark.parametrize("text", PLAIN)
def test_a_sentence_about_a_secret_holds_none(text):
    assert engineapi.classify(text) is None


def test_such_a_message_is_not_read_and_such_an_answer_not_recorded(world):
    world.fact("Марина преподаёт испанский в языковой школе", origin="inferred", days_old=2)
    world.say({1: [SECRETS[0]]})
    assert run.run(world.homes, out=io.StringIO()) == 0
    doc = world.questions()
    assert doc["screened"]["secret"] == 1
    out = []
    assert review.decide(world.homes, doc["questions"][0]["qid"], "wrong", text=SECRETS[0], out=out.append) == 2
    assert b"kotik2019" not in world.our_bytes()
