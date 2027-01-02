# Changelog

## Unreleased

- **The night can say how many pitfalls wait to become field notes** (`[note_candidates]` `enabled = true`, off by default; needs
  a [field-notes](https://github.com/itpartypattaya/field-notes) with the `candidates` command). One line with a number, in the report,
  in `dreamem show` and at the start of a session; the texts stay with the field-notes skill. After you were shown it, it comes again
  when more wait, or after a week. No answer from the script: the report is as it was, and `dreamem status` says why. The skill's text
  has a short section about it (Codex and Antigravity: run `dreamem install …` again).

## 0.12.12 — 2027-01-02

- The filter of secrets is the one of holographic-memory 0.21.14. A login with a file or a folder named shortly before it was let through:
  «Die Datei enthält Login: vera/Kitty2019» and "Shared folder login: vera/Kitty2019" were not seen as secrets in 0.12.11, so such a
  message was read in the night.

## 0.12.11 — 2027-01-01

- The filter of secrets is the one of holographic-memory 0.21.13. A login with its password in a list («Доступы:\n- сервер: vera /
  Kitty2019») and after the words for an access or an account in other languages («Zugang zum Server: …», «账号: …») was not seen as a
  secret, so such a message was read in the night. A folder, a file and a repository are no login in those languages either. The
  skill's text did not change.

## 0.12.10 — 2027-01-01

- The filter of secrets is the one of holographic-memory 0.21.12. A login with a password of two words around one to three digits was
  taken for a thing's name («Доступ к серверу: vera/Kitty7Cat», "Login: vera/Winter9Storm"), so such a message was read in the night.
  After a project, a repository or a service called by its name such a pair is no secret, as before; «Доступ к стенду: acme/Stage2Prod»
  is taken for one now. The skill's text did not change.

## 0.12.9 — 2026-12-28

- One message can no longer keep the night from ending. The filter of secrets is the one of holographic-memory 0.21.11: a long word in
  capitals after a login ("Login: vera/…") took it exponential time, a tenth of a second at 30 letters and hours at 60, and the night puts
  every message through it. What counts as a secret is the same. The skill's text did not change.

## 0.12.8 — 2026-12-25

- The filter of secrets is the one of holographic-memory 0.21.9. A password after the place it is kept in was not seen as a secret in
  some forms («Die Kennwörter liegen im Tresor: …», «…, es ist Büro2026», «Пароль сменили, номер заявки: …, это новый пароль»), so such
  a message was read in the night. An ordinary sentence there, "stored with KeePassXC2, rotated on May 12, 2026", was taken for a secret
  and is read now. The skill's text did not change.

## 0.12.7 — 2026-12-25

- The filter of secrets is the one of holographic-memory 0.21.6. A password in one German or Dutch word with what it is for was not
  seen as a secret («Das Adminpasswort ist …», «Het wifiwachtwoord is …»), so such a message was read in the night. The skill's
  text did not change.

## 0.12.6 — 2026-12-24

- The filter of secrets is the one of holographic-memory 0.21.5. The id of a request beside a password was taken for the password
  ("For password resets, the request ID is …"), so such a message was not read in the night; it is now. The night's own rule is
  stricter, as before: a message with a value after a colon in a sentence about a password, "The password was reset by Vera,
  ticket number: INC0045321", is still not read. The skill's text did not change.

## 0.12.5 — 2026-12-24

- The filter of secrets is the one of holographic-memory 0.21.4. A password said after the place it is kept in was not seen as a
  secret («Пароль хранится в KeePassXC2, он …», "The password is stored in KeePassXC2, it is …"), so such a message was read in
  the night. The skill's text did not change.

## 0.12.4 — 2026-12-24

- The filter of secrets is the one of holographic-memory 0.21.3. A login and its password after what they open were not seen
  as a secret («Доступ к серверу: admin/Summer2024», «Учётка vera/Kitty2019»), so such a message was read in the night;
  «Марк хранит пароль от Wi-Fi в KeePassXC2» was taken for one and left out. The skill's text did not change.

## 0.12.3 — 2026-12-23

- The filter of secrets is the one of holographic-memory 0.21.2. A project's key given with a colon, `=`, a dash or «это»
  before it, the sentence going on after it, was not seen as a secret («Ключ шифрования проекта: … хранится в сейфе»), so
  such a message was read in the night. The skill's text did not change.

## 0.12.2 — 2026-12-23

- The filter of secrets is the one of holographic-memory 0.21.1. A password or a key shaped like a name, with the sentence
  going on after it, was not seen as a secret («Пароль сервера Summer2024 работает», «Ключ шифрования проекта …»), so such a
  message was read in the night and such an answer recorded. «Пароль сервера Prod2026 нужно сменить» is still read.

## 0.12.1 — 2026-12-23

The small findings of the full review of 2026-12-23. The skill's text changed: after the update run `dreamem install codex`,
and restart Claude Code for its plugin.

- A fact you asked to forget leaves the dream's own copies at once: at `dreamem applied` after a "forget", and at the next
  `dreamem show` when it was forgotten elsewhere. Before, its text stayed in `dream.json` and `proposals.json` until the
  next night or a `dreamem forget-sweep`. Its question ends, and no longer counts as open in the session's line; an answer
  to one shown before the forget is refused.
- A command run while a pass holds `~/.dreaming` says so and exits with code 3; it ended with a traceback.
- Of two facts that look like one, the one you said or confirmed stays, also when an agent's conclusion is longer: what
  only the conclusion says, a number or a code too, is shown, and is not merged without a text.
- "Dreaming <date>" and "Night of …" are your local date (a pass at 00:30 was yesterday's), and so are the days a possible
  new fact was said on. "I have 2 dogs" and "I have 3 dogs", Alexander and Alexandra are two possible new facts, not one
  said on two days.
- Settings with a byte order mark (saved by Notepad) are read; settings in another encoding no longer end every command
  with a traceback. `dreamem status` and `dreamem run` name holographic-memory's settings they could not read.
- A store whose path has a `#` in it: confirmations are read from it, and no empty file appears beside it.
- With the fact bridge set up, the nightly task opens no console window on Windows.
- README: what **reject** does to memory, what only the skill's rule protects, duplicates in the MCP `memory` server.
- The filter of secrets is the one of holographic-memory 0.21.0 (the copy here had stayed at an old version), and the tests
  fail when it is not, word for word: a password said in an ordinary sentence («Пароль почты Веры kotik2019»), a card number
  or code, Hugging Face and npm tokens, a pair after "credentials" are now left out of what the night reads and of what an
  answer may record.
- `dreamem install codex --uninstall` keeps the header of a `SessionStart` group that also holds a hook of yours. The
  hook was kept, but as a single table instead of a list of groups.

## 0.12.0 — 2026-12-23

What the full review of 2026-12-23 found next. The skill's text changed: after the update run `dreamem install codex`, and
restart Claude Code for its plugin.

- A fact you contradicted in a conversation is asked about (`said_otherwise`): a newer message that gives the same thing
  another number, negates it or says what replaced it. Before, such a message only stopped counting as a mention. Up to
  three a night; your words are not kept, the review reads the sentence again from the session file.
- "Still true?" reaches what you said or confirmed yourself, and what recall has offered: after 90 days without a mention,
  a change or a confirmation, one a night. It was asked only about facts trusted at 0.5 or less that were never recalled.
- "No" to "an agent stored this — is it right?" ends the fact (`memory_end`). It lowered the trust to the very limit of
  recall, and the fact kept coming.
- "Not my answer" takes back an `outdated` and a `no` too, and carries the version that answer left: a later change by
  someone else is refused by the store, not undone in its place.
- `dreamem applied --fact-id` checks that memory holds the text that was to be saved: `memory_add` may answer with a fact
  and store nothing. `later` on an answer already recorded is refused, as any other answer is.
- Facts you said no longer take the places of an agent's conclusions in the queue of thirty; a report of an answer gone
  wrong counts for the version it was about; a text you confirmed is not offered for a confirmation a month later; the
  facts of a "merge?" pair are in no other question that night.
- While the store cannot be read, the review shows nothing about its facts: it cannot say what you asked to forget.
  A Codex archive that was cut off counts as read in part. `dreamem run --profile` with an unknown name is an error, and a
  run of some profiles leaves the night due. What a tool said (`--result`, `--reason`) goes through the filter of secrets.

## 0.11.3 — 2026-12-23

Fixes from a full review of 0.11.2 together with holographic-memory 0.19.0. No new setting. The skill's text changed: after
the update run `dreamem install codex`, and restart Claude Code for its plugin.

- A merge with the text that keeps both facts works when only the second names a path, a host, a code or a number. The
  merge was printed first and the new text second, so holographic-memory 0.12+ refused it, and the same question came
  back every night. The text is set first (`memory_correct`), then the facts are merged. The keywords of both stay (the
  second call used to clear them), and a review that stops between the two calls leaves both facts in memory.
- `yes --text` with the second fact's own text keeps the second fact.
- A Claude Code note is deleted as a copy only while the other note, or the fact, still says the same. This is checked
  for the person's answers too, not only the agent's, and once more by `dreamem verify` right before the edit.
- Texts are shown whole. A note was cut to 160 characters with no mark, and its answer deletes or replaces the file; a
  note next to its copy was cut to 300, a fact to 400.
- A conflict names the note it was found in. Of two notes that start with the same 160 characters the wrong one could be
  named, and edited.
- A question an earlier version asked about a note, from its first 160 characters, edits nothing: `dreamem run` asks it
  again with the whole note.
- The tests now make every printed call against a real holographic-memory store (`tests/test_live_holomem.py`).

## 0.11.2 — 2026-12-23

Fixes only: no new setting, no change of the skill's text.

Two facts that differ by a code:

- A word of letters and digits (`srv1` / `srv2`, `e5-large` / `e5-small`, `ALPHA7` / `BRAVO9`) was neither a word nor a
  number to the duplicate rule, so two different facts were offered as copies. Codes are compared like numbers now.

Open findings of the Codex reviews of 0.4–0.11:

- A fact holding a secret or an instruction to an agent is not shown by an `outcome` question either: it is held back
  (`outcome:unsafe`), as in every other section (review of #6).
- A fact merged into another since the report is not asked about: its row is gone, every answer was refused (#7).
- A report that names two facts asks about each: an answer about one no longer closes the question about the other
  (#6). Records of earlier versions still mean the whole report was answered.
- A candidate whose `save` failed keeps no words once it is answered `no`, `never`, `not-a-fact`, `already-stored` or
  `later`: the tool's error, which may quote the fact, stayed in `questions.json` (#10).
- MCP memory: a file read only in part (a line cut off) deletes nothing. The observations on that line were taken for
  deleted, and their questions, rejections and rests were removed (#13).
- Two notes, or a note and a fact, with different numbers ("opens at 9", "opens at 10") are not offered as copies (#13).
- A conflict with a Claude Code note prints the `fallback` call for holographic-memory 0.6–0.9 too (#18).
- The text the agent gave to an `outcome` question rests like its other answers, and is not asked about the next night
  as a new fact (#28).
- A conflict the agent checked is asked again when the memory entry changes past its first 160 characters. Conflicts it
  checked before this version may be asked once more (#28).
- An answer recorded as the person's is checked even when the next night reads the sessions only in part: the check
  waits (ids and dates, `unaudited` in `questions.json`) for the first night that reads them all, instead of being lost
  (#29). It is dropped once messages 20 minutes before the answer are no longer read (`corroboration_days`, at most
  30 days). An answer that old is not asked about after a long pause either, nor one about a fact forgotten since.
- `[bridge] holomem` with an apostrophe in a path (`C:\Users\O'Brien\…`) is printed so that PowerShell runs it too (#36).

## 0.11.1 — 2026-12-13

- The bridge question is reviewed with the same `holomem` the night counted it with (review of #33). With
  `[bridge] holomem` set (holomem not on PATH), the night produced the questions through that command, but the skill
  told the session to run bare `holomem`, which was not found, so the question stayed `later` for good. `dreamem show`
  now prints a `holomem command:` line under each bridge question (`holomem_command` in `--json`; `not found …` when
  there is none), both copies of the skill tell the session to run exactly that, and the `exchange_unavailable` alert
  names the same command.

## 0.11.0 — 2026-12-12

- At the fact bridge («мост») the session picks first and asks once: `holomem bridge show` gives every waiting
  fact (up to 50, each with its topic), the session keeps technical and unimportant ones back with
  `holomem bridge exclude` (it never sends or moves anything), shows what is left and asks one question;
  `already_decided` and `holomem bridge undo` are explained. Needs holographic-memory 0.16.0.
- Guards of the person's answer (Fable 5.2 review): `undo` with exactly the numbers they want back (without numbers
  it returns everything kept back); "never such" leaves the rest of the batch for a new question, never the same
  answer; once they answered nothing more is kept back; the session says how many it kept back and shows those on
  request; for `move` into this memory technical facts are kept, only duplicates, transient and outdated ones are
  held back; `already_sent` facts stay the person's; an older holomem is asked to be updated.

## 0.10.1 — 2026-12-10

- The bridge is called a bridge to the person too: the report and the review say "fact bridge" («мост»), as
  holographic-memory and the Hermes plugin do, instead of "fact exchange". The question's internal key stays
  `exchange`, so questions already stored keep working.

## 0.10.0 — 2026-12-10

- The fact exchange with a Hermes agent (holographic-memory's fact bridge, phase F5): when a pair is set up, the
  night counts the facts waiting for the person's decision — which may go to the agent, which of the agent's may move
  from the inbox into memory — through `holomem bridge candidates` and asks about them as one `exchange` question per
  pair, even on a night with nothing else to ask. Counts and the pair's name only are kept. The review shows each batch
  with `holomem bridge show` and records the person's answer with `holomem bridge resolve`; the agent never answers it
  itself. Without a pair nothing runs and nothing is said; when holomem cannot be run or fails, one alert with a code.
  `[bridge] holomem = [...]` in the settings runs holomem when it is not on PATH.

## 0.9.4 — 2026-12-02

An answer the person picked in the agent's question is theirs (Anton, 02.12: the review of 01.12 opened with four
"was this your answer?" about answers of 28.11, every one of them his).

- In Claude Code the review asks with the question tool, and the person answers by picking (buttons in the app and
  over Remote Control). Claude Code writes the pick as a tool result, which the reader skipped as the harness's line,
  and the review itself starts with a slash command, which is no message either. So a review answered with picks
  left nothing of the person's near its answers, and the next night asked about each of them again. The nightly
  pass now takes the time of a pick as the person's (only a real one: not a subagent's line, not a declined
  question, not a command's output with the same words); its text is never read as theirs, it backs no fact and
  starts no possible new fact.
- A pick counts only as the answer to a call of the question tool (`AskUserQuestion`) on an agent's line of the
  main session, with that tool's shape: the questions asked and answers each to one of them (a label, several, or
  the person's own text), not refused (`is_error`) or interrupted, and not on a line of a subagent, a scheduled
  job, a background task, a program driving the session or a compacted summary (Antigravity's and Codex's reviews
  of this release).
- A "was this your answer?" check left open by 0.9.3 is not carried on once the pass finds what backs the answer.
- The position cache of Claude Code transcripts is version 2: a cache of 0.9.3 skipped the lines of picks for good,
  so it is dropped and each transcript read whole once. A cache entry with a negative position or an impossible
  line length is read past: with matching digests either stopped the whole pass with an error (since 0.4.0). An
  unreadable cache is read past too, and a dry run leaves a broken cache where it is (it set it aside before).
- A transcript timestamp without a zone is UTC, as Claude Code writes them, not the machine's local time; a
  `turnOrigin` of an unknown shape is unknown, and no longer stops the pass.
- Known limits, unchanged: a message or pick in any session counts, not only the review's (the window is still
  the only link between an answer and the person); a line rewritten in the middle of a transcript to the same
  size, keeping its first and last 4 KiB, is not seen through the cache; a pick Claude Code wrote without
  `toolUseResult` is not read, and that answer is asked about.

## 0.9.3 — 2026-11-28

The plugin goes through this repository's own marketplace only (Anton: the Anthropic directory refused 0.9.1 and 0.9.2
for a stated set-up step without a pinned version and checksum, and a link to the README counted as one too).

- The skill gives the install command again when `dreamem` is missing, the same as the README.
- The marketplace entry no longer says "read-only" and "changes only on your yes": it says, as the plugin's own
  description since 0.9.2, that the agent corrects a technical fact it has checked and personal facts and
  preferences change only on your answer.

## 0.9.2 — 2026-11-28

The Anthropic directory refused 0.9.1 on two points of the plugin's text, not its code.

- The skill no longer gives the install command (`uv tool install git+…` fetched whatever the repository held, with no
  pinned version or checksum). Without `dreamem` it gives the person the link to the README's "Install" section.
- The plugin's description no longer says "read-only" and "changes memory only on your yes": since 0.9.0 the review
  agent corrects a technical fact it has checked and merges a duplicate that adds nothing by itself. It now says what
  the nightly pass writes (`~/.dreaming` only), what the agent closes on its own, and that personal facts and
  preferences change only on your answer. The README's opening says the same.

## 0.9.1 — 2026-11-27

Two guards around the review agent's own answers (Anton, after 0.9.0: which facts are technical was the skill's word
alone, and an agent leaving `--verified` out was taken for the person).

- A fact holographic-memory keeps as the person's preference (category `user_pref`) is never the agent's to close:
  not "it holds", not a correction, not a merge — read from the store right before, whatever the agent calls
  technical. The person answers it as before.
- An answer recorded as the person's is checked the next night: no message of theirs read in the 20 minutes before
  it → the first question of the review, "was this your answer?" (**mine** / **not-mine**). not-mine undoes a change
  or a correction it made (`memory_revert`); a confirmation or a merge has no undo call, and the review says so.
  Only answers that reached memory are checked, not while the sessions were read only in part, and an open check
  is carried to the next night. dreamem still writes nothing outside `~/.dreaming`.

## 0.9.0 — 2026-11-26

The review agent closes the questions a check settles, and asks you only the rest (Anton: "a technical question you
must find out yourself and close without me; ask only where you find no clear confirmation; I get a summary of what
was done and merged"). On the night of 25.11 this was done by hand, and showed what was missing.

- `dreamem decide Q <answer> --verified "<what was checked>"`: the agent's own answer — a version on the server, a
  path, a config, what you said in a session, a duplicate that adds nothing. `dreamem list` and `report.md` show
  these apart from your answers, with what was checked; the review ends with a summary.
- It is never recorded as yours. Its "it holds" (`keep`, `yes`) writes nothing to memory: before, the only way was
  `memory_feedback confirmed`, which says you agreed. dreamem keeps a digest of that fact's exact text (for a
  conflict, with what it was set against; no words) and does not ask about it for 30 days. A new text it gives is
  `origin: inferred`, and is not asked about the next night as "an agent stored this".
- A technical fact the agent corrects whoever stored it (Anton's rule of 16.11.2026), when the check gave a clear
  result; which facts are technical is the skill's rule. The fact's version is read again right before the call.
- The agent merges two facts it compared and found no contradiction in. When the second says more, `yes --text`
  gives the text that keeps both: a merge, then `memory_change` of the fact that stays (the person can do the
  same). A merge that would drop words only the second fact has is refused without it.
- dreamem refuses the agent what is yours: forget, reject, no, wrong, "people keep saying it", "said again", possible
  new facts; a rewrite or delete where no old text is kept (MCP `memory`, Claude Code notes) unless it is the same
  text as what is kept.
- "An agent stored this lately" and "corroborated — confirm?" take **changed**: a version moved on. Before, only
  **wrong** took a new text, and on 25.11 the agent called `memory_change` past dreamem.
- A question counts as answered only once its memory call succeeded. A recorded answer whose call was never made (the
  session ended) rested as answered for 14 days, and an "answer went wrong" report whose call was refused never came
  back (also one decided under 0.8); both come back now. `report.md` lists such answers apart, as waiting.
- A forgotten fact leaves an answered question too, with what the agent wrote about its check, and its rests.

The plan and the code were reviewed by Codex (gpt-6.2-sol) and Fable 5.2; their findings are in this release.

## 0.8.5 — 2026-11-24

- Example texts renamed: a few test facts, a README example and a comment of the screen use other invented
  names, places and hosts; each test checks what it checked before. No change to what dreamem does.

## 0.8.4 — 2026-11-07

Fewer and truer questions (Anton: confirmed facts came back every few days, and "conflicts" appeared where there were
none). Found in the store's own record: facts #35, #36, #38 were confirmed on 02.11 and again on 07.11, #41 and #43 on
02.11 and 06.11, #64 on 05.11 and 07.11.

- A fact whose current text you confirmed is not offered as "people keep saying it — mark as confirmed?" again; before,
  only a 3-day rest held it back. A fact of unknown origin confirmed through "corroborated — confirm?" no longer comes
  back as a promotion either. A new text of the fact may be asked about.
- A fact you answered about in one section is not asked about in another for 3 days (a promotion in the morning and a
  conflict that night, or a conflict's "keep" followed by "said again — confirm?").
- "keep" on a conflict now confirms the fact (`memory_feedback confirmed`), as the README always said; it wrote
  nothing, so the same conflict came back after its cooldown.
- A fact confirmed within 30 days is not asked "still true?" and not set against a file of rules or Codex memory; a
  Claude Code note that disagrees with it still is.
- Files of rules and Codex memory are compared by paragraph and list item. As one block, a long file matched any
  fact whose words it held somewhere: "conflicts" with its hundreds of numbers, and 12 of Anton's facts wrongly
  "already in memory", so never offered — expect a few honest questions about such facts once.
- A file saved with Windows line ends (CRLF) is split into paragraphs too: `~/.claude/CLAUDE.md` was read as one
  paragraph, and one secret word in it took the whole file out of the comparison.

## 0.8.3 — 2026-11-07

- The 0.8.2 warning about folder variables was false on Windows when the variable is set for the user account (as
  `CODEX_HOME` often is): Task Scheduler gives the task the account's variables, so it sees it. The warning now names
  only variables set in the terminal alone, or set for the account with another value.

Fixes from a Fable review of 0.8.0–0.8.2:

- The Windows task runs `pythonw.exe` when the interpreter has it (the uv tool's does): no console window opens at
  night. It runs while you are logged on; README no longer promises more.
- After the plugin's update to 0.8 without `dreamem install claude-code`, no night came and nothing said why: the
  `nightly run: nothing starts it on its own` line was only in `dreamem status`. `dreamem show`, where every review
  starts, prints it too.
- `--uninstall` on a computer without the task no longer fails: it says there is no daily task.
- The scheduler's answer is read in the console's OEM code page, so it is readable from an agent's shell too.
- On macOS and Linux the task counts only when launchd or systemd has it loaded, not when its file merely lies there.
- `install claude-code --time` no longer tells you to run `install schedule` again; `config time` says the task keeps
  the time it was made with.
- `claude plugin` taking longer than 120 s is reported as a failure, not a traceback.
- Texts from 0.7 that spoke of the plugin's hook asking for a time are gone.

## 0.8.2 — 2026-11-07

Fixes from a Codex review of 0.8.0–0.8.1; the daily task now runs the pass for Claude Code, so each could leave a
person without a night:

- An `&` in the path of the Python that runs the program broke the task's XML (and the macOS plist): no task was made.
  The path is escaped now.
- `dreamem status` counted a Codex or Antigravity summary hook as starting the pass, and a task switched off in Task
  Scheduler as running it. Now only the hook that runs the pass counts, and a disabled task does not.
- `dreamem install claude-code --dry-run --time 23:15` showed the task at the old time; it shows the time given.
- On macOS and Linux, `--uninstall` printed the files to install the task; it now says how to stop and remove it.
- The install warns when `DREAMEM_HOME`, `CLAUDE_CONFIG_DIR`, `CODEX_HOME`, `HOLOMEM_HOME` or `DREAMEM_GEMINI_DIR` is
  set in the terminal only: the task does not carry them.
- README: `--uninstall` removes the task and prints the plugin's removal; `--run` runs it.

## 0.8.1 — 2026-11-07

- `dreamem install claude-code --run` brings a plugin that is already installed up to date. `claude plugin install`
  does nothing when the plugin is there, so after updating the program the old plugin stayed — with the hooks 0.8.0
  took out. It now also runs `claude plugin marketplace update agent-dreaming` and
  `claude plugin update agent-dreaming@agent-dreaming` (both do nothing when there is nothing new).

## 0.8.0 — 2026-11-07

- **The Claude Code plugin has no hooks any more.** Since November 2026 the Anthropic plugin directory refuses hooks
  of any type from organizations that are not Verified (it refused 0.7.2 for its two session-start hooks), and that
  status cannot be asked for yet. The plugin is now the review skill alone.
- `dreamem install claude-code` sets up the daily task that runs the nightly pass for Claude Code (Task Scheduler on
  Windows; on macOS and Linux it prints the launchd or systemd files), asking for the time in a terminal;
  `--uninstall` removes the task and prints the plugin's removal (`--run` runs it). **Updating from 0.7 or older: run `dreamem install claude-code` once**
  — without it, nothing runs the pass on a computer where only Claude Code is used.
- A Claude Code session no longer starts with the "Dreaming …: N memory questions wait" line. Ask for the review, or
  look at `dreamem status`. Codex and Antigravity keep their hooks and the line.
- `dreamem status` says what starts the pass: `nightly run: daily task, Codex hooks, Antigravity hooks`, or that
  nothing does. The review skill reads that line when the last night is old and offers `dreamem install schedule`.

## 0.7.2 — 2026-11-05

- The plugin manifest holds only what Claude Code reads. The directory's listing fields (documentation, support and
  privacy links, the picture) are gone from it: Claude Code ignores them, the directory warned about each one, and
  the listing keeps what it took when the plugin was submitted. The directory still finds the picture in its usual
  place. The links stay in the README.

## 0.7.1 — 2026-11-05

- The skill's frontmatter was not valid YAML: the description quoted the line `Dreaming <date>: N memory questions
  wait`, and a colon followed by a space inside a plain YAML value is an error. Claude Code forgives it, so nothing
  showed locally, but strict readers do not: the plugin directory's scan could not read the skill cleanly and held
  every version for a manual review ("Couldn't confirm what the plugin runs or connects to"). The description now says
  the same without that colon; a test reads the frontmatter of both copies of the skill with a strict YAML parser.

## 0.7.0 — 2026-11-03

- Basic Memory as an optional read-only source: with `[providers.basic-memory] enabled = true, path = "..."` in
  `~/.dreaming/config.toml` the night reads the observations `- [category] text` of that local project, so a possible
  new fact already written there is not offered again. Secrets are screened out; an unreadable directory makes note
  coverage partial. No Basic Memory tools are called, nothing is edited, no cloud project is read.
- MCP `memory` server: a new question about two similar observations of the same entity (`external_duplicate`).
  **drop-copy** deletes the second exact observation after the agent finds both in `open_nodes`; **keep-both** keeps
  the pair from being asked again until either text changes. A pair you rejected is not asked again; observations of
  different entities are never paired, and the night warns when it stops comparing at its search budget.
- A text you give with **changed** or **wrong** is written as yours: `memory_change` and `memory_correct` carry
  `origin: said` (holographic-memory 0.10.0+). Before, a change was stored as the agent's own claim and a correction
  kept an agent's `inferred`, so the next night could ask "an agent stored this lately — is it right?" about what you
  had just said. holographic-memory 0.6–0.9 refuses the unknown argument: `dreamem decide` also prints `fallback`,
  the same call without `origin`, and the review makes it after such a refusal. Checked against a live
  holographic-memory 0.10.1 server: all 32 calls the review can print are taken.

## 0.6.3 — 2026-10-31

- The plugin directory's check blocked 0.6.2: it read the install command in the hook's hint
  (`uv tool install git+…`) as an unpinned package launcher. Without `dreamem` the hook now points the agent to the
  README's install steps instead; a test keeps package installs out of the hooks.

## 0.6.2 — 2026-10-31

- The plugin's session-start hooks no longer fail without the `dreamem` program (the directory installs the plugin
  alone, and a failing hook puts a "hook error" notice in front of the person at every session start). Without it the
  quick hook tells the agent the program is missing and how to install it; the background one does nothing. With it,
  both call `dreamem` as before. Tested by running the hooks' lines in bash and PowerShell 7, with and without the
  program; Windows PowerShell 5.1 cannot read them (README, Limits).

## 0.6.1 — 2026-10-31

- Ready for the Claude plugin directory: `plugin.json` names its icon (`icon`; a test checks the file is in the
  plugin). The review skill says what to do when the `dreamem` program is missing (the directory installs the plugin
  alone): the install command, and that it works only where the agent runs commands on the person's computer, not in
  the claude.ai chat or Cowork. README: a table of example requests and a section "When something does not work".
- The architecture diagram shows Antigravity and Gemini CLI sessions, the MCP `memory` server and subagents'
  memory; the package and marketplace descriptions name Antigravity.

## 0.6.0 — 2026-10-31

- Memory systems behind one seam (`dreamem/providers`): a system reads its store for the pass and says how an answer
  becomes calls of its own tools. holographic-memory stays the reference, its 33 calls byte for byte as before
  (`tests/fixtures/holomem-0.7.0-calls.json`, a test that fails on any change of an argument).
- Claude Code memory notes are answered into. A note nobody mentioned: keep / **outdated** (deletes it: a note has
  no history) / **changed**. New question `note_duplicate`: a note says what another note or a fact already says —
  drop-note / keep-both. A `conflict` with a Claude Code note also takes note-changed / note-outdated. The agent edits
  the note itself, after the new `dreamem verify Q` shows the file is byte for byte the one the person was shown;
  the commands only record. Codex memories are never edited.
- Subagents' memory is read (`~/.claude/agent-memory/*/`, a project's `.claude/agent-memory[-local]/*/`). A project's
  `autoMemoryDirectory` is named in `dreamem status`, not read (Claude Code honours it only in a trusted folder). A
  Codex memories folder in a shape we do not know makes the coverage partial instead of silently empty.
- The reference MCP `memory` server (`@modelcontextprotocol/server-memory` 2.0.1) as a memory system: its JSONL file,
  found by `MEMORY_FILE_PATH` in Claude Code's or Codex's MCP config or `[providers.mcp-memory] path`, read only.
  Each observation is a fact with a surrogate id (`ids.json`, digests); answers are `delete_observations` by the exact
  text and, for a change, `add_observations` then `delete_observations`; a new fact goes to the entity the agent
  names (`decide --entity`) or `entity` in the settings. "Still true?" waits for 60 days of its own first-sighting
  journal. The fixture and the tool schemas were taken from the server itself, run once on synthetic data.
- Antigravity and Gemini CLI sessions are read (only what the person typed: Antigravity's `<USER_REQUEST>`, Gemini
  CLI's text parts, not tool results); `~/.gemini/GEMINI.md` and a project's `GEMINI.md` count as already written.
  `dreamem install antigravity` puts the review skill in `~/.gemini/config/skills/dreaming` and two named hooks in
  `~/.gemini/config/hooks.json` (the line in Antigravity's shape; tonight's pass started detached), other hooks kept.
- A forgotten or deleted fact's text no longer stays in a question's `locator` (found by the MCP `memory` tests).
- Codex review of 0.6.0 before release (12 findings, all fixed; a test each, red without its fix): a fact holding a
  secret or an instruction is never paired with a note; `forget-sweep` finds a fact inside a `note_duplicate`; an
  observation deleted from the MCP file leaves the engine's own copies too (reject list, cooldowns, diary); a note's
  digest is of the very bytes shown; "changed" to the same text makes no call (it would delete the fact); a saved
  MCP observation is applied without a fact id and keeps no words; a deleted note's text leaves its question;
  Antigravity and Gemini CLI messages raise no candidate the review could not read again; `install antigravity`
  never touches a hook of our name that is not ours; a changed note gets its description too. The skill: a delete
  empties the note by exact replacement first; an MCP call is made only through a server using the file the night
  read.
- SECURITY.md said only `memory_merge` carried `expect`; every holographic-memory write has carried it since 0.4.1.
- `dreamem run --dry-run` keeps nothing, as it says: it reads the transcript position cache (`claude-lines.json`) but
  no longer rewrites it. Positions only, never words, but a preview should leave `~/.dreaming` as it found it.

## 0.5.0 — 2026-10-31

- Possible new facts. The pass picks up to 10 clauses (`max_candidates`, newest first) where the person says something about
  themselves or their people that memory does not hold — commands, questions, code and quotes left out — and the
  review agent judges each before showing anything (lasting, theirs, not in memory, worth asking), then asks about
  one at most: **save** (the fact the agent worded, `memory_add`) / no (a month) / never / not-a-fact /
  already-stored. Measured before release with the same filter and judging rules: 86 % of the judged facts real on a
  blind synthetic persona (38 of 82 facts found), 7 of 7 on a real home (about 1.6 a week).
- Pasted documents are not offered: a message with a file attached (`@"C:\…"`), one of 8 or more lines, a clause
  pasted word for word into 3 messages. On a real home this removed the briefs and specs that led the list; on two
  synthetic persons no real fact was lost.
- No word of the person is kept for it: a candidate is the session file and HMAC-SHA256 digests (a salt made per
  install, `~/.dreaming/salt`) of the message and the clause; `dreamem show` reads the clause again from the session
  file, prints it without saving it, and drops a candidate whose message changed or went. After a save only the new
  fact's id stays; a dry run makes no salt.
- The review no longer bars a memory call through a tool without an `expect` parameter (0.4.2): the call carries
  `expect`, holographic-memory 0.5.0+ checks it, an older one lets it through unchecked (README says to update). The
  gate stood in the way of `memory_add` too, which has no version to pin.
- Candidates take no place of the other questions (`max_questions` is theirs) and the session line counts them as
  one. `dreamem applied Q --fact-id N` records the new fact's id for a saved candidate.
- Codex review of 0.5.0, before release: a failed save's reason and a `--text` given with another answer no longer
  stay in the question file; a candidate gone after a failed save keeps no words and takes no answer; the person's
  `exclude_patterns` apply to candidates; an old Claude Code line (before `turnOrigin`) and a message dated a little
  after its file's mtime are found again; a broken `candidates.json` or reference no longer stops the pass or the
  review.

## 0.4.3 — 2026-10-31

- The pass no longer counts recurring themes of the person's messages: nothing asked about them and they were not
  kept, yet counting them took close to half of a pass. On a real home (2 500 messages, 36 facts) a pass with the
  transcript cache warm went from 16.5 s to 9.0 s; the questions are the same. The engine keeps the count behind a
  `themes` setting, on by default.

## 0.4.2 — 2026-10-31

- The review needs holographic-memory 0.5.0 or newer for its memory calls. 0.4.1 fell back to checking the version
  by hand "if the tool refuses `expect`" — but an older holographic-memory does not refuse it: it ignores the
  argument and writes unchecked, so the fallback never ran. Now the agent makes a call only through a tool that
  lists an `expect` parameter; without it the answer is recorded, the call is not made, and the person is asked to
  update holographic-memory. The manual version check is gone from the skill and `check.version` from `decide`.

## 0.4.1 — 2026-10-31

- Every memory call the review prints carries `expect` with the version the person was shown, not only a merge:
  holographic-memory now takes it on change, correct, end, forget and feedback too (its issue #2) and refuses a fact
  changed since, in the write's own transaction. With a store older than that the tool refuses the argument, and the
  skill falls back to checking the version right before the call, as before.
- The version is the fact's head, as holographic-memory checks `expect` against it (the newest version that is not
  a correction). A fact ended since (its head is `ended`) is no longer asked about: before, the night could ask
  "is it right?" about it with no version at all, and the answer's write went out unchecked.

## 0.4.0 — 2026-10-31

- A new kind of question from holographic-memory's outcome journal (0.4+, `experience = true`): a fact an agent
  reported an answer went wrong with — named by its correction, or offered in two answers that went wrong — for a
  stale version or a reason it did not narrow down. Asked once per report, only while the fact is still the version
  the answer saw; reports about the search or the answer itself raise nothing, a revised report raises nothing. The
  report is shown as the agent's, not the person's; a correction line holding a secret is not shown. Answers as for
  "still true?": keep / outdated / changed / wrong / forget.
- The pass reads Claude Code transcripts several times faster after the first night: `~/.dreaming/claude-lines.json`
  keeps where the lines that may be a person's start and end (positions and counts, never words), and a file is read
  again only where it grew. A file rewritten, shortened or changed before where the last pass stopped is read whole.
  Measured on 534 transcripts (4 GB): 14.4 s → 2.3 s.
- The reminder to trust the hooks in `/hooks` compares our hooks as Codex parses them, with their place: a header
  written with spaces or a comment no longer brings it (Codex review of 0.3.3), and hooks moved to another place by
  the reinstall now do.

## 0.3.3 — 2026-10-31

- `dreamem install codex` asks for the time only with a person at a console: on Windows the NUL device
  (`< /dev/null`) says `isatty()` and the question was printed with nobody to answer it.
- The reminder to trust the hooks in `/hooks` comes only when our hooks are new or rewritten, not when another
  change to the file (a Codex setting moved out of our block) left them as they were.

## 0.3.2 — 2026-10-31

- `dreamem install codex` keeps what Codex itself appended inside our block: Codex adds a new table at the end of
  its `config.toml`, before our end mark (`[tui] screen_reader_detection_done = true`, seen live), and a reinstall
  or `--uninstall` removed it with the block. Now only our two hook groups are replaced, byte for byte (their trust
  in `/hooks` holds); anything else between the marks is moved after the block and kept.
  Our hook tables are recognised with a trailing comment or spaces in their header too (Codex review of PR #4).

## 0.3.1 — 2026-10-31

- A session-start hook whose reader went away (the stdout pipe closed) ends quietly with exit 0 instead of a
  traceback and exit 120; the night's line it could not deliver is shown in the next session.

## 0.3.0 — 2026-10-31

- The time of the pass is the person's: `dream_time = "HH:MM"` (or `dreamem config time 23:00`) — the first session
  after that time runs it, not the first session of the calendar day; `any` keeps the old rule. Until a time is chosen,
  the session-start hook asks the agent to ask the person once (from the first session after install, once a day, on
  three days at most), and `dreamem install codex` asks in the terminal (or takes `--time 23:00`). `dreamem install
  schedule` uses the time. `dreamem status` shows it. `--dry-run` with `--time` previews the time and keeps nothing;
  the asking is recorded in its own `time-asked.json` before it is made, so a pass holding the lock cannot lift the
  once-a-day and three-day limits (Codex review of PR #2).

## 0.2.0 — 2026-10-30

The engine works on direct inputs. `dream.night()` takes the person's messages, the memory notes, the fact store's
path, the answers to the previous night and a state folder; the "shadow home" of 0.1.0 (a temporary agent home with a
message database and config files) is gone, and so are the parts of the engine that served its first host (config
reader, message database, scheduled jobs, cloud judge, per-chat stores, approval queue): 7 572 → about 5 300 lines.
The engine runs in process — a pass and the test suite are several times faster.

- Privacy: the person's messages are read in memory only — no temporary database, no evidence snippets or theme samples
  in the saved output; memory notes are not copied.
- One question about a fact a night (a fact offered twice is asked once; the other waits).
- PR #1 review: a fact changed by another session while the pass ran is not asked about with the new version under the
  old text; `forget-sweep` cleans the night's output by tombstone even when the fact never became a question; a
  question whose fact was forgotten no longer breaks `show`, the report or the sweep.
- Security review: `dreamem install codex` never overwrites or removes another skill named `dreaming`; the cleanup of a
  killed pass removes only its own `<name>.partial` files; transcripts are read line by line (a 250 MB transcript no
  longer sits in memory).
- The session-start line orders nights by when they were published (two passes in one second are two nights).
- Codex review (gpt-6.1-sol, 17 findings; 15 fixed with a test each, red before the fix):
  question ids carry their night (`Q3-7f2a`), so an answer never lands on a question of a newer night; a fact's text is
  compared whole (by fingerprint) with the version a question carries; `reject` refuses a fact changed since it was
  shown; the lock is an OS file lock (no stale takeover, no age limit on a live holder); a note's name is screened like
  its text; only decided questions rest — marks of held-back items and of a night that died before it was published
  are dropped; `undo` lifts a rejection or a "not duplicates" too; a quarantined instruction keeps no preview; an
  answer's `--text` with a secret is refused; `forget-sweep` removes the recorded tool answer too; unmarked SDK lines
  stay unknown unless an older Claude Code version is proven; the hook prints exactly one JSON document; Codex rollouts
  are streamed, compressed ones too; a state or settings file in a foreign encoding no longer stops the pass; themes
  (words of messages) are no longer kept. Not fixable here: version pinning of writes other than merge
  (holographic-memory#2), and SQLite creating `-wal`/`-shm` side files when reading a WAL database (documented).

## 0.1.0 — 2026-10-30

First version: the read-only pass over Claude Code transcripts, Codex rollouts (plain and zstd), auto-memory notes
and holographic-memory; the question protocol (show / decide / applied / failed / undo) with per-question cooldowns;
session-start hooks for both CLIs; the review skill (`/agent-dreaming:dream`, `$dreaming`); `dreamem install codex`,
`install schedule`; the Claude Code plugin and marketplace.
