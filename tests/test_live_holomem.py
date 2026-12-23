"""The seam with holographic-memory: a night over a real store, an answer, and the printed calls made with the real tools.

The rest of the suite builds the store by hand (tests/world.py) and compares calls with recorded ones, so a rule of the
store that came later is not seen there: holographic-memory 0.12 refuses a merge that would drop a detail, and every
merge "with the text that keeps both" was refused while the tests here stayed green (review of 2026-12-23)."""
import io
import json
import sqlite3
import time

import pytest
from holomem import config as holomem_config
from holomem.memory import Context, Memory
from holomem.tools import Tools
from world import World

from dreamem import questions, review, run

SHORT = "The helpdesk bot answers in Spanish in the support chat and keeps the answers short and friendly"
WITH_PATH = "The helpdesk bot answers in Spanish in the support chat, config ~/.helpdesk/config.yaml"
BOTH = SHORT + ", config ~/.helpdesk/config.yaml"
FACT = "Office schedules for Helsinki start at noon"


class Live:
    """A machine whose holographic-memory store is written by holographic-memory itself."""

    def __init__(self, root):
        self.world = World(root, store=False)
        self.homes = self.world.homes
        self.db = self.homes.holomem / "memory_store.db"
        self.memory = Memory(holomem_config.load(), self.db)
        self.tools = Tools(self.memory, Context("claude-code", "s1", str(self.world.project)))
        self.world.say({2: ["Please check the sales report of the shop"]})

    def call(self, tool, **args):
        """What the tool answered; a refusal fails the test with the store's own words."""
        result, refused = self.tools.call(tool, args)
        assert not refused, f"{tool} {args} refused: {result}"
        return result

    def add(self, content, *, origin="said", days_old=1, **more):
        fid = self.call("memory_add", content=content, origin=origin, **more)["fact_id"]
        stamp = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(time.time() - days_old * 86400))
        con = sqlite3.connect(self.db)
        con.execute("update facts set created_at = ?, updated_at = ? where fact_id = ?", (stamp, stamp, fid))
        con.commit()
        con.close()
        return fid

    def night(self):
        assert run.run(self.homes, out=io.StringIO()) == 0
        return self.world.questions()["questions"]

    def ask(self, section):
        return [q for q in self.night() if q["section"] == section]

    def decide(self, q, answer, **more):
        out = []
        code = review.decide(self.homes, q["qid"], answer, out=out.append, **more)
        assert code == 0, out
        return json.loads(out[0]) if out[0].startswith("{") else {}

    def make(self, todo):
        return [self.call(c["tool"], **c["args"]) for c in todo.get("calls") or [todo["call"]]]

    def texts(self):
        return {r["fact_id"]: r["content"] for r in self.memory.store.read("select fact_id, content from facts")}


@pytest.fixture
def live(tmp_path, monkeypatch):
    for name in ("DREAMEM_HOME", "CLAUDE_CONFIG_DIR", "CODEX_HOME", "HOLOMEM_HOME", "DREAMEM_GEMINI_DIR"):
        monkeypatch.setenv(name, str(tmp_path / name))  # before anything reads a home: never the person's own
    monkeypatch.setenv("HOLOMEM_HOME", str(tmp_path / "m" / "holo"))
    machine = Live(tmp_path / "m")
    yield machine
    machine.memory.close()


# -- a merge with the text that keeps both ---------------------------------------------------------------------------

@pytest.mark.parametrize("by", [{}, {"verified": "the same rule, the path is in the config"}])
def test_two_retellings_become_one_fact_when_only_the_second_names_a_path(live, by):
    """The person (or the agent, on its check) answers with the text that keeps both: one fact with that text is left,
    and the pair is not asked about again."""
    live.add(SHORT, keywords=["tone"])
    live.add(WITH_PATH, keywords=["settings file"])
    (q,) = live.ask("duplicate")
    live.make(live.decide(q, "yes", text=BOTH, **by))
    assert list(live.texts().values()) == [BOTH]
    review.mark(live.homes, q["qid"], "applied", out=lambda *_: None)
    assert live.ask("duplicate") == []


