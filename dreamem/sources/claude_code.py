"""Claude Code transcripts: ``<config dir>/projects/<slug>/<session-id>.jsonl``.

Who wrote a ``type: user`` line is told by a combination of fields, not by one (seen on Desktop 2.1.309 / CLI 2.1.314):

- ``turnOrigin: human`` — a person typed it. In the Desktop app such lines also carry ``promptSource: sdk``: that is the
  app's transport, not a machine.
- ``promptSource: system``, ``turnOrigin`` of ``sdk`` / ``task_notification`` / ``scheduled`` — the harness, a background
  task, a scheduled job, another session.
- ``isMeta``, ``isSidechain`` (a subagent), ``isCompactSummary``, ``tool_result`` blocks — never a person's words.
  One tool result is a person's act, though: their pick in a question the agent asked (AskUserQuestion — buttons in
  the app and over Remote Control), with the pick in ``toolUseResult`` (``questions`` and ``answers``), answering a
  ``tool_use`` of that name on an agent's line of the main session. Its time is kept as an act (``Coverage.acts``:
  the person was there), never its text: the options are the agent's words (0.9.4).
- No ``turnOrigin`` at all — slash commands, their output, "[Request interrupted…]". Versions older than the field
  sent a person's prompt as ``promptSource: sdk`` (Desktop) or with neither field: such a line counts as a person's only
  when its ``version`` is older than every version seen writing ``turnOrigin`` — never when no such version was seen. Any other plain text without it is a
  combination we do not know, and stays out (fail-closed), counted in the coverage.

A month of transcripts is gigabytes, nearly all of it tool output, and a transcript only grows. So a pass may keep a
cache of *positions* (``cache``: offset and length of each line that may be a person's, and how far the file was read)
— never a word of the lines. A file whose first and last read bytes are still the same is read only at those
positions and from where the last pass stopped; anything else (shorter, rewritten, a position that no longer holds
such a line) is read whole again.
"""
from __future__ import annotations

import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from ..fsutil import write_private
from . import HUMAN, MACHINE, UNKNOWN, Coverage, Message, clean_text
from .jsonl import records

CLIENT = "claude-code"
_MACHINE_ORIGINS = {"sdk", "task_notification", "scheduled"}
CACHE_VERSION = 2  # 2 (0.9.4): picks are kept too; a cache of 1 skipped their lines for good
ASK_TOOL = "AskUserQuestion"  # Claude Code's question tool: the buttons a person picks from
_SPAN = 4096  # bytes at the start and before the end of what was read that must not change


def _ts(value) -> float | None:
    """Unix time of a transcript timestamp. Claude Code writes UTC with a "Z"; one without a zone is UTC too, never the
    machine's local time (seven hours off in Bangkok, enough to miss every window)."""
    if not isinstance(value, str) or not value:
        return None
    try:
        at = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (at if at.tzinfo is not None else at.replace(tzinfo=timezone.utc)).timestamp()


def _text(message: dict) -> str | None:
    """The text blocks of a user message joined; None when it carries a tool result (the harness, not a person)."""
    content = message.get("content")
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    parts = []
    for block in content:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "tool_result":
            return None
        if block.get("type") == "text" and isinstance(block.get("text"), str):
            parts.append(block["text"])
    return "\n".join(parts)


def classify(obj: dict) -> str:
    if obj.get("isMeta") or obj.get("isSidechain") or obj.get("isCompactSummary"):
        return MACHINE
    origin, source = obj.get("turnOrigin"), obj.get("promptSource")
    if not isinstance(origin, (str, type(None))) or not isinstance(source, (str, type(None))):
        return UNKNOWN  # a shape we do not know (a list, a number): never a person's, and no reason to stop the pass
    if source == "system" or origin in _MACHINE_ORIGINS:
        return MACHINE
    if origin == "human":
        return HUMAN
    return UNKNOWN


def _version(value) -> tuple | None:
    try:
        return tuple(int(x) for x in str(value).split(".")[:3]) if value else None
    except ValueError:
        return None


