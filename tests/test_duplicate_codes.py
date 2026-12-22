"""Two facts that differ by a code are not one fact. A word of letters and digits (srv1, e5-large, ALPHA7) was neither a
word nor a number to the duplicate rule, so the night asked "merge?" of two different facts, and a yes lost one of them
(found while answering hermes-plugin-holographic#251, the same fix as hermes-dreaming#86)."""
from __future__ import annotations

import pytest

from dreamem.engine import dream


@pytest.mark.parametrize("a, b", [
    ("Do not edit, commit, push or open pull requests. Marker: ALPHA7.",
     "Do not edit, stage, commit, push or open pull requests. Marker: BRAVO9."),
    ("The spare key of the office door has the label ALPHA-7.", "The spare key of the office door has the label BRAVO-7."),
    ("The agent searches its memory with the model e5-large every night.",
     "The agent searches its memory with the model e5-small every night."),
    ("Резервная копия базы каждую ночь уходит на сервер srv1.", "Резервная копия базы каждую ночь уходит на сервер srv2."),
    ("Копия базы уходит с сервера srv1 на сервер srv2 каждую ночь.",
     "Копия базы уходит с сервера srv2 на сервер srv1 каждую ночь."),
])
def test_another_code_is_another_fact(a, b):
    assert not dream.duplicate_pair(a, b)[0]
    assert not dream.duplicate_pair(b, a)[0]


@pytest.mark.parametrize("a, b", [
    ("The office printer B1500 stands on the second floor near the window.",
     "The printer b1500 of the office: it stands near the window, on the second floor."),
    ("The office printer stands on the second floor near the window.",
     "The office printer B1500 stands on the second floor near the window."),
    ("Бот работает на версии 3 протокола с переезда.", "Бот работает на версии v3 протокола с переезда."),
    ("Отчёт приходит через 10 минут после сна, в ветку 30.", "Отчёт приходит через 10мин после сна, в ветку 30-ю."),
])
def test_a_retelling_with_the_same_code_or_one_code_more_stays_a_pair(a, b):
    assert dream.duplicate_pair(a, b)[0]
    assert dream.duplicate_pair(b, a)[0]
