"""The filter of secrets is holographic-memory's own: what the memory refuses, the night does not read either (review of
2026-12-23: the copy kept here had fallen behind)."""
import io
import time
from pathlib import Path

import pytest
from holomem.engine import screen as theirs

from dreamem import engineapi, review, run
from dreamem.engine import holo_screen as ours

SECRETS = ["Пароль почты Веры kotik2019", "Password of the club admin panel Zx9abcd77", "Пин-код карты 4821",
           "The staging credentials: admin/Hunter22x", "токен hf_" + "aB3dE5fG7hJ9kL1mN3pQ5rS7", "CVV карты 123"]
PLAIN = ["Пароль пользователя alex2024 сброшен", "Anchorage, AK 99501", "SORT_KEY=created_at orders the list",
         "Пароль от роутера хранится в менеджере паролей", "Магазин закрывается в девять вечера по пятницам"]
# Everyday sentences the filter of holographic-memory 0.20.0 took for a secret or an order (fixed in 0.21.0)
EVERYDAY = [  # the first lines, an ordinary sentence after the place a password is kept in: refused up to 0.21.8
            "The password is stored with KeePassXC2, rotated on May 12, 2026", "The password is stored with KeePassXC2, it is backed up daily",
            # a list of something else, and a place in another language
            "- сервер: backups/Photos2024", "- роутер: tp-link / ArcherC80", "- книга: vera / Kitty2019", "Acceso al repositorio: acme/Tienda2025",
            # what is written with a slash itself: a project, a repository, a service by its name
            "Доступ к проекту: acme/Stage2Prod", "Доступ к проекту на сервере: acme/Stage2Prod", "Access to the repo: acme/Shop12App",
            "Логин в Notion: vera/Team2Hub",
            # the id of a request beside a password: refused in 0.21.4
            "For password resets, the request ID is AbC123xyz789", "The API key was rotated, request ID: AbC123xyz789",
            "Der Passwortmanager ist Bitwarden", "Ich habe das Adminpasswort gestern geändert",
            # refused up to 0.21.3, and the next line up to 0.21.2
            "The router password is written on Keenetic4G", "The password is stored with KeePassXC2",
            "Марк хранит пароль от Wi-Fi в KeePassXC2", "Доступ к серверу: VPN/WireGuard2024", "Логин в Instagram: itparty/pattaya2024",
            "Пароль от Wi-Fi Марк хранит в KeePassXC2", "The wifi password is stored in KeePassXC2",
            "Пароль пользователя Alex2024 сброшен", "Номер заказа 4532 0151 1283 0366",
            "Карта лояльности Лента 2600123456789012", "Token address TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t",
            "Ключ Figma файла AbCdEfGh1234567890XyZ", "Lena's credentials: MBA/CFA2019Level3",
            "Пароль сервера Prod2026 находится в сейфе", "Пароль сервера Prod2026 нужно сменить"]
# ...and what stands in the same words and is one
STILL = [  # the first lines: a login with a file or a folder named shortly before it, let through in 0.21.13
         "Datei hochgeladen – Login: vera/Kitty2019", "Die Datei enthält Login: vera/Kitty2019", "Shared folder login: vera/Kitty2019",
         "In folder backups — Login: vera/Kitty2019", "文件已上传 账号: vera/Kitty2019",
         # a login with its password in a list, and after the words for access in other languages, let through up to 0.21.12
         "Доступы:\n- почта: example.com\n- сервер: vera / Kitty2019", "- сервер: vera / Kitty7Cat", "Credentials:\n- site: example.com\n- panel: vera / Kitty2019",
         "Zugang zum Server: vera/Kitty2019", "Acceso al servidor: vera/Kitty2019", "Обліковий запис: vera/Kitty2019", "账号: vera/Kitty2019",
         # a login and a password of two words around one to three digits, let through up to 0.21.11
         "Доступ к серверу: vera/Kitty7Cat", "Логин: vera/Dragon12Fire", "Учётка в CRM: vera/Sunny3Day", "Логин: Vera/Kitty7Cat",
         "Доступ к серверу проекта: vera/Horse123Battery", "Login: vera/Winter9Storm", "Login zum Server: vera/Kitty7Cat",
         # a password after the place it is kept in, in the forms let through up to 0.21.8
         "Die Kennwörter liegen im Tresor: Zx9abcd77", "Das Passwort liegt im Tresor, es ist Büro2026",
         "Het wachtwoord ligt in de kluis en is kotik2019", "Пароль сменили, номер заявки: Summer2026, это новый пароль",
         # a password in one German or Dutch word with what it is for, let through up to 0.21.5
         "Mein Standardpasswort ist Sommer2026!", "Das Adminpasswort lautet Haus2024", "Het wifiwachtwoord is Huis2024",
         "Das Adminpasswort liegt im Tresor, es ist kotik2019",
         # a number that is the password, or may be, with the words of a request about it
         "Пин-код — номер заявки: 482190", "The PIN is the ticket number: 482190", "I changed the door PIN, order number: 482190",
         "The password was reset by Vera, ticket number: Zx9abcd77 is the new password",
         # a password after the place it is kept in, let through up to 0.21.3
         "Пароль хранится в KeePassXC2, он Zx9abcd77", "The password is stored in KeePassXC2, it is Zx9abcd77",
         # and a login and its password, up to 0.21.2
         "Доступ к серверу: admin/Summer2024", "Учётка vera/Kitty2019", "Login: admin/Summer2024",
         "Пароль сервера Summer2024", "Password for Vera KittyCat2019", "Order paid with card 4111111111111111",
         "My Visa is 4111111111111111", "Пин-код телефона Веры 4821", "Credentials: VERA/KittyCat2019",
         "Ключ шифрования файла AbC123xyz789QweRty456",
         # shaped like a name: the filter of 0.21.0 let these through
         "Пароль сервера Summer2024 работает", "Пароль сервера Summer2024 сохрани", "Ключ шифрования проекта Bluebird2024Phoenix",
         # the key given outright: the filter of 0.21.1 took it for the project's name
         "Ключ шифрования проекта: Bluebird2024Phoenix хранится в сейфе", "Ключ проекта — Bluebird2024Phoenix нужно сменить"]