def _maybe_user(raw: bytes) -> bool:
    # A tool result is the harness's line, and the bulk of a transcript: never parsed — but for what may be a pick.
    return b'"user"' in raw and (b'"tool_use_id"' not in raw or _maybe_pick(raw))


def _maybe_pick(raw: bytes) -> bool:
    return b'"toolUseResult"' in raw and b'"answers"' in raw and b'"questions"' in raw


def _maybe_ask(raw: bytes) -> bool:
    # The agent's line that asks the question a pick answers; the rest of the agent's lines are never parsed.
    return b'"assistant"' in raw and b'"' + ASK_TOOL.encode() + b'"' in raw and b'"tool_use"' in raw


def _kept(raw: bytes) -> bool:
    return _maybe_user(raw) or _maybe_ask(raw)


def _asks(obj: dict) -> list[str]:
    """The ids of the question tool's calls on an agent's line of the main session."""
    if obj.get("type") != "assistant" or obj.get("isSidechain") or obj.get("isMeta"):
        return []
    message = obj.get("message")
    content = message.get("content") if isinstance(message, dict) and message.get("role") == "assistant" else None
    if not isinstance(content, list):
        return []
    return [b["id"] for b in content if isinstance(b, dict) and b.get("type") == "tool_use"
            and b.get("name") == ASK_TOOL and isinstance(b.get("id"), str) and b["id"]]


def _picked(answer) -> bool:
    """One answer of the question tool: a label or the person's own text; several labels when the question took
    more than one."""
    if isinstance(answer, str):
        return bool(answer.strip())
    return isinstance(answer, list) and bool(answer) and all(isinstance(a, str) and a.strip() for a in answer)


def _pick(obj: dict) -> str | None:
    """The id of the question tool call the person answered by picking, or None: a tool result of the main session,
    not refused or interrupted, whose ``toolUseResult`` has the question tool's shape — the questions asked, and
    answers each to one of them. The caller still checks that the id is a call of the question tool. A declined
    question, a line of a subagent, a scheduled job, a background task or another program driving the session, and
    a command's or another tool's output that holds the same words are not."""
    if obj.get("type") != "user" or classify(obj) == MACHINE:
        return None
    message = obj.get("message")
    if not isinstance(message, dict) or message.get("role") != "user":
        return None
    content = message.get("content")
    results = [b for b in content if isinstance(b, dict) and b.get("type") == "tool_result"] \
        if isinstance(content, list) else []
    if len(results) != 1 or results[0].get("is_error"):
        return None
    call = results[0].get("tool_use_id")
    result = obj.get("toolUseResult")
    if not isinstance(call, str) or not call or not isinstance(result, dict) or result.get("interrupted"):
        return None
    asked = result.get("questions")
    if not isinstance(asked, list) or not asked or not all(
            isinstance(q, dict) and isinstance(q.get("question"), str) and q["question"].strip() for q in asked):
        return None
    answers = result.get("answers")
    texts = {q["question"] for q in asked}
    if isinstance(answers, dict) and answers and all(key in texts and _picked(v) for key, v in answers.items()):
        return call
    return None


def _digest(handle, start: int, end: int) -> str:
    handle.seek(start)
    return hashlib.sha1(handle.read(end - start)).hexdigest()


def _marks(handle, end: int) -> dict:
    return {"head": _digest(handle, 0, min(_SPAN, end)), "tail": _digest(handle, max(0, end - _SPAN), end)}


def _scan(handle, start: int, cov: Coverage, lines: list) -> tuple[list[bytes], int, bool]:
    """The lines from *start* that may be a person's, the end of the last whole line, and whether the read went to the
    end. Each whole line kept is added to *lines* as [offset, length]; a cut last line is returned, not remembered."""
    handle.seek(start)
    pos, kept, failed = start, [], False

    def read_all():
        nonlocal failed
        try:
            yield from handle
        except OSError:
            failed = True
            cov.partial("unreadable")

    for raw in read_all():
        if not raw.endswith(b"\n"):
            kept.append(raw)  # a line being written: read now, read again next time
            continue
        if _kept(raw):
            lines.append([pos, len(raw)])
            kept.append(raw)
        pos += len(raw)
    return kept, pos, not failed


