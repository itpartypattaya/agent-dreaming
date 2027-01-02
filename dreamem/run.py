"""``dreamem run``: one pass over every profile, under the lock.

Order, each step only after the one before it succeeded: lock → remove what a killed pass left (``*.partial``) →
due check (``--if-due``: already done today → exit at once) → read the sessions and notes → screen them → per
profile: reopen the questions nobody answered, run the engine in this process on the screened messages and notes
(nothing of them is written anywhere), publish (``dream.json``, ``questions.json``, ``report.md`` — each replaced in
one step) → ``summary.json`` with ``last_success`` last. A pass killed anywhere leaves the previous night's files whole
and ``last_success`` unmoved; the engine's state then still names the unpublished night, which no answer
acknowledges, so its cooldowns are dropped the next night.
"""
from __future__ import annotations

import json
import secrets
import shutil
import sys
import time
import uuid
from datetime import datetime, timedelta
from datetime import time as dtime
from pathlib import Path

from . import bridge, candidates, config, engineapi, notes, pitfalls, providers, questions, report, said, screen
from .engineapi import engine_config, run_night
from .engineapi import forget_sweep as engine_forget_sweep
from .fsutil import read_json, remove_partials, write_json, write_private
from .lock import BUSY, BUSY_CODE, Lock
from .paths import Homes
from .sources import COMPLETE
from .sources import claude_code as src_claude
from .sources import codex as src_codex
from .sources import gemini as src_gemini


CLAUDE_CACHE = "claude-lines.json"  # positions of the lines a pass reads, never their words


def today() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d")


def due(homes: Homes, now: datetime | None = None) -> bool:
    """No pass has succeeded since the person's ``dream_time`` last came round (23:00: a session at 22:00 waits, one at
    23:10 runs, one at 00:30 after it does not); without a chosen time, none has succeeded on this calendar day."""
    now = now or datetime.now().astimezone()
    last = (read_json(homes.summary, {}) or {}).get("last_success") or ""
    at = config.dream_time(config.load(homes)[0].get("dream_time"))
    if at is None:
        return last[:10] < now.strftime("%Y-%m-%d")
    boundary = datetime.combine(now.date(), dtime(*at)).astimezone()
    if now < boundary:
        boundary = datetime.combine(now.date() - timedelta(days=1), dtime(*at)).astimezone()
    try:
        return datetime.fromisoformat(last) < boundary
    except (TypeError, ValueError):
        return True


class _Projects:
    """cwd → holographic-memory's project key, cached: a night reads thousands of lines from a few dozen folders."""

    def __init__(self):
        self.cache: dict[str, str | None] = {}

    def __call__(self, m) -> str | None:
        if not m.cwd:
            return None
        if m.cwd not in self.cache:
            try:
                self.cache[m.cwd] = config.project_key(config.project_root(Path(m.cwd)))
            except (OSError, ValueError):
                self.cache[m.cwd] = None
        return self.cache[m.cwd]

    def roots(self) -> list[Path]:
        out = []
        for cwd in self.cache:
            try:
                root = config.project_root(Path(cwd))
            except (OSError, ValueError):
                continue
            if (root / ".git").exists() and root not in out:
                out.append(root)
        return out


