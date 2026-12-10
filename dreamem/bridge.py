"""The fact exchange with a Hermes agent: holographic-memory's fact bridge (``holomem bridge``), when a pair of it is set
up on this computer.

Two decisions only the person makes, in their session (the review skill): which facts of their memory may go to the
Hermes agent, and which facts the agent sent may move on from the bridge's inbox into their memory. The night only
counts them, through holographic-memory's own command (``holomem bridge candidates <pair> --json``, stdin closed): the
counts and the pair's name are all that is kept in ``~/.dreaming`` — never a fact's text, address or fingerprint. The
review shows the facts with ``holomem bridge show`` and records the answer with ``holomem bridge resolve``.

A pair is a folder ``<holomem home>/bridge/<pair>/`` holding its ``journal.db``. Without one, this says nothing and
runs nothing. The command is ``[bridge] holomem = [...]`` of our settings, else ``holomem`` on PATH; when it cannot be
run or fails, the night carries one alert with a code, never what the command printed.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess

from .paths import Homes

PAIR_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")  # holomem's own rule for a pair's name
_CODE = re.compile(r"pair [A-Za-z0-9._-]+: ([a-z_]+)\s*")  # how holomem refuses: one line, one code
TIMEOUT = 120  # seconds per pair: it reads the stores, no network


def pairs(homes: Homes) -> list[str]:
    """The pairs set up on this computer: folders of holomem's ``bridge/`` with a journal."""
    root = homes.holomem / "bridge"
    if not root.is_dir():
        return []
    return sorted(p.name for p in root.iterdir() if PAIR_NAME.fullmatch(p.name) and (p / "journal.db").is_file())


def command(settings: dict) -> list[str] | None:
    """How to run holomem: ``[bridge] holomem`` (a list of words), else ``holomem`` on PATH; None when neither."""
    chosen = (settings.get("bridge") or {}).get("holomem")
    if isinstance(chosen, list) and chosen and all(isinstance(w, str) and w for w in chosen):
        return list(chosen)
    found = shutil.which("holomem")
    return [found] if found else None


def _count(value) -> int | None:
    return value if type(value) is int and value >= 0 else None


def _ask(cmd: list[str], homes: Homes, pair: str) -> tuple[dict | None, str | None]:
    """({"send", "move"} counts of *pair*, None) or (None, the code of the failure)."""
    try:
        done = subprocess.run([*cmd, "bridge", "candidates", pair, "--json"], stdin=subprocess.DEVNULL,
                              capture_output=True, timeout=TIMEOUT,
                              env={**os.environ, "HOLOMEM_HOME": str(homes.holomem)})
    except subprocess.TimeoutExpired:
        return None, "timeout"
    except OSError:
        return None, "not_started"
    if done.returncode != 0:
        found = _CODE.fullmatch(done.stdout.decode("utf-8", "replace"))
        return None, found.group(1) if found else f"exit_{done.returncode}"
    try:
        doc = json.loads(done.stdout.decode("utf-8"))
        counts = {"send": _count(doc["send"]["pending"]), "move": _count(doc["move"]["pending"])}
    except (ValueError, KeyError, TypeError):
        return None, "bad_output"
    if None in counts.values():
        return None, "bad_output"
    return counts, None


def count(homes: Homes, settings: dict) -> tuple[list[dict], dict | None]:
    """([{"pair", "send", "move"}] of each pair with facts waiting, an alert or None). Nothing at all without a pair.
    Counts and names only: what the command printed besides is read here and dropped."""
    names = pairs(homes)
    if not names:
        return [], None
    cmd = command(settings)
    if cmd is None:
        return [], _alert({name: "holomem_not_found" for name in names})
    found, failed = [], {}
    for name in names:
        counts, code = _ask(cmd, homes, name)
        if code is not None:
            failed[name] = code
        elif counts["send"] or counts["move"]:
            found.append({"pair": name, **counts})
    return found, (_alert(failed) if failed else None)


def _alert(failed: dict[str, str]) -> dict:
    """One alert for the night, each failed pair with its own code."""
    listed = ", ".join(f"{name} ({code})" for name, code in failed.items())
    return {"kind": "exchange_unavailable", "code": next(iter(failed.values())), "pairs": dict(failed),
            "message": f"holomem bridge candidates failed for pair(s) {listed}: their facts waiting for a decision "
                       "were not counted tonight. `holomem bridge candidates <pair>` shows why."}