def _at(handle, entry: dict) -> tuple[list[bytes], dict] | None:
    """The lines at the remembered positions and a copy of the entry, or None when the file is no longer what was
    read (or the entry is not one this version wrote)."""
    try:
        size = handle.seek(0, 2)
        scanned = int(entry["scanned"])
        if scanned < 0 or size < scanned or _marks(handle, scanned) != {"head": entry.get("head"), "tail": entry.get("tail")}:
            return None
        copy = {"lines": [[int(o), int(n)] for o, n in entry["lines"]], "machine": int(entry.get("machine", 0)),
                "unknown": int(entry.get("unknown", 0)), "tagged": [[int(x) for x in v] for v in entry.get("tagged", [])]}
        out = []
        for offset, length in copy["lines"]:
            handle.seek(offset)
            raw = handle.read(length)
            if len(raw) != length or not raw.endswith(b"\n") or not _kept(raw):
                return None
            out.append(raw)
        return out, copy
    except (KeyError, TypeError, ValueError, OverflowError, OSError):
        return None


def _lines_of(handle, entry: dict | None, cov: Coverage) -> tuple[list[bytes], dict, bool]:
    """The candidate lines of an open transcript, its cache entry (``lines``: the positions of the first of them;
    ``machine``, ``unknown``, ``tagged``: what earlier passes settled for good) and whether it may be remembered."""
    known = _at(handle, entry) if entry is not None else None
    if known is not None:
        kept, new = known
        more, end, whole = _scan(handle, int(entry["scanned"]), cov, new["lines"])
        kept = kept + more
    else:
        new = {"lines": [], "machine": 0, "unknown": 0, "tagged": []}
        kept, end, whole = _scan(handle, 0, cov, new["lines"])
    try:
        new.update(scanned=end, **_marks(handle, end))
    except OSError:
        whole = False
    return kept, new, whole


def _load_cache(cache: Path | None) -> dict:
    """The cache's entries, or none: a missing, unreadable or broken cache is read past and left where it is (a pass
    that keeps its work writes a new one over it; a dry run keeps nothing, so it changes nothing either)."""
    try:
        data = json.loads(cache.read_bytes().decode("utf-8")) if cache is not None else {}
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get("v") != CACHE_VERSION or not isinstance(data.get("files"), dict):
        return {}
    return data["files"]