def gather(homes: Homes, settings: dict, now: float, *, keep: bool = True) -> dict:
    """Everything a night reads, screened, with the coverage of each source. *keep*: False (a dry run) reads the
    position cache but leaves it as it was."""
    days = int((settings.get("windows") or {}).get("corroboration_days", 30))
    since = now - days * 86400
    msgs, coverage, acts = [], {}, []
    clients = settings.get("clients") or []
    if "claude-code" in clients:
        got, cov = src_claude.read(homes.claude_projects, since, now, cache=homes.dreaming / CLAUDE_CACHE,
                                   keep=keep)
        msgs += got
        acts += cov.acts
        coverage["claude-code"] = cov.as_dict()
    if "codex" in clients:
        got, cov = src_codex.read(homes.codex_session_dirs(), since, now)
        msgs += got
        coverage["codex"] = cov.as_dict()
    if "antigravity" in clients:
        got, cov = src_gemini.read_antigravity(homes.gemini, since, now)
        msgs += got
        coverage["antigravity"] = cov.as_dict()
    if "gemini-cli" in clients:
        got, cov = src_gemini.read_gemini(homes.gemini, since, now)
        msgs += got
        coverage["gemini-cli"] = cov.as_dict()
    # When the person was there: every message read, a screened one too (0.9.1), and every answer they picked in a
    # question the agent asked (0.9.4) — the review asks so in Claude Code, and a pick is no message.
    times = [m.ts for m in msgs] + acts
    kept, screened = screen.messages(msgs, int(settings.get("max_message_chars", 2000)))
    projects = _Projects()
    for m in kept:
        projects(m)
    auto_dirs = homes.claude_auto_memory_dirs() + homes.claude_agent_memory_dirs(projects.roots())
    auto, pressure, problems = notes.auto_memory(auto_dirs) if "claude-code" in clients else ([], [], [])
    codex_notes, codex_problems = notes.codex_memory(homes.codex_memory_dirs()) if "codex" in clients else ([], [])
    basic = (settings.get("providers") or {}).get("basic-memory") or {}
    basic = basic if isinstance(basic, dict) else {}
    basic_path = basic.get("path")
    if basic.get("enabled") is True:
        if isinstance(basic_path, str) and basic_path.strip():
            import os
            basic_notes, basic_problems = notes.basic_memory(Path(os.path.expandvars(basic_path)).expanduser())
        else:
            basic_notes, basic_problems = [], ["basic-memory: enabled without a path"]
    else:
        basic_notes, basic_problems = [], []
    auto, auto_screened = screen.notes(auto)
    codex_notes, codex_secret = screen.dedupe_targets(codex_notes)
    basic_notes, basic_secret = screen.dedupe_targets(basic_notes)
    instr, instr_secret = screen.dedupe_targets(
        notes.instructions(notes.instruction_files(homes.claude, homes.codex, projects.roots(), homes.gemini)))
    return {"messages": kept, "times": times, "since": since, "coverage": coverage, "screened": screened, "projects": projects,
            "auto": auto, "pressure": pressure, "codex_notes": codex_notes, "basic_notes": basic_notes,
            "instructions": instr,
            "notes_ok": not problems and not codex_problems and not basic_problems,
            "notes_problems": problems + codex_problems + basic_problems,
            "notes_elsewhere": [str(p) for p in homes.claude_moved_notes(projects.roots())]
            if "claude-code" in clients else [],
            "notes_screened": {**auto_screened, "dedupe_secret_paragraphs": codex_secret + basic_secret + instr_secret}}


def _prepare_dry(pdir: Path, real: Path) -> None:
    """A dry run works on a copy of the profile's state, in a folder deleted afterwards."""
    if (real / "questions.json").exists():
        shutil.copy2(real / "questions.json", pdir / "questions.json")
    if (real / "state").is_dir():
        shutil.copytree(real / "state", pdir / "state", dirs_exist_ok=True)


def _message(m) -> dict:
    return {"content": m.text, "ts": m.ts, "session_id": f"{m.client}:{m.session_id}", "source": m.client,
            "key": m.key}


def _without_words(result: dict) -> dict:
    """The night's output as it is kept: the person's words (evidence snippets, themes and their samples) and the
    previews of quarantined facts left out — read for the night, not stored."""
    def strip(node):
        if isinstance(node, dict):
            return {k: strip(v) for k, v in node.items() if k not in ("evidence", "sample", "preview",
                                                                      "emerging_themes")}
        if isinstance(node, list):
            return [strip(v) for v in node]
        return node
    return strip(result)


