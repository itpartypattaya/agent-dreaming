"""Pitfalls the person marked in their logs that wait to become field notes (the ``field-notes`` skill).

The notes are not the dream's work: field-notes finds the marked paragraphs, shows them and keeps the answers. The night
only asks its script how many wait (``fieldnotes.py candidates --count``, stdin closed) and passes the number on. Off
until ``[note_candidates] enabled = true``. No script, a failure, no answer in time or one this version does not know:
the report is what it was, and ``dreamem status`` says so.

Kept in ``summary.json`` as ``pitfalls``: ``waiting`` (None: no answer last night), ``tell`` (this night has news),
``told`` (a session was told since that night) and ``said`` — the number last shown to the person, and when. A night
decides whether there is news; only showing the number counts as having said it, so one that nobody saw is news again.
"""
from __future__ import annotations

import contextlib
import json
import os
import signal
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from .paths import Homes

TIMEOUT = 60  # seconds: it reads a few dozen text files
REMIND_DAYS = 7


def _now() -> datetime:
    return datetime.now().astimezone()


def enabled(settings: dict) -> bool:
    return settings["note_candidates"]["enabled"]


def script(homes: Homes, settings: dict) -> Path | None:
    """``[note_candidates] script``, else where the installer of field-notes links its clone: the skills of Claude Code
    and of Codex (one clone, one store of notes, so the first found will do)."""
    named = settings["note_candidates"]["script"]
    if named:
        places = [Path(os.path.expanduser(os.path.expandvars(named)))]  # a ~user that does not exist stays as it is
    else:
        places = [base / "skills" / "field-notes" / "scripts" / "fieldnotes.py"
                  for base in (homes.claude, homes.codex, Path.home() / ".agents")]
    return next((p for p in places if p.is_file()), None)


def _stop(proc: subprocess.Popen) -> None:
    """With its children: the python of a venv on Windows is a launcher, and killed alone it leaves the real one."""
    with contextlib.suppress(OSError, subprocess.TimeoutExpired):
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10,
                           creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    with contextlib.suppress(subprocess.TimeoutExpired):
        proc.wait(timeout=5)


def count(homes: Homes, settings: dict, *, read_only: bool = False) -> int | None:
    """How many wait, or None when there is no answer. *read_only* (a dry run): field-notes does not even note down
    which logs it has read."""
    path = script(homes, settings)
    if path is None:
        return None
    command = [sys.executable, "-I", str(path), "candidates", "--count", *(["--read-only"] if read_only else [])]
    try:
        with tempfile.TemporaryFile() as out:  # not a pipe: a child of a stopped launcher would keep it open
            proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.DEVNULL,
                                    # the nightly task has no console: without this, one would flash up
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                                    start_new_session=sys.platform != "win32")
            try:
                if proc.wait(timeout=TIMEOUT):
                    return None
            except subprocess.TimeoutExpired:
                _stop(proc)
                return None
            out.seek(0)
            answer = json.loads(out.read().decode("utf-8", "replace"))
    except (OSError, ValueError, RecursionError):
        return None
    number = answer.get("candidates") if isinstance(answer, dict) and answer.get("schema_version") == 1 else None
    return number if type(number) is int and number >= 0 else None


def night(number: int | None, before: dict | None) -> dict:
    """The state after a night that counted *number*; *before*: the state until then. News: more wait than were said
    the last time, or a week has passed since."""
    said = (before or {}).get("said")
    if number is None:
        return {"waiting": None, "tell": False, "told": False, "said": said}
    if said and number < said["count"]:  # some were answered: the next one is news again
        said = {**said, "count": number}
    quiet = said and number <= said["count"] and _now() - datetime.fromisoformat(said["at"]) < timedelta(days=REMIND_DAYS)
    return {"waiting": number, "tell": bool(number and not quiet), "told": False, "said": said if number else None}


def news(summary: dict, settings: dict, *, again: bool = False) -> int | None:
    """The number to say now, or None: nothing new, or switched off since. *again*: also when a session was told since that night (the review)."""
    state = (summary.get("pitfalls") or {}) if enabled(settings) else {}
    return state["waiting"] if state.get("tell") and (again or not state["told"]) else None


def told(summary: dict, number: int) -> None:
    """*number* was shown to the person: kept in *summary*, which the caller writes under the lock."""
    state = summary.get("pitfalls")
    if state and state["waiting"] == number:  # not when a newer night came in between: its number is still to be said
        state.update(told=True, said={"count": number, "at": _now().isoformat(timespec="seconds")})