# The filter lets these through since 0.21.5; the night's own rule about a word for a password and a value after a colon
# (engine dream._password_marker_unsafe) is stricter, and such a message is still not read
ONLY_THE_FILTER = ["The password was reset by Vera, ticket number: INC0045321. The new password is in Bitwarden.",
                   "The password was reset by Vera, ticket number: INC0045321", "Пароль сбросила Вера, ID заявки: AbC123xyz789"]


def test_the_copy_is_the_filter_of_the_memory_these_tests_run_with():
    """Raising the version of holographic-memory in pyproject.toml fails here until the file is copied again."""
    text = Path(ours.__file__).read_text(encoding="utf-8")
    note, start = text.split('"""', 1)
    assert note and all(line.startswith("#") for line in note.splitlines())
    assert '"""' + start == Path(theirs.__file__).read_text(encoding="utf-8")


@pytest.mark.parametrize("before", ["Доступ к серверу: vera/", "Login: vera/"], ids=["access", "login"])
@pytest.mark.parametrize("end", ["1", ""], ids=["number", "none"])
def test_a_long_word_in_capitals_after_a_login_is_judged_at_once(before, end):
    """The night puts every message through the filter, so one of them must not keep it from ending. Up to 0.21.10 the filter tried
    every way to divide a run of capitals into words, and 60 of them would take hours. The length grows step by step: a relapse
    fails at some 30 letters and does not hang the suite."""
    for length in range(16, 65, 2):  # 64: the longest second part of "login/password" the filter takes
        best = float("inf")
        for letters in ("ABCD", "BCDA", "CDAB"):  # the best of three, for a busy machine; the night remembers a text it has seen
            start = time.perf_counter()
            engineapi.classify(before + (letters * 16)[:length - len(end)] + end)
            best = min(best, time.perf_counter() - start)
        assert best < 0.1, f"{length} letters: {best:.2f} s"


@pytest.mark.parametrize("text", SECRETS)
def test_a_secret_said_in_a_sentence_is_one(text):
    assert engineapi.classify(text) == "secret"


@pytest.mark.parametrize("text", STILL)
def test_a_secret_in_the_words_of_an_everyday_sentence_is_one(text):
    assert engineapi.classify(text) == "secret"


@pytest.mark.parametrize("text", ONLY_THE_FILTER)
def test_the_night_is_stricter_than_the_filter_about_a_value_after_a_colon(text):
    assert ours._recall_problem(text) is None
    assert engineapi.classify(text) == "secret"


@pytest.mark.parametrize("text", PLAIN + EVERYDAY)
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


@pytest.mark.parametrize("text", EVERYDAY)
def test_an_everyday_sentence_is_read_and_a_fact_that_says_it_is_asked_about(world, text):
    fid = world.fact(text, origin="inferred", days_old=2)
    world.say({1: [text]})
    assert run.run(world.homes, out=io.StringIO()) == 0
    doc = world.questions()
    assert not doc["screened"].get("secret") and not doc["screened"].get("injection")
    assert [q["content"] for q in doc["questions"] if q.get("fact_id") == fid] == [text]