def read(projects: Path, since: float, now: float | None = None,
         cache: Path | None = None, only: set[str] | None = None,
         boundary: tuple | None = None, keep: bool = True) -> tuple[list[Message], Coverage]:
    """*only*: the session files to read (``<project>/<session>.jsonl``), every one when None — read whatever their
    mtime. *boundary*: a version seen writing turnOrigin elsewhere (a message read again alone keeps the evidence
    that made its line count). *keep*: False reads the cache but leaves it as it was (a dry run keeps nothing)."""
    cov = Coverage(CLIENT)
    if not projects.is_dir():
        cov.note("not_used")  # nothing to read is not a gap
        return [], cov
    now = time.time() if now is None else now
    out: list[Message] = []
    seen: set[str] = set()
    tagged: set[tuple] = set()
    legacy: list[tuple] = []
    asks: set[str] = set()  # ids of the question tool's calls on the agents' lines
    picks: list[tuple[float, str]] = []  # (time, the call it answers)
    known = _load_cache(cache)
    remembered: dict = {}

    def take(obj, text, path, below=""):
        ts = _ts(obj.get("timestamp"))
        if ts is None or ts < since or ts > now + 86400:
            return
        # A resumed or forked session copies earlier lines into a new file under the same uuid.
        key = str(obj.get("uuid") or f"{obj.get('timestamp')}|{text[:200]}")
        if key in seen:
            cov.note("duplicate_line")
            return
        seen.add(key)
        out.append(Message(CLIENT, str(obj.get("sessionId") or path.stem), ts, text,
                           cwd=str(obj.get("cwd") or ""), key=f"{CLIENT}:{key}",
                           source=path.relative_to(projects).as_posix(), below=below))

    def judge(obj, path):
        """Count one line; returns how it is settled for good — MACHINE, UNKNOWN, "none" (counts nothing) — or None
        (a person's words, or a line decided once every file is read), with the version it shows writing turnOrigin."""
        if obj.get("type") == "assistant":
            calls = _asks(obj)
            if not calls:
                return "none", None
            asks.update(calls)
            return None, None  # read again every pass: the pick that answers it may come later
        if obj.get("type") != "user":
            return "none", None
        call = _pick(obj)
        if call is not None:
            ts = _ts(obj.get("timestamp"))
            key = f"pick:{obj.get('uuid') or obj.get('timestamp')}"
            if ts is not None and since <= ts <= now + 86400 and key not in seen:
                seen.add(key)
                picks.append((ts, call))
            return None, None  # read again every pass, as a person's line is
        message = obj.get("message")
        if not isinstance(message, dict) or message.get("role") != "user":
            return "none", None
        raw = _text(message)
        if raw is None or not raw.strip():
            return "none", None
        text = clean_text(raw)
        if not text:
            cov.count(MACHINE)  # a notice, a command, a reminder: nothing of a person left
            return MACHINE, None
        kind = classify(obj)
        version = _version(obj.get("version"))
        shown = version if "turnOrigin" in obj and version else None
        if shown:
            tagged.add(shown)
        if kind == UNKNOWN and "turnOrigin" not in obj and obj.get("promptSource") in (None, "sdk") and version:
            legacy.append((version, obj, text, path))  # decided once every file is read
            return None, None
        cov.count(kind)
        if kind == HUMAN:
            take(obj, text, path)
            return None, shown
        return kind, shown

    for path in sorted(projects.glob("*/*.jsonl")):
        if only is not None and path.relative_to(projects).as_posix() not in only:
            continue
        try:
            if only is None and path.stat().st_mtime < since:
                continue
        except OSError:
            cov.partial("vanished")
            continue
        cov.files += 1
        try:
            handle = path.open("rb")
        except FileNotFoundError:
            cov.partial("vanished")
            continue
        except OSError:
            cov.partial("unreadable")
            continue
        cov.read += 1
        bad = 0
        name = path.relative_to(projects).as_posix()
        with handle:
            lines, entry, whole = _lines_of(handle, known.get(name), cov)
        for kind in (MACHINE, UNKNOWN):  # lines earlier passes settled: counted, not read
            if entry[kind]:
                cov.kinds[kind] = cov.kinds.get(kind, 0) + entry[kind]
        tagged.update(tuple(v) for v in entry["tagged"])
        positions, entry["lines"] = entry["lines"], []
        for i, line in enumerate(lines):
            settled = None
            for obj, is_last in records([line], _kept):
                if obj is None:
                    if is_last:
                        cov.note("cut_last_line")
                    else:
                        bad += 1
                    continue
                settled, version = judge(obj, path)
                if settled and version and list(version) not in entry["tagged"]:
                    entry["tagged"].append(list(version))
            if i >= len(positions):
                continue  # the line being written has no position yet
            if settled in (MACHINE, UNKNOWN):
                entry[settled] += 1
            elif settled is None:
                entry["lines"].append(positions[i])  # a person's line or one decided later: read every pass
        if whole:
            remembered[name] = entry
        if bad:
            cov.partial("bad_lines")
            cov.note("bad_line", bad - 1)
    # Versions before `turnOrigin` existed sent a person's prompt as promptSource sdk (or none) and nothing more:
    # such a line is a person's when its version is older than every version seen writing turnOrigin.
    if boundary:
        tagged.add(tuple(boundary))
    first_tagged = min(tagged) if tagged else None
    for version, obj, text, path in legacy:
        if first_tagged is not None and version < first_tagged:
            cov.count(HUMAN)
            take(obj, text, path, below=".".join(map(str, first_tagged)))
        else:
            cov.count(UNKNOWN)
    cov.messages = len(out)
    cov.acts = sorted(ts for ts, call in picks if call in asks)  # a pick counts only as the answer to that tool's call
    if cache is not None and keep:
        try:
            write_private(cache, json.dumps({"v": CACHE_VERSION, "files": remembered}, separators=(",", ":")))
        except OSError:
            pass  # a cache not written costs the next pass time, nothing else
    return out, cov.finish()
