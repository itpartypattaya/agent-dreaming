"""holographic-memory's fact store, read-only (``mode=ro``): versions, origins, tombstones. Never written here."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ORIGINS = ("said", "confirmed", "inferred")


def connect(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"{Path(path).resolve().as_uri()}?mode=ro", uri=True, timeout=5)


def _columns(conn, table: str) -> set[str]:
    return {r[1] for r in conn.execute(f"pragma table_info({table})")}


def facts_state(path: Path | None, ids) -> dict[int, dict]:
    """{fact_id: {version_id, content, origin, status}} of each fact's head version — the newest that is not a
    correction, as holographic-memory checks ``expect`` against: ``current``, or ``ended`` for a fact that no longer
    holds — id and text from one statement; origin as the engine reads it (a confirmation turns an inference or an
    unknown origin into ``confirmed``). Empty when the store is missing or older."""
    ids = sorted({int(i) for i in ids if str(i).isdigit()})
    if path is None or not ids or not Path(path).exists():
        return {}
    out: dict[int, dict] = {}
    conn = connect(path)
    try:
        cols = _columns(conn, "fact_versions")
        if not cols:
            return {}
        marks = ",".join("?" * len(ids))
        origin = "src_origin" if "src_origin" in cols else "null"
        for fid, vid, text, org, status in conn.execute(
                f"select fact_id, version_id, content, {origin}, status from fact_versions "
                f"where status != 'corrected' and fact_id in ({marks}) order by fact_id, seq desc, version_id desc",
                ids):
            if int(fid) not in out:
                out[int(fid)] = {"version_id": vid, "content": text, "origin": org if org in ORIGINS else None,
                                 "status": status}
        if "category" in _columns(conn, "facts"):  # holographic's own label: user_pref is the person's (0.9.1)
            for fid, category in conn.execute(f"select fact_id, category from facts where fact_id in ({marks})", ids):
                if int(fid) in out:
                    out[int(fid)]["category"] = category
        if _columns(conn, "fact_merges"):  # what was merged into it: a forget erases those texts too
            for fid, copy, vid in conn.execute(
                    f"select m.into_fact_id, m.from_fact_id, max(v.version_id) from fact_merges m join fact_versions v "
                    f"on v.fact_id = m.from_fact_id and v.status != 'corrected' where m.into_fact_id in ({marks}) "
                    f"group by m.into_fact_id, m.from_fact_id", ids):
                if int(fid) in out:
                    out[int(fid)].setdefault("copies", {})[str(copy)] = vid
        if _columns(conn, "fact_confirmations"):
            for (fid,) in conn.execute(f"select distinct fact_id from fact_confirmations where fact_id in ({marks})", ids):
                rec = out.setdefault(int(fid), {"version_id": None, "content": None, "origin": None, "status": None})
                if rec["origin"] in (None, "inferred"):
                    rec["origin"] = "confirmed"
    except sqlite3.Error:
        return out
    finally:
        conn.close()
    return out


def current_texts(path: Path | None) -> list[str]:
    """The text of every fact that holds now (its current version; a store without history: the facts table)."""
    if path is None or not Path(path).exists():
        return []
    conn = connect(path)
    try:
        if _columns(conn, "fact_versions"):
            return [r[0] for r in conn.execute("select content from fact_versions where status='current'")]
        return [r[0] for r in conn.execute("select content from facts")]
    except sqlite3.Error:
        return []
    finally:
        conn.close()


def current_facts(path: Path | None) -> list[tuple[int, str]]:
    """(fact_id, text) of every fact that holds now (its current version)."""
    if path is None or not Path(path).exists():
        return []
    conn = connect(path)
    try:
        if _columns(conn, "fact_versions"):
            return [(int(i), t) for i, t in conn.execute(
                "select fact_id, content from fact_versions where status='current'")]
        return [(int(i), t) for i, t in conn.execute("select fact_id, content from facts")]
    except sqlite3.Error:
        return []
    finally:
        conn.close()


def fact_text(path, fact_id) -> str | None:
    """The current text of *fact_id*, or None (no store, no such fact)."""
    if not path or not str(fact_id).isdigit() or not Path(path).exists():
        return None
    conn = connect(Path(path))
    try:
        row = conn.execute("select content from facts where fact_id = ?", (int(fact_id),)).fetchone()
        return row[0] if row else None
    except sqlite3.Error:
        return None
    finally:
        conn.close()


def standing(path: Path | None) -> dict[int, float]:
    """{fact_id: when its current text was written or last confirmed by a person} (Unix time)."""
    if path is None or not Path(path).exists():
        return {}
    conn = connect(path)
    try:
        recorded = "v.recorded_at" if "recorded_at" in _columns(conn, "fact_versions") else "null"
        joined = "left join fact_versions v on v.fact_id = f.fact_id and v.status = 'current'" \
            if _columns(conn, "fact_versions") else ""
        rows = conn.execute(f"select f.fact_id, coalesce(nullif({recorded if joined else 'null'}, ''), f.updated_at, "
                            f"f.created_at) from facts f {joined}").fetchall()
        if _columns(conn, "fact_confirmations"):
            rows += conn.execute("select fact_id, confirmed_at from fact_confirmations").fetchall()
    except sqlite3.Error:
        return {}
    finally:
        conn.close()
    out: dict[int, float] = {}
    for fid, at in rows:
        when = _stamp(at)
        if when is not None:
            out[int(fid)] = max(when, out.get(int(fid), when))
    return out


def _stamp(value) -> float | None:
    """A store's time (UTC when it names no zone) as Unix time."""
    try:
        when = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (when if when.tzinfo else when.replace(tzinfo=timezone.utc)).timestamp()


