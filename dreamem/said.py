"""A fact the person has contradicted since: «теперь живу в Порту, а не в Лиссабоне» under «живёт в Лиссабоне».

The engine sets facts against the memory notes only; a message that says a fact otherwise merely stopped counting as a
mention of it. Here such a pair becomes a question about the fact (``said_otherwise``). Rules, no model, and strict on
purpose — a wrong pair costs the person a question: one sentence, newer than the fact's text and its last confirmation,
about the same thing, that names another number, turns a negation around, or says what the old state was replaced with
("X, а не Y", "вместо Y", "instead of Y" — Y being what the fact says).

As with the candidates, no word of the person's is kept: the question holds a reference and digests, and the review
reads the sentence again from the CLI's session file.
"""
from __future__ import annotations

import hashlib
import hmac
import re
from pathlib import Path

from . import candidates, engineapi
from .engine import dream
from .fsutil import read_json, write_json
from .paths import Homes

PER_NIGHT = 3
FILE = "said-otherwise.json"  # in a profile's state: pairs already answered (digests only)

# True for a day: not a change of the fact.
TODAY = re.compile(r"\b(сегодня|вчера|позавчера|завтра|послезавтра|на этой неделе|на днях|в этот раз|"
                   r"today|yesterday|tonight|tomorrow|this (week|time))\b", re.I)
# What the old state was replaced with: the words after it, up to the end of the clause, are the old state.
INSTEAD = re.compile(r"(?:\bа\s+не|\bвместо|\binstead\s+of|\brather\s+than|,\s*not)\s+([^,.;:!?()—–]{1,60})", re.I)

# About the same thing, for another number or a turned negation: (stems shared, share of the fact's stems) — two are
# enough only when they are nearly all a short fact says.
ABOUT = ((3, 0.5), (2, 0.66))
MIN_SHARED = 2  # for "instead of": the old state is named — that, and one more word of the fact


def _sentences(text: str):
    for s in candidates.SENT_SPLIT.split(text):
        s = s.strip()
        if 12 <= len(s) <= 300:
            yield s


def _asserts(s: str) -> bool:
    """A plain statement: not a question, a command, a supposition, code or a quote, nor about one day only."""
    return not ("?" in s or candidates.NOISE.search(s) or any(rx.search(s) for rx in (
        TODAY, candidates.HYPOTHETICAL, candidates.COMMAND, candidates.QUESTION_START)))


def _root(word: str) -> str:
    """A stem that meets another person and tense of a short verb too: «живу» and «живёт»."""
    stem = dream._neg_stem(word)
    return stem[:-1] if len(stem) == 4 and stem[-1] in "уюаяиыеёо" else stem


def _roots(text: str) -> frozenset:
    """The stems of the words that carry the meaning, as the engine reads them, …"""
    return frozenset(_root(t.replace("ё", "е")) for t in dream.sig_tokens(text) if not t.isdigit())


def _all_roots(text: str) -> frozenset:
    """… and of the four-letter ones it leaves out («живу», «кофе»)."""
    short = {w for w in re.findall(r"[^\W\d_]{4}(?![^\W_])", dream._norm(text).replace("ё", "е"))
             if w not in dream.SETTINGS.STOPWORDS}
    return _roots(text) | {_root(w) for w in short}


def _contradicts(fact: str, sentence: str) -> bool:
    mine, theirs = _all_roots(fact), _all_roots(sentence)
    numbers = dream._numbers(fact)
    for m in INSTEAD.finditer(sentence):
        old = m.group(1)
        was = _all_roots(old)
        if (was & mine or dream._numbers(old) & numbers) and (theirs - was) & mine and \
                len(theirs & mine) >= MIN_SHARED:
            return True
    mine, theirs = _roots(fact), _roots(sentence)
    n = len(mine & theirs)
    return any(n >= least and n / len(mine) >= share for least, share in ABOUT) and dream.contradicts(fact, sentence)


def pair_key(fact: str, clause: str) -> str:
    return hashlib.sha256(f"{engineapi.fingerprint(fact)}\0{clause}".encode()).hexdigest()[:32]


def find(messages, facts: list[dict], key: bytes, answered=frozenset()) -> list[dict]:
    """``{fact_id, ref, clause, ts, pair}`` of at most PER_NIGHT facts, the latest contradiction first. *facts*:
    ``{fact_id, content, since}`` — the time the text was written or last confirmed."""
    known = [f for f in facts if f.get("since") is not None]
    by_root: dict[str, set[int]] = {}
    for i, f in enumerate(known):
        for r in _all_roots(f["content"]):
            by_root.setdefault(r, set()).add(i)
    found: dict[int, dict] = {}
    for m in sorted(messages, key=lambda m: -m.ts):
        if candidates.pasted(m.text):
            continue
        for s in _sentences(m.text):
            if not _asserts(s):
                continue
            hits: dict[int, int] = {}
            for r in _all_roots(s):
                for i in by_root.get(r, ()):
                    hits[i] = hits.get(i, 0) + 1
            for i in sorted((i for i, n in hits.items() if n >= MIN_SHARED), key=lambda i: (-hits[i], i)):
                fact = known[i]
                if fact["fact_id"] in found or m.ts <= fact["since"] or not _contradicts(fact["content"], s):
                    continue
                clause = candidates.mac(key, s)
                pair = pair_key(fact["content"], clause)
                if pair not in answered:
                    found[fact["fact_id"]] = {"fact_id": fact["fact_id"], "ref": candidates.reference(key, m),
                                              "clause": clause, "ts": m.ts, "pair": pair}
    return list(found.values())[:PER_NIGHT]


def sentence_of(homes: Homes, key: bytes, q: dict) -> str | None:
    """The person's sentence of a question, read again now — None when it is no longer there as it was."""
    m = candidates.resolve(homes, key, q.get("ref") or {})
    if m is None:
        return None
    return next((s for s in _sentences(m.text) if hmac.compare_digest(candidates.mac(key, s), str(q.get("clause")))),
                None)


def answered(state_dir: Path) -> frozenset:
    data = read_json(state_dir / FILE, {})
    return frozenset(data) if isinstance(data, dict) else frozenset()


def answer(state_dir: Path, q: dict, on: bool) -> None:
    """Record (or, on undo and a refused call, drop) that this sentence was asked about against this text."""
    if q.get("section") != "said_otherwise" or not q.get("pair"):
        return
    data = read_json(state_dir / FILE, {}) or {}
    data = data if isinstance(data, dict) else {}
    if on:
        data[q["pair"]] = {"fact_id": q.get("fact_id"), "at": q.get("decided_at")}
    else:
        data.pop(q["pair"], None)
    write_json(state_dir / FILE, data)
