# Privacy

agent-dreaming runs entirely on your computer. It has no server, no account, no telemetry, and makes no network
connections: the pass is a local program that reads files and writes a report.

## What it reads

- Claude Code transcripts (`<config dir>/projects/*/*.jsonl`), auto-memory notes (`projects/*/memory/*.md`) and
  subagents' memory (`agent-memory/*/`, a project's `.claude/agent-memory[-local]/*/`).
- Antigravity's and Gemini CLI's sessions under `~/.gemini` (only what you typed), and `~/.gemini/GEMINI.md`.
- Codex CLI sessions (`$CODEX_HOME/sessions`, `archived_sessions`) and memories (`memories*/`).
- `CLAUDE.md` / `AGENTS.md` instruction files (to avoid asking about what they already say).
- The holographic-memory database, opened read-only (SQLite may create its `-wal`/`-shm` side files, as for any
  reader of a database in WAL mode; the database itself is never written), its outcome journal included when it is
  on: which facts an answer used and the agent's report on how it went.
- The reference MCP `memory` server's JSONL file, when the CLIs' MCP config names it or you do (read only).
- holographic-memory's fact bridge with a Hermes agent, only when a pair of it is set up
  (`~/.holographic/bridge/<pair>/journal.db`): the pass runs holomem's own read-only `holomem bridge candidates <pair>
  --json` (stdin closed) and keeps two numbers per pair — how many facts wait for your decision to go to the agent,
  how many of its facts wait to move into your memory. No text, address or fingerprint of a fact is kept. The texts
  are loaded only in the review, by `holomem bridge show`: from then on they are in that session's model context
  and history.

- Only with `[note_candidates]` on (off by default): one number, how many pitfalls marked in your logs wait to become
  field notes. The pass runs the field-notes script on this computer (`fieldnotes.py candidates --count`, stdin
  closed); the script reads the logs you named in its own settings and keeps, in its own store, which of them it has
  read and hashes of the marked paragraphs, no text. Whatever else it prints is dropped.

Of the transcripts it keeps only what you typed yourself, within the window (30 days by default).

## What it stores

Everything goes to `~/.dreaming` (or `DREAMEM_HOME`), readable by your user only:

- the questions of the last night and their answers (`questions.json`, `report.md`), the engine's output (`dream.json`);
  of earlier answers still to be checked as yours, their ids and dates, for 30 days at most;
- cooldowns, the list of rejected facts, the duplicate proposals, a snapshot of note sizes and a short diary of
  nights (`profiles/*/state`), and the journal reports you have answered about (`outcomes.json`, their ids);
- the question about a fact from the journal carries the agent's one-line correction, unless it holds a secret;
- possible new facts: which session file a clause is in and keyed digests (HMAC-SHA256 with `~/.dreaming/salt`, made
  on this computer, never sent anywhere) of the message and the clause — no words; the review reads the clause again
  from the session file to show it to your agent, and a message changed since is never shown. The fact you approve
  is in the question file only until it is saved to memory; then only the new fact's id stays. The digests of
  clauses you answered about (`candidates.json`) keep them from being offered again;
- for the MCP `memory` server, `ids.json` and `first-seen.json`: a digest of each observation with the number it
  goes by here and the day it was first seen — no words;
- `claude-lines.json`: for each transcript, where the lines that may be yours start and end and how far it was read —
  numbers only, no words — so the next pass reads only what is new.

Your messages are read into memory for the length of one pass and written nowhere — not as a copy, not as an
evidence snippet. Memory notes are not copied either: a question quotes the note it is about. A message or note that
holds a secret (a key, token, password) or an instruction aimed at an agent is left out of the pass entirely.

When a fact is forgotten in holographic-memory, or an observation deleted from the MCP `memory` file, `dreamem
forget-sweep` (and every pass, every `dreamem show`, and the `dreamem applied` of a "forget") removes it from these files.

## What it shares

Nothing. The one line a session sees at start holds counts only. The questions — and the clauses of possible new
facts with their messages, read again from your session files — are shown to the agent of your session when you ask
for the review; that agent is subject to its own provider's terms.

## Removing it

`dreamem install codex --uninstall`, `dreamem install antigravity --uninstall`, `/plugin uninstall agent-dreaming`, `uv tool uninstall agent-dreaming`, then delete
`~/.dreaming`.