def pass_profile(pdir: Path, profile: config.Profile, settings: dict, tz: str, data: dict) -> dict:
    """One profile's night; returns its summary entry (``error`` set when the engine failed)."""
    # What 0.1.0 kept: the shadow home (copies of notes), its index and log — gone.
    shutil.rmtree(pdir / "home", ignore_errors=True)
    for legacy in ("notes.json", "engine.log"):
        (pdir / legacy).unlink(missing_ok=True)
    state_dir = pdir / "state"
    previous = read_json(pdir / "questions.json")
    reopened = questions.reopen_undecided(state_dir, previous)
    acks = questions.acks_for(state_dir, previous)
    project_of = data["projects"]
    msgs = data["messages"]
    if profile.project_key:
        msgs = [m for m in msgs if project_of(m) == profile.project_key]
    auto = data["auto"] if profile.notes else []
    prov = providers.get(profile.provider, profile.store, state_dir)
    try:
        external = prov.facts()  # None: holographic-memory, which the engine reads itself
        cfg = engine_config(store=profile.store, settings=settings, tz=tz, min_trust=profile.min_trust,
                            external=external is not None)
        result, entries = run_night(state_dir=state_dir, config=cfg, notes=[n.text for n in auto],
                                    dedupe=[n.text for n in data["codex_notes"] + data["basic_notes"] + data["instructions"]],
                                    messages=[_message(m) for m in msgs], acks=acks,
                                    windows=settings.get("windows") or {}, facts=external,
                                    gone=prov.gone() if external is not None else None)
    except Exception as exc:  # noqa: BLE001 - one profile's failure is reported; the others still run
        return {"error": f"engine failed: {type(exc).__name__}: {str(exc)[:300]}"}
    by_text = {}
    for n in auto:
        by_text.setdefault(n.text.strip(), n)
    index = {}
    for i, entry in enumerate(entries):
        note = by_text.get(entry.strip())
        if note is not None:
            index[i] = {"id": note.id, "project": note.project, "path": note.path, "name": note.name,
                        "sha256": note.sha256, "entry_key": questions.entry_key(entry), "text": note.text}
    coverage = data["coverage"]
    store_cov = prov.coverage()  # the store itself read only in part (a line cut off): no "still true?" tonight
    coverage_ok = all(c["status"] == COMPLETE for c in coverage.values()) and data["notes_ok"] and not store_cov
    ids = {i.get("fact_id") for k in ("promotions", "new_facts", "confirm", "trust_feedback", "fact_decays", "conflicts")
           for i in result.get(k) or []}
    wrong = prov.went_wrong()
    rejected = read_json(state_dir / "rejected.json", {}) or {}
    otherwise = []
    since = prov.standing() if profile.store is not None and data.get("salt") else {}
    excluded = candidates.exclusions(settings)
    # Only sessions the review can read again (it shows the clause from the session file, never from here).
    readable = [m for m in msgs if m.client in candidates.READABLE and not any(p.search(m.text) for p in excluded)]
    if since:
        otherwise = said.find(readable, [{"fact_id": i, "content": t, "since": since.get(i)}
                                         for i, t in prov.current_facts() if not engineapi.classify(t)
                                         and engineapi.fingerprint(t) not in rejected],
                              data["salt"], said.answered(state_dir))
    facts = prov.heads(ids | {w["fact_id"] for w in wrong} | {o["fact_id"] for o in otherwise})
    offered = []
    limit = int(settings.get("max_candidates", 10))
    if profile.store is not None and limit > 0 and data.get("salt") and "save" in prov.answers("new_candidate"):
        found = candidates.find(readable, prov.current_texts() + [n.text for n in data["basic_notes"]], data["salt"],
                                engineapi.zone(tz))
        asked = {o["ref"]["id"] for o in otherwise}  # a message that speaks against a fact is one question, not two
        offered = [c for c in found if c["ref"]["id"] not in asked
                   and not questions.candidate_rests(state_dir, c["clause"])][:limit]
    pairs = []
    external_pairs = []
    external_budget = False
    if prov.name == "mcp-memory" and not store_cov:
        import re
        from .engine import dream
        safe = [f for f in external if not engineapi.classify(f["content"])
                and engineapi.fingerprint(f["content"]) not in rejected] \
            if dream.SETTINGS.DUP_ENABLED and dream.SETTINGS.DUP_PER_NIGHT > 0 else []
        # Articles can vary in a paraphrase; keep the original words for the question and the exact-text check.
        comparable = [{**f, "content": re.sub(r"\b(?:a|an|the)\b\s*", "", f["content"], flags=re.IGNORECASE)}
                      for f in safe]
        heads = prov.heads({f["fact_id"] for f in safe})
        groups = {}
        for fact in comparable:
            head = heads.get(fact["fact_id"])
            if head:
                groups.setdefault(head["locator"]["entity"], []).append(fact)
        found, checks = [], 0
        try:
            for group in groups.values():
                if len(group) < 2:
                    continue
                matches, used = dream.find_duplicate_pairs(group, dream.SETTINGS.DUP_MAX_PAIR_CHECKS - checks)
                found.extend(matches)
                checks += used
        except dream.DupBudget:
            external_budget = True
            found = []
        for hit in found:
            a, b = heads.get(hit["a"]), heads.get(hit["b"])
            if not a or not b or a["locator"]["entity"] != b["locator"]["entity"]:
                continue
            entity = a["locator"]["entity"]
            key = questions.pair_key(entity + "\0" + a["content"], entity + "\0" + b["content"])
            if not questions.pair_rests(state_dir, key):
                external_pairs.append({"key": key, "keep": {"fact_id": hit["a"], **a},
                                       "copy": {"fact_id": hit["b"], **b}})
                break
    if profile.notes:
        # A fact holding a secret or an instruction to an agent is never paired: its text would be kept and shown.
        facts_now = [(i, t) for i, t in (prov.current_facts() if profile.store is not None else [])
                     if not engineapi.classify(t)]
        for pair in notes.note_pairs(auto, facts_now):
            other = pair.get("other_note")
            pair["key"] = questions.pair_key(pair["note"].text, other.text if other else pair["fact"]["content"])
            if not questions.pair_rests(state_dir, pair["key"]):
                pairs.append(pair)
    audit, unaudited = questions.unbacked_answers(
        previous, data["times"], all(c["status"] == COMPLETE for c in data["coverage"].values()), data["since"],
        prov.gone())
    qs, skipped = questions.build(result, store=str(profile.store) if profile.store else None, facts=facts,
                                  notes_index=index, coverage_ok=coverage_ok,
                                  max_questions=int(settings.get("max_questions", 7)), profile=profile.name,
                                  night_tag=uuid.uuid4().hex[:4], went_wrong=wrong,
                                  answered=questions.outcomes_answered(state_dir),
                                  rejected=set(rejected) if isinstance(rejected, dict) else set(), candidates=offered,
                                  provider=prov, note_pairs=pairs, notes=auto, external_pairs=external_pairs,
                                  checked=questions.agent_checked(state_dir), unbacked=audit,
                                  said=otherwise,
                                  exchange=data.get("exchange") if profile.name == data.get("exchange_profile") else None)
    if unaudited:
        skipped["unbacked:coverage"] = len(unaudited)
    alerts = [a for a in result.get("alerts") or []
              if coverage_ok or a.get("kind") not in ("memory_loss", "entry_truncated", "probe_missing")]
    if profile.name == data.get("exchange_profile") and data.get("exchange_alert"):
        alerts.append(data["exchange_alert"])
    if external_budget:
        alerts.append({"kind": "duplicates_budget", "message": "MCP memory duplicate search exceeded its pair budget; "
                       "no duplicates were proposed this night."})
    doc = {"generated_at": result["generated_at"], "profile": profile.name, "provider": prov.name,
           "store": str(profile.store) if profile.store else None, "coverage": coverage,
           "store_coverage": store_cov, "stats": result.get("stats") or {}, "questions": qs, "unaudited": unaudited,
           "skipped": skipped, "alerts": alerts,
           "index_pressure": data["pressure"] if profile.notes else [],
           "screened": {**data["screened"], **{f"note_{k}": v for k, v in data["notes_screened"].items()}},
           "reopened": reopened, "acknowledged": bool(acks)}
    if profile.name == data["exchange_profile"] and data["pitfalls"]:
        doc["pitfalls"] = data["pitfalls"]  # a number, never a text; no question, so nothing waits for it
    write_json(pdir / "dream.json", _without_words(result))
    write_json(pdir / "questions.json", doc)
    write_private(pdir / "report.md", report.render(doc))
    sections = questions.open_sections(qs)
    return {"generated_at": doc["generated_at"], "published": time.time(), "open": sum(sections.values()),
            "sections": sections,
            "coverage": {k: v["status"] for k, v in coverage.items()}
            | ({prov.name: store_cov["status"]} if store_cov else {})}


