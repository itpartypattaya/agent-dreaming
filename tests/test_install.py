"""Installing into Codex: one marked block, idempotent, removable exactly; the TOML stays valid; the user's own
settings around it are kept. The skill ships one text for both CLIs, named per CLI."""
import io
import json
import tomllib
from pathlib import Path

import pytest

from dreamem import install

USER = 'model = "gpt-6.1-sol"\n\n[features]\nmemories = true\n'


def test_block_is_added_once_and_removed_exactly():
    once = install.codex_text(USER)
    twice = install.codex_text(once)
    assert once == twice
    parsed = tomllib.loads(once)
    hooks = parsed["hooks"]["SessionStart"]
    assert len(hooks) == 2
    assert [h["hooks"][0].get("async", False) for h in hooks] == [False, True]
    assert all("-I -m dreamem hook session-start --client codex" in h["hooks"][0]["command"] for h in hooks)
    assert parsed["model"] == "gpt-6.1-sol" and parsed["features"]["memories"] is True
    assert install.codex_text(once, remove=True) == USER


def test_install_codex_dry_run_writes_nothing(tmp_path, monkeypatch):
    from dreamem.paths import homes

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    h = homes({"CODEX_HOME": str(tmp_path / ".codex"), "DREAMEM_HOME": str(tmp_path / ".dreaming")})
    out = io.StringIO()
    assert install.install_codex(h, remove=False, dry_run=True, out=out) == 0
    assert not (tmp_path / ".codex" / "config.toml").exists()
    assert not (tmp_path / ".agents").exists()
    assert install.install_codex(h, remove=False, dry_run=False, out=out) == 0
    skill = (tmp_path / ".agents" / "skills" / "dreaming" / "SKILL.md").read_text(encoding="utf-8")
    assert skill.startswith("---\nname: dreaming\n")
    assert install.install_codex(h, remove=True, dry_run=False, out=out) == 0
    assert install.MARK_BEGIN not in (tmp_path / ".codex" / "config.toml").read_text(encoding="utf-8")
    assert not (tmp_path / ".agents" / "skills" / "dreaming").exists()


def test_windows_command_survives_powershell():
    cmd = install.windows_command("hook", "session-start")
    assert not cmd.startswith('"')  # a quoted path followed by arguments is a ParserError in PowerShell


def test_plugin_skill_is_the_package_skill():
    root = Path(__file__).resolve().parent.parent
    plugin = (root / "claude-plugin" / "skills" / "dream" / "SKILL.md").read_text(encoding="utf-8")
    package = (root / "dreamem" / "skill" / "SKILL.md").read_text(encoding="utf-8")
    assert plugin == package
    assert plugin.startswith("---\nname: dream\n")


def test_skill_frontmatter_is_strict_yaml():
    # The plugin directory's scan and Codex read the frontmatter with a strict YAML parser. Claude Code forgives a
    # broken one, so nothing shows locally, but the directory then "couldn't read part of the plugin cleanly" and holds
    # every version for a manual review (REACH_UNKNOWN), and a strict reader gets no name or description at all.
    import yaml

    root = Path(__file__).resolve().parent.parent
    for path in (root / "dreamem" / "skill" / "SKILL.md", root / "claude-plugin" / "skills" / "dream" / "SKILL.md"):
        text = path.read_text(encoding="utf-8")
        _, frontmatter, body = text.split("---\n", 2)
        meta = yaml.safe_load(frontmatter)
        assert set(meta) == {"name", "description"}, path
        assert meta["name"] == "dream"
        assert isinstance(meta["description"], str) and "\n" not in meta["description"]
        assert meta["description"].startswith("Go through last night's memory questions")
        assert "Dreaming <date>" in meta["description"]  # the session-start line still triggers the review
        assert body.strip()


def test_skill_without_dreamem_gives_the_readme_install_command():
    # A person who has the plugin but not the program must get it from the skill in one step: the very command the
    # README gives. (0.9.2 left only a link, for the Anthropic directory; on 28.11.2026 Anton dropped the directory,
    # the plugin goes through the repository's own marketplace, so the command is back.)
    root = Path(__file__).resolve().parent.parent
    readme = (root / "README.md").read_text(encoding="utf-8")
    command = "uv tool install git+https://github.com/itpartypattaya/agent-dreaming"
    assert command in readme
    for skill_path in (root / "dreamem" / "skill" / "SKILL.md", root / "claude-plugin" / "skills" / "dream" / "SKILL.md"):
        skill = skill_path.read_text(encoding="utf-8")
        assert "## When `dreamem` is missing" in skill
        assert command in skill.split("## When `dreamem` is missing", 1)[1]


