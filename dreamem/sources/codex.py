"""Codex CLI rollouts: ``$CODEX_HOME/sessions/YYYY/MM/DD/rollout-<ts>-<uuid>.jsonl`` (and ``archived_sessions``).

A background worker compresses a rollout untouched for 7 days into ``.jsonl.zst`` and deletes the plain file; while
both exist the plain one is current. So a session is read once, plain first; a plain file that vanished between the
listing and the read is looked for again as ``.zst``; without the ``zstandard`` package a compressed session is not
read and the coverage says so.

Who speaks is told per session, by ``session_meta.source`` (the first line; the coverage counts sessions): ``cli`` and ``vscode`` are interactive (a person types);
``exec`` is a script, an object (``{"subagent": …}``) is another agent; anything else is unknown and stays out.
Inside a person's session only ``response_item`` messages of role ``user`` count — ``developer`` is the harness, and
inserted blocks (``<environment_context>``, AGENTS.md instructions) are no speech.
"""
from __future__ import annotations

import io
import json
import time
from datetime import datetime
from pathlib import Path

from . import HUMAN, MACHINE, UNKNOWN, Coverage, Message, clean_text
from .jsonl import records

CLIENT = "codex"
HUMAN_SOURCES = {"cli", "vscode"}
MACHINE_SOURCES = {"exec", "mcp"}

try:  # a declared dependency; its absence is reported, not fatal
    import zstandard as _zstd
except ImportError:  # pragma: no cover - exercised by a test that hides the module
    _zstd = None


def _ts(value) -> float | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def session_kind(meta: dict | None) -> str:
    if not isinstance(meta, dict):
        return UNKNOWN
    source = meta.get("source")
    if isinstance(source, dict):
        return MACHINE  # a subagent or another structured, non-interactive origin
    if isinstance(source, str):
        if source in HUMAN_SOURCES:
            return HUMAN
        if source in MACHINE_SOURCES:
            return MACHINE
    return UNKNOWN


def _stem(path: Path) -> str:
    name = path.name
    return name[: -len(".jsonl.zst")] if name.endswith(".jsonl.zst") else name[: -len(".jsonl")]


def _whole(handle) -> bool:
    """Whether the zstd file ends where its last frame does. The reader ends one cut between two blocks as if it were
    whole, so the frame's own marks are walked: headers only, nothing is unpacked. Leaves *handle* at the start."""
    try:
        size, at = handle.seek(0, io.SEEK_END), 0
        while at < size:
            handle.seek(at)
            head = handle.read(18)  # the longest frame header
            if head[1:4] == b"\x2a\x4d\x18" and 0x50 <= head[0] <= 0x5F:  # a skippable frame: its size, then that much
                at += 8 + int.from_bytes(head[4:8], "little")
                continue
            checksum = _zstd.get_frame_parameters(head).has_checksum
            at += _zstd.frame_header_size(head)
            last = False
            while not last:
                handle.seek(at)
                block = handle.read(3)
                if len(block) < 3:
                    return False
                bits = int.from_bytes(block, "little")
                last = bool(bits & 1)
                at += 3 + (1 if bits >> 1 & 3 == 1 else bits >> 3)  # a run of one byte holds just it
            at += 4 if checksum else 0
        return at == size and size > 0
    except _zstd.ZstdError:
        return False
    finally:
        handle.seek(0)


def _open(plain: Path | None, packed: Path | None, cov: Coverage):
    """A binary stream of the session's lines — the plain file, or the compressed one decompressed as it is read —
    or None when it cannot be read (the coverage says why). Never read whole: a rollout may be hundreds of megabytes."""
    if plain is not None:
        try:
            return plain.open("rb")
        except FileNotFoundError:
            packed = packed or plain.with_name(plain.name + ".zst")  # compressed between the listing and now
        except OSError:
            cov.partial("unreadable")
            return None
    if packed is None:
        return None
    if _zstd is None:
        cov.partial("zstd_missing")
        return None
    try:
        handle = packed.open("rb")
    except FileNotFoundError:
        cov.partial("vanished")
        return None
    except OSError:
        cov.partial("unreadable")
        return None
    try:
        if not _whole(handle):
            cov.partial("bad_zstd")  # what it still holds is read all the same
    except OSError:
        handle.close()
        cov.partial("unreadable")
        return None
    return io.BufferedReader(_zstd.ZstdDecompressor().stream_reader(handle, read_across_frames=True, closefd=True))