def test_a_merge_with_a_new_text_keeps_the_keywords_of_both_facts(live):
    """Keywords are what finds a fact by a word its text does not hold: the merged fact is found by either's."""
    live.add(SHORT, keywords=["tone"])
    live.add(WITH_PATH, keywords=["settings"])
    (q,) = live.ask("duplicate")
    live.make(live.decide(q, "yes", text=BOTH))
    (fid,) = live.texts()
    for word in ("tone", "settings"):
        assert [r["fact_id"] for r in live.call("memory_search", query=word)["results"]] == [fid], word


def test_the_second_facts_own_text_can_be_the_one_that_stays(live):
    """The skill offers it: "or the second one's". The store holds that text already, so it is the second that stays."""
    live.add(SHORT)
    live.add(WITH_PATH)
    (q,) = live.ask("duplicate")
    assert q["copy"]["content"] == WITH_PATH  # the one that would go
    live.make(live.decide(q, "yes", text=WITH_PATH, verified="the same rule"))
    assert list(live.texts().values()) == [WITH_PATH]
    review.mark(live.homes, q["qid"], "applied", out=lambda *_: None)
    assert live.night() == []  # neither the pair nor the text the agent chose is asked about again


def test_the_first_facts_own_text_given_as_the_answer_is_a_merge(live):
    live.add(SHORT)
    live.add("The helpdesk bot answers in Spanish in the support chat and keeps the answers short")
    (q,) = live.ask("duplicate")
    live.make(live.decide(q, "yes", text=q["keep"]["content"]))
    assert list(live.texts().values()) == [SHORT]


def test_a_merge_the_store_refused_is_answered_again_with_a_text_in_the_same_review(live):
    """A plain "yes" the store turns down (the second says a detail) is not the end of the question: the way out it
    names is a text that keeps the detail, now, and not the same question every night."""
    live.add(SHORT)
    live.add(WITH_PATH)
    (q,) = live.ask("duplicate")
    todo = live.decide(q, "yes")
    refusal, refused = live.tools.call(todo["call"]["tool"], todo["call"]["args"])
    assert refused and "config.yaml" in str(refusal)
    review.mark(live.homes, q["qid"], "failed", detail="Not merged", out=lambda *_: None)
    live.make(live.decide(q, "yes", text=BOTH))
    assert list(live.texts().values()) == [BOTH]


# -- every answer a question takes is a call the store makes ---------------------------------------------------------

NEW = "Office schedules for Helsinki start at nine"
FACT_ANSWERS = ("yes", "no", "outdated", "changed", "wrong", "forget", "reject")
ASKED = [("new_fact", dict(origin="inferred", days_old=2), a) for a in FACT_ANSWERS] + \
        [("fact_decay", dict(origin="inferred", days_old=90), a)
         for a in ("keep", "outdated", "changed", "wrong", "forget")]


@pytest.mark.parametrize("section, made, answer", ASKED, ids=[f"{s}-{a}" for s, _, a in ASKED])
def test_the_store_takes_the_call_of_every_answer(live, section, made, answer):
    fid = live.add(FACT, **made)
    (q,) = live.ask(section)
    todo = live.decide(q, answer, text=NEW if answer in ("changed", "wrong") else None)
    live.make(todo)
    expected = {"outdated": None, "no": None, "forget": None, "changed": NEW, "wrong": NEW}.get(answer, FACT)
    assert live.texts().get(fid) == expected
    if expected == FACT:  # the text is as it was: what the answer did is in the fact's standing
        (now,) = live.call("memory_search", query="Helsinki schedules")["results"]
        said_so = answer in ("yes", "keep")
        assert now["origin"] == ("confirmed" if said_so else "inferred")
        assert bool(now.get("confirmations")) == said_so and (now["trust_score"] < 0.4) != said_so


def test_the_answers_checked_here_are_all_the_answers_there_are(live):
    """A new answer of these questions comes with its call checked against the store."""
    live.add(FACT, origin="inferred", days_old=2)
    (q,) = live.ask("new_fact")
    assert set(questions.answers(q)) == set(FACT_ANSWERS)