def test_plugin_descriptions_promise_nothing_the_skill_does_not_keep():
    # The plugin's manifest and the marketplace entry said "read-only" and "changes memory only on your yes", while
    # the skill (since 0.9.0) has the agent correct a technical fact and merge a retelling itself, and delete notes.
    # Every description a person reads before installing must say what really happens.
    root = Path(__file__).resolve().parent.parent
    manifest = json.loads((root / "claude-plugin" / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    market = json.loads((root / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    skill = (root / "claude-plugin" / "skills" / "dream" / "SKILL.md").read_text(encoding="utf-8")
    assert "--verified" in skill  # the agent does answer some questions itself
    entry = next(p for p in market["plugins"] if p["name"] == "agent-dreaming")
    for description in (manifest["description"], market["description"], entry["description"]):
        lowered = description.lower()
        assert "only on your yes" not in lowered, description
        assert "read-only memory review" not in lowered, description
    for description in (manifest["description"], entry["description"]):
        assert "technical" in description.lower(), description  # what the agent changes on its own is named
    assert "~/.dreaming" in manifest["description"]  # where the nightly pass writes


def test_plugin_icon_sits_where_the_directory_looks():
    # The directory takes the picture from .claude-plugin/icon.png without any field naming it (checked on a scan of
    # a branch without `icon` on 05.11.2026: no "No icon" warning). It wants a square PNG or JPEG, 512 to 2048 px.
    import struct

    icon = Path(__file__).resolve().parent.parent / "claude-plugin" / ".claude-plugin" / "icon.png"
    data = icon.read_bytes()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    width, height = struct.unpack(">II", data[16:24])
    assert width == height and 512 <= width <= 2048


def test_plugin_manifest_holds_only_what_claude_code_reads():
    # Claude Code ignores the directory's listing fields, and the directory warns about each one ("Unrecognized field",
    # "Field from another tool's manifest"). The listing keeps the links it took when the submission was created, so
    # the manifest does not need them; the README and PRIVACY.md carry them for people.
    import json

    manifest = json.loads(
        (Path(__file__).resolve().parent.parent / "claude-plugin" / ".claude-plugin" / "plugin.json").read_text(
            encoding="utf-8"
        )
    )
    listing_only = {"icon", "documentationUrl", "supportUrl", "privacyPolicyUrl", "termsOfServiceUrl"}
    assert not listing_only & set(manifest)
    assert {"name", "version", "description"} <= set(manifest)


def test_schedule_specs_run_if_due():
    for platform in ("win32", "darwin", "linux"):
        _name, content = install.schedule_spec(platform)
        assert "-I -m dreamem run --if-due" in content or "<string>--if-due</string>" in content
    assert "<StartWhenAvailable>true</StartWhenAvailable>" in install.schedule_spec("win32")[1]
    assert "Persistent=true" in install.schedule_spec("linux")[1]


def test_engine_is_self_contained():
    """The engine ships with the package and loads nothing from another project: no import of a sibling repository,
    no tool that syncs it, its licence and notice in place."""
    root = Path(__file__).resolve().parent.parent
    engine = root / "dreamem" / "engine"
    assert (engine / "LICENSE").exists() and (engine / "NOTICE.md").exists()
    assert not (root / "tools" / "sync_dream.py").exists()
    for path in engine.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "hermes-dreaming/" not in text.replace("hermes-dreaming/issues", "")
    from dreamem import engineapi

    for gone in ("dream_judge.py", "dream_yaml.py", "dream-reject.py"):  # the network judge, the Hermes readers
        assert not (engineapi.ENGINE_DIR / gone).exists()
    source = (engineapi.ENGINE_DIR / "dream.py").read_text(encoding="utf-8")
    for word in ("HERMES_HOME", "os.environ", "config.yaml", "state.db\"", "subprocess"):
        assert word not in source, word


def test_another_skill_named_dreaming_is_never_overwritten_or_removed(tmp_path, monkeypatch):
    """Security review: hermes-dreaming ships a skill named `dreaming` too; install and uninstall must leave a skill
    that is not ours as it is."""
    from dreamem.paths import homes

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    h = homes({"CODEX_HOME": str(tmp_path / ".codex"), "DREAMEM_HOME": str(tmp_path / ".dreaming")})
    theirs = tmp_path / ".agents" / "skills" / "dreaming" / "SKILL.md"
    theirs.parent.mkdir(parents=True)
    theirs.write_text("---\nname: dreaming\n---\nsomeone else's skill\n", encoding="utf-8")
    out = io.StringIO()
    install.install_codex(h, remove=False, dry_run=False, out=out)
    assert theirs.read_text(encoding="utf-8").endswith("someone else's skill\n")
    assert "not ours" in out.getvalue()
    install.install_codex(h, remove=True, dry_run=False, out=io.StringIO())
    assert theirs.exists()


def _codex_appended(text: str, setting: str) -> str:
    """What Codex does with a new table: it appends it at the end of the file — inside our block, before its end mark
    (seen live 2026-10-31: `[tui] screen_reader_detection_done = true`)."""
    return text.replace(install.MARK_END, setting + "\n" + install.MARK_END)


def test_a_setting_codex_appended_inside_the_block_is_kept():
    tui = "[tui]\nscreen_reader_detection_done = true\n"
    live = _codex_appended(install.codex_text(USER), tui)
    again = install.codex_text(live)  # reinstall / upgrade
    parsed = tomllib.loads(again)
    assert parsed["tui"]["screen_reader_detection_done"] is True
    assert len(parsed["hooks"]["SessionStart"]) == 2
    assert install.codex_block() in again  # our hooks byte for byte: their trust (a hash) holds
    assert again.index(install.MARK_END) < again.index("[tui]")  # set outside our block, never removed with it
    assert install.codex_text(again) == again
    removed = install.codex_text(live, remove=True)
    assert tomllib.loads(removed)["tui"]["screen_reader_detection_done"] is True
    assert install.MARK_BEGIN not in removed and "dreamem" not in removed
    assert tomllib.loads(removed)["model"] == "gpt-6.1-sol"


def test_an_old_block_with_another_python_is_replaced_not_kept():
    old = install.codex_text(USER).replace(install.python_path(), "C:/old/python.exe")
    old = old.replace(str(Path(install.sys.executable)).replace("\\", "\\\\"), "C:\\old\\python.exe")
    assert "C:/old/python.exe" in old
    new = install.codex_text(_codex_appended(old, "[tui]\nalt_screen = false\n"))
    assert "C:/old/python.exe" not in new and "old\\python" not in new
    assert len(tomllib.loads(new)["hooks"]["SessionStart"]) == 2 and tomllib.loads(new)["tui"]["alt_screen"] is False


def test_our_hooks_are_known_with_a_comment_or_spaces_in_the_header():
    """Codex review of PR #4: a hand-added comment or spaces in a table header are still the same TOML table."""
    edited = install.codex_text(USER)
    edited = edited.replace("[[hooks.SessionStart.hooks]]\n", "[[ hooks.SessionStart.hooks ]] # session hook\n", 1)
    edited = edited.replace("[[hooks.SessionStart]]\n", "[[hooks.SessionStart]]   # dreaming\n", 1)
    assert len(tomllib.loads(edited)["hooks"]["SessionStart"]) == 2
    again = install.codex_text(edited)
    assert len(tomllib.loads(again)["hooks"]["SessionStart"]) == 2
    removed = install.codex_text(edited, remove=True)
    assert "dreamem" not in removed and "hooks" not in tomllib.loads(removed)


def test_no_time_question_without_a_terminal(tmp_path):
    """Seen live: `dreamem install codex < /dev/null` printed the time question — on Windows the NUL device says
    isatty() == True. Without a person at a terminal nothing is asked (the agent asks in a session instead)."""
    import os
    import subprocess
    import sys

    env = {**os.environ, "USERPROFILE": str(tmp_path), "HOME": str(tmp_path),
           "CODEX_HOME": str(tmp_path / ".codex"), "DREAMEM_HOME": str(tmp_path / ".dreaming")}
    proc = subprocess.run([sys.executable, "-m", "dreamem", "install", "codex"], stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, encoding="utf-8", env=env, timeout=60)
    assert proc.returncode == 0, proc.stderr
    assert "What time of day" not in proc.stdout


def test_the_trust_reminder_only_when_our_hooks_change(tmp_path, monkeypatch):
    """Seen live: the reminder to trust the hooks came when only a setting of Codex was moved out of our block — the
    hooks were unchanged and trusted already."""
    from dreamem.paths import homes

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    h = homes({"CODEX_HOME": str(tmp_path / ".codex"), "DREAMEM_HOME": str(tmp_path / ".dreaming")})
    first = io.StringIO()
    install.install_codex(h, remove=False, dry_run=False, out=first, prompt=lambda q: "any")
    assert "/hooks" in first.getvalue()
    cfg = tmp_path / ".codex" / "config.toml"
    cfg.write_text(_codex_appended(cfg.read_text(encoding="utf-8"), "[tui]\nalt_screen = false\n"), encoding="utf-8")
    second = io.StringIO()
    install.install_codex(h, remove=False, dry_run=False, out=second)
    assert "backup" in second.getvalue()  # the file did change
    assert "/hooks" not in second.getvalue()
    cfg.write_text(cfg.read_text(encoding="utf-8").replace("timeout = 10", "timeout = 5"), encoding="utf-8")
    third = io.StringIO()
    install.install_codex(h, remove=False, dry_run=False, out=third)
    assert "/hooks" in third.getvalue()  # a hook was rewritten: its trust is gone, say so


def test_no_trust_reminder_for_a_header_written_another_way(tmp_path, monkeypatch):
    """Codex review of 0.3.3: a header of our block with spaces or a comment is the same hook to Codex (its trust is
    kept by the hook as it parses, and its place), yet the reminder came because the block's text differed."""
    from dreamem.paths import homes

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    h = homes({"CODEX_HOME": str(tmp_path / ".codex"), "DREAMEM_HOME": str(tmp_path / ".dreaming")})
    install.install_codex(h, remove=False, dry_run=False, out=io.StringIO(), prompt=lambda q: "any")
    cfg = tmp_path / ".codex" / "config.toml"
    cfg.write_text(cfg.read_text(encoding="utf-8").replace("[[hooks.SessionStart.hooks]]",
                                                           "[[ hooks.SessionStart.hooks ]] # session hook", 1),
                   encoding="utf-8")
    again = io.StringIO()
    install.install_codex(h, remove=False, dry_run=False, out=again)
    assert "backup" in again.getvalue()  # the file did change: the header is written back as ours
    assert "/hooks" not in again.getvalue()


def test_a_trust_reminder_when_our_hooks_move(tmp_path, monkeypatch):
    """Codex keeps trust per hook by its place too (``session_start:<group>:<hook>``). A hook group of someone else's
    inside our block, before our hooks, is moved out after it: our hooks move up a place and need trusting again."""
    from dreamem.paths import homes

    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    h = homes({"CODEX_HOME": str(tmp_path / ".codex"), "DREAMEM_HOME": str(tmp_path / ".dreaming")})
    cfg = tmp_path / ".codex" / "config.toml"
    install.install_codex(h, remove=False, dry_run=False, out=io.StringIO(), prompt=lambda q: "any")
    text = cfg.read_text(encoding="utf-8")
    cfg.write_text('[[hooks.SessionStart]]\n[[hooks.SessionStart.hooks]]\ntype = "command"\ncommand = "other"\n\n' + text,
                   encoding="utf-8")
    again = io.StringIO()
    install.install_codex(h, remove=False, dry_run=False, out=again)
    assert "/hooks" not in again.getvalue()  # nothing of ours changed: not even rewritten
    cfg.write_text(text.replace(install.MARK_BEGIN + "\n", install.MARK_BEGIN + '\n[[hooks.SessionStart]]\n'
                                '[[hooks.SessionStart.hooks]]\ntype = "command"\ncommand = "other"\n\n', 1),
                   encoding="utf-8")
    moved = io.StringIO()
    install.install_codex(h, remove=False, dry_run=False, out=moved)
    assert "backup" in moved.getvalue() and "/hooks" in moved.getvalue()
    assert 'command = "other"' in cfg.read_text(encoding="utf-8")  # theirs kept, after our block


@pytest.mark.parametrize("group", [0, 1])
@pytest.mark.parametrize("place", ["before ours", "after ours"])
def test_a_hook_of_theirs_in_our_group_is_kept_with_its_group(group, place):
    """Codex runs every hook of a group: the person may add theirs under a header we wrote."""
    header, theirs = "[[hooks.SessionStart]]\n", '[[hooks.SessionStart.hooks]]\ntype = "command"\ncommand = "echo custom"\n\n'
    before, first, second = install.codex_text('model = "gpt-6"\n').split(header)
    groups = [first, second]
    ours, mark, rest = groups[group].partition(install.MARK_END)
    groups[group] = (theirs + ours if place == "before ours" else ours + theirs) + mark + rest
    grown = header.join([before, *groups])

    def groups_of(text):
        return [[h["command"] for h in g["hooks"]] for g in tomllib.loads(text)["hooks"]["SessionStart"]]

    removed = install.codex_text(grown, remove=True)
    assert groups_of(removed) == [["echo custom"]] and "dreamem" not in removed
    updated = install.codex_text(grown)
    assert ["echo custom"] in groups_of(updated)  # a group of its own, not a part of one of ours
    assert len(groups_of(updated)) == 3 and install.codex_text(updated) == updated