def _lines(stream, cov: Coverage):
    """The lines of *stream*; a read or a decompression that fails half way makes the coverage partial."""
    try:
        yield from stream
    except (OSError, ValueError) as exc:
        cov.partial("bad_zstd" if _zstd is not None and isinstance(exc, _zstd.ZstdError) else "unreadable")
    except Exception as exc:
        if _zstd is not None and isinstance(exc, _zstd.ZstdError):
            cov.partial("bad_zstd")
        else:
            raise


def _first_meta(plain: Path | None, packed: Path | None) -> dict | None:
    """``session_meta`` of the first line, or None (unreadable, compressed without zstandard, not a meta line)."""
    try:
        if plain is not None and plain.exists():
            with plain.open("rb") as f:
                raw = f.readline()
        elif packed is not None and _zstd is not None:
            with packed.open("rb") as f, io.BufferedReader(_zstd.ZstdDecompressor().stream_reader(f)) as r:
                raw = r.readline()
        else:
            return None
        obj = json.loads(raw.decode("utf-8-sig"))
    except (OSError, ValueError, UnicodeDecodeError, Exception):  # noqa: BLE001 - zstd errors and the like: read whole
        return None
    if isinstance(obj, dict) and obj.get("type") == "session_meta" and isinstance(obj.get("payload"), dict):
        return obj["payload"]
    return None


def _wanted(raw: bytes) -> bool:
    return b"session_meta" in raw or b'"user"' in raw


def read(dirs: list[Path], since: float, now: float | None = None,
         stems: set[str] | None = None) -> tuple[list[Message], Coverage]:
    """*stems*: the sessions to read (``rollout-<ts>-<uuid>``, plain or compressed, live or archived), all when None —
    read whatever their mtime."""
    cov = Coverage(CLIENT)
    if not dirs:
        cov.note("not_used")  # Codex not installed or never run: nothing to read is not a gap
        return [], cov
    now = time.time() if now is None else now
    sessions: dict[str, dict[str, Path]] = {}
    for base in dirs:
        for path in base.rglob("rollout-*.jsonl*"):
            if not path.name.endswith((".jsonl", ".jsonl.zst")) or (stems is not None and _stem(path) not in stems):
                continue
            try:
                if stems is None and path.stat().st_mtime < since:
                    continue
            except OSError:
                cov.partial("vanished")
                continue
            sessions.setdefault(_stem(path), {})["zst" if path.name.endswith(".zst") else "plain"] = path
    out: list[Message] = []
    seen: set[str] = set()
    for stem in sorted(sessions):
        pair = sessions[stem]
        cov.files += 1
        # The kind of a session is on its first line: a script's session (most of them) is never read whole.
        meta = _first_meta(pair.get("plain"), pair.get("zst"))
        if meta is not None:
            kind = session_kind(meta)
            if kind != HUMAN:
                cov.count(kind)
                cov.read += 1
                continue
        stream = _open(pair.get("plain"), pair.get("zst"), cov)
        if stream is None:
            continue
        cov.read += 1
        meta, kind, cwd, bad = None, UNKNOWN, "", 0
        with stream:
            for obj, is_last in records(_lines(stream, cov), _wanted):
                if obj is None:
                    if is_last:
                        cov.note("cut_last_line")
                    else:
                        bad += 1
                    continue
                payload = obj.get("payload") if isinstance(obj.get("payload"), dict) else {}
                if obj.get("type") == "session_meta" and meta is None:
                    meta = payload
                    kind = session_kind(meta)
                    cwd = str(meta.get("cwd") or "")
                    continue
                if obj.get("type") != "response_item" or payload.get("type") != "message" or payload.get("role") != "user":
                    continue
                blocks = payload.get("content") if isinstance(payload.get("content"), list) else []
                texts = [b.get("text") for b in blocks if isinstance(b, dict) and b.get("type") == "input_text"
                         and isinstance(b.get("text"), str)]
                text = clean_text("\n".join(t for t in (clean_text(t) for t in texts) if t))
                if not text or kind != HUMAN:
                    continue
                ts = _ts(obj.get("timestamp"))
                if ts is None or ts < since or ts > now + 86400:
                    continue
                key = f"{stem}|{obj.get('timestamp')}|{text[:200]}"
                if key in seen:
                    continue
                seen.add(key)
                sid = str((meta or {}).get("id") or (meta or {}).get("session_id") or stem)
                out.append(Message(CLIENT, sid, ts, text, cwd=cwd, key=f"{CLIENT}:{key}", source=stem))
        cov.count(kind)
        if bad:
            cov.partial("bad_lines")
            cov.note("bad_line", bad - 1)
    cov.messages = len(out)
    return out, cov.finish()