def run(homes: Homes, *, if_due: bool = False, dry_run: bool = False, only: list[str] | None = None,
        out=sys.stdout) -> int:
    settings, warnings = config.load(homes)
    for w in warnings + config.holomem_store(homes).problems:
        print(f"warning: {w}", file=out)
    lock = Lock(homes.lock, wait=0 if if_due else 5)
    if not lock.acquire():
        if not if_due:
            print(BUSY, file=out)
        return 0 if if_due else BUSY_CODE
    try:
        if if_due and not due(homes):
            return 0
        remove_partials(homes.dreaming)
        shutil.rmtree(homes.dreaming / "lock.d", ignore_errors=True)  # 0.1.0's lock directory
        now = time.time()
        tz = config.timezone_name(settings.get("timezone", "auto"))
        data = gather(homes, settings, now, keep=not dry_run)
        # The key of the candidates' digests: this install's own; a dry run keeps nothing, not even a key.
        data["salt"] = secrets.token_bytes(32) if dry_run else candidates.salt(homes)
        summary = read_json(homes.summary, {}) or {}
        entries = dict(summary.get("profiles") or {})
        failed = 0
        profiles = config.profiles(homes, settings)
        # The fact exchange belongs to holographic-memory's home, not to a store: its question goes to the first
        # profile of holographic-memory (global, notes or default). Without a pair: nothing is run, nothing said.
        data["exchange"], data["exchange_alert"] = bridge.count(homes, settings)
        data["exchange_profile"] = next((p.name for p in profiles if p.provider == providers.DEFAULT), None)
        if pitfalls.enabled(settings):
            summary["pitfalls"] = pitfalls.night(pitfalls.count(homes, settings, read_only=dry_run),
                                                 summary.get("pitfalls"))
        else:
            summary.pop("pitfalls", None)
        data["pitfalls"] = pitfalls.news(summary, settings)
        unknown = sorted(set(only or ()) - {p.name for p in profiles})
        if unknown:
            print(f"no profile {', '.join(unknown)}; there is: {', '.join(p.name for p in profiles) or 'none'}", file=out)
            return 2
        for profile in profiles:
            if only and profile.name not in only:
                continue
            real = homes.profile(profile.name)
            if dry_run:
                pdir = homes.dreaming / f"dry-run-{uuid.uuid4().hex[:8]}" / profile.name
                pdir.mkdir(parents=True)
                _prepare_dry(pdir, real)
            else:
                pdir = real
                pdir.mkdir(parents=True, exist_ok=True)
            try:
                entry = pass_profile(pdir, profile, settings, tz, data)
                if dry_run and "error" not in entry:
                    print((pdir / "report.md").read_text(encoding="utf-8"), file=out)
            finally:
                if dry_run:
                    shutil.rmtree(pdir.parent, ignore_errors=True)
            if "error" in entry:
                failed += 1
                print(f"{profile.name}: {entry['error']}", file=out)
                entries.setdefault(profile.name, {})["error"] = entry["error"]
                continue
            entries[profile.name] = entry
            if not dry_run:
                print(f"{profile.name}: {entry['open']} question(s); report {pdir / 'report.md'}", file=out)
        if dry_run:
            return 1 if failed else 0
        summary["profiles"] = entries
        summary["notes"] = {"problems": data["notes_problems"], "elsewhere": data["notes_elsewhere"]}
        if not failed and all(p.name in only for p in profiles if only):  # some profiles only: the night is still due
            summary["last_success"] = datetime.now().astimezone().isoformat(timespec="seconds")
        write_json(homes.summary, summary)
        return 1 if failed else 0
    finally:
        lock.release()