def readable(path: Path | None) -> bool:
    """Whether the store can say now what was forgotten: its file is there, opens and holds facts. "Nothing was
    forgotten" and "nobody could look" are different answers."""
    if path is None or not Path(path).exists():
        return False
    try:
        conn = connect(path)
    except sqlite3.Error:
        return False
    try:
        conn.execute("select 1 from facts limit 1").fetchone()
        return True
    except sqlite3.Error:
        return False
    finally:
        conn.close()


def forgotten(path: Path | None) -> set[int]:
    if path is None or not Path(path).exists():
        return set()
    conn = connect(path)
    try:
        if not _columns(conn, "forgotten"):
            return set()
        return {int(r[0]) for r in conn.execute("select fact_id from forgotten")}
    except sqlite3.Error:
        return set()
    finally:
        conn.close()


# The outcome journal (holographic-memory 0.4+, ``experience = true``): which facts a recall or search offered, at which
# version, and what the agent reported after. A report is the agent's, not the person's: it confirms nothing and changes
# nothing here, it only raises a question for the person.
WENT_WRONG = ("corrected", "dead_end")
# Reasons that say something about the fact's text. wrong_entity, irrelevant, missing_evidence and answer_error are
# about the search or the answer, not about whether the fact still holds.
ABOUT_THE_FACT = ("stale_version", "other")
OFFERED_TIMES = 2  # a fact no correction names is asked about once it was offered this many times when it went wrong


def _refs(value) -> list[tuple[int, int]]:
    out = []
    for r in value if isinstance(value, list) else []:
        if isinstance(r, dict) and type(r.get("fact_id")) is int and type(r.get("version_id")) is int:
            out.append((r["fact_id"], r["version_id"]))
    return out


def went_wrong(path: Path | None) -> list[dict]:
    """Facts the journal holds against: each ``{fact_id, version_id, events, named, attempts, last_at, correction}``
    — named by the correction of an outcome that went wrong for a reason about the fact, or offered in
    OFFERED_TIMES such attempts. Reports are counted per version: one about a text the fact no longer has says nothing
    of the text it has now. ``version_id`` is the newest version that has enough of them; ``correction`` its newest
    correction line. Only outcomes still active (not revised by a later one) count. Empty without a journal."""
    if path is None or not Path(path).exists():
        return []
    conn = connect(path)
    try:
        if not (_columns(conn, "memory_outcomes") and _columns(conn, "memory_attempts")):
            return []
        rows = conn.execute("select o.event_id, o.attempt_id, o.created_at, o.payload, a.emitted "
                            "from memory_outcomes o join memory_attempts a on a.attempt_id = o.attempt_id "
                            "order by o.created_at").fetchall()
    except sqlite3.Error:
        return []
    finally:
        conn.close()
    events = []
    for event_id, attempt_id, created_at, payload, emitted in rows:
        try:
            p, e = json.loads(payload), json.loads(emitted)
        except (TypeError, ValueError):
            continue
        if isinstance(p, dict):
            events.append((str(event_id), str(attempt_id), float(created_at or 0), p, e))
    revised = {str(p.get("supersedes")) for *_, p, _ in events if p.get("supersedes")}
    facts: dict[tuple[int, int], dict] = {}
    for event_id, attempt_id, at, p, emitted in events:
        if event_id in revised or p.get("outcome") not in WENT_WRONG or p.get("reason") not in ABOUT_THE_FACT:
            continue
        named = _refs(p.get("correction_refs"))
        for fid, vid in named + [r for r in _refs(emitted) if r[0] not in {n[0] for n in named}]:
            rec = facts.setdefault((fid, vid), {"fact_id": fid, "version_id": vid, "events": [], "named": False,
                                                "attempts": set(), "last_at": at, "correction": None})
            if event_id not in rec["events"]:
                rec["events"].append(event_id)
            rec["attempts"].add(attempt_id)
            rec["named"] = rec["named"] or (fid, vid) in named
            if at >= rec["last_at"]:
                rec["last_at"] = at
                if isinstance(p.get("correction"), str) and p["correction"].strip():
                    rec["correction"] = p["correction"].strip()
    out: dict[int, dict] = {}
    for (fid, _), rec in sorted(facts.items()):  # the newest version last: it is the one kept
        if rec["named"] or len(rec["attempts"]) >= OFFERED_TIMES:
            out[fid] = {**rec, "attempts": len(rec["attempts"])}
    return sorted(out.values(), key=lambda r: -r["last_at"])