def _fact_ids(node) -> set[int]:
    if isinstance(node, dict):
        own = {node["fact_id"]} if isinstance(node.get("fact_id"), int) else set()
        return own.union(*(_fact_ids(v) for v in node.values()))
    if isinstance(node, list):
        return set().union(*(_fact_ids(v) for v in node)) if node else set()
    return set()


def save_night(homes: Homes, profile: str, doc: dict) -> None:
    """The night's questions after an answer or a sweep: the file, the report rendered from it, and the counts a session
    starts with."""
    pdir = homes.profile(profile)
    write_json(pdir / "questions.json", doc)
    write_private(pdir / "report.md", report.render(doc))
    summary = read_json(homes.summary, {}) or {}
    entry = (summary.setdefault("profiles", {})).setdefault(profile, {})
    sections = questions.open_sections(doc["questions"])
    entry.update(generated_at=doc["generated_at"], open=sum(sections.values()), sections=sections)
    write_json(homes.summary, summary)


def sweep_profile(homes: Homes, profile: str, doc: dict, prov, gone: set) -> tuple[int, bool]:
    """Take the facts in *gone* out of every copy this profile keeps; the caller holds the lock and has read *doc* and a
    readable store. (questions scrubbed, whether every copy could be cleaned)."""
    pdir = homes.profile(profile)
    # Swept once already, and left open: dreamem 0.12 and before did so (a merge's two facts went with their ids).
    about = [q for q in doc["questions"] if gone & questions.fact_ids(q)
             or questions.forgotten(q) and q["status"] in questions.OPEN]
    before = json.dumps(about, sort_keys=True)
    for q in about:
        questions.forget(q)
    waiting = doc.get("unaudited") or []  # checks a partial night put off
    doc["unaudited"] = [w for w in waiting if w["fact_id"] not in gone]
    if json.dumps(about, sort_keys=True) != before or len(doc["unaudited"]) != len(waiting):
        save_night(homes, profile, doc)
    questions.drop_rests(pdir / "state", gone)  # the agent's rests of a forgotten fact (digests of its text)
    errors = []
    if gone & _fact_ids(read_json(pdir / "dream.json", {})):
        # The night's output holds facts that never became a question too: removed whole, it is a record.
        try:
            (pdir / "dream.json").unlink(missing_ok=True)
        except OSError:  # Windows: another program holds it open
            errors.append("dream.json")
    if doc.get("store") and prov.name == providers.DEFAULT:  # the engine's own sweep reads the store
        cfg = engine_config(store=Path(doc["store"]), settings={}, tz="UTC", min_trust=None)
        errors += engine_forget_sweep(state_dir=pdir / "state", config=cfg).get("errors") or []
    elif doc.get("store"):  # another system: what it no longer holds, swept from the engine's copies
        cfg = engine_config(store=None, settings={}, tz="UTC", min_trust=None, external=True)
        errors += engine_forget_sweep(state_dir=pdir / "state", config=cfg, tombstones=gone,
                                      facts=prov.facts() or []).get("errors") or []
    return len(about), not errors


def forget_sweep(homes: Homes, out=sys.stdout) -> int:
    """Remove facts forgotten since the night from our copies: the questions (and the report rendered from them), the
    night's JSON, and — through the engine's own sweep — its cooldowns, reject list, proposals and diary."""
    with Lock(homes.lock, wait=10):
        problems = 0
        for pdir in sorted(homes.profiles.glob("*")) if homes.profiles.is_dir() else []:
            doc = read_json(pdir / "questions.json")
            if not doc:
                continue
            prov = providers.get(doc.get("provider"), doc.get("store"), pdir / "state")
            if doc.get("store") and not prov.readable():
                print(f"{pdir.name}: nothing swept — the store cannot be read ({doc['store']})", file=out)
                problems += 1
                continue
            gone = prov.gone() if doc.get("store") else set()
            scrubbed, clean = sweep_profile(homes, pdir.name, doc, prov, gone)
            problems += not clean
            print(f"{pdir.name}: {scrubbed} question(s) scrubbed", file=out)
        return 1 if problems else 0


def status(homes: Homes, out=sys.stdout) -> int:
    settings, warnings = config.load(homes)
    summary = read_json(homes.summary, {}) or {}
    store_cfg = config.holomem_store(homes)
    print(f"home: {homes.dreaming}", file=out)
    print(f"clients: {', '.join(settings.get('clients') or [])}; timezone: "
          f"{config.timezone_name(settings.get('timezone', 'auto'))}", file=out)
    found = store_cfg.path is not None and store_cfg.path.exists()
    print(f"holographic-memory: {store_cfg.path} (scope {store_cfg.scope}){'' if found else ' — not found'}", file=out)
    for p in config.profiles(homes, settings):
        entry = (summary.get("profiles") or {}).get(p.name) or {}
        err = f" — error: {entry['error']}" if entry.get("error") else ""
        cov = ", ".join(f"{k} {v}" for k, v in (entry.get("coverage") or {}).items())
        kind = "" if p.provider == providers.DEFAULT else f" ({providers.get(p.provider).title})"
        night = report.local_time(entry["generated_at"]) if entry.get("generated_at") else "never"
        print(f"profile {p.name}{kind}: store {p.store or 'none'}; last night {night}; "
              f"open {entry.get('open', 0)}{'; coverage ' + cov if cov else ''}{err}", file=out)
    chosen = settings.get("dream_time") or "not chosen (the first session of each day)"
    print(f"dream time: {'the first session of each day' if chosen == config.ANY_TIME else chosen}", file=out)
    if pitfalls.enabled(settings):
        path = pitfalls.script(homes, settings)
        waiting = (summary.get("pitfalls") or {"waiting": "no night yet"})["waiting"]
        print("field notes: " + ("no field-notes script found ([note_candidates] script in config.toml names it)"
                                 if path is None else f"{path} gave no number last night" if waiting is None else
                                 waiting if isinstance(waiting, str) else report.pitfalls_wait(waiting)), file=out)
    seen = summary.get("notes") or {}
    for path in seen.get("elsewhere") or []:
        print(f"auto memory moved by a project setting to {path} — not read (it holds only in a trusted folder)",
              file=out)
    for problem in seen.get("problems") or []:
        kind, _, where = problem.partition(":")
        print(f"memory notes: {where} — {'a format not read yet' if kind == 'unknown-format' else kind}; "
              "coverage partial", file=out)
    print(f"last success: {summary.get('last_success', 'never')}; due now: {due(homes)}", file=out)
    from . import install  # here: install is only needed for this line

    starters = install.pass_starters(homes)
    print("nightly run: " + (", ".join(starters) if starters else
                                  install.NOTHING_RUNS.split(": ", 1)[1]), file=out)
    for w in warnings + store_cfg.problems:
        print(f"warning: {w}", file=out)
    return 0
