# Run a participant from another family

`duck-review`'s dispatch rules come first: authority to send the repository, identity, isolation,
the brief, outages and malformed results. This page says how a seat runs on this machine. `$SP` is
the scratch directory those rules define.

## Choose the transport

In a duckdock chat, every participant from outside this session runs as a duckdock subchat: each
family, each stage, any number of seats. You are in one when the host offers any tool of the
`duckdock` MCP server, also as a deferred tool. Everywhere else, use `$DISPATCH` ([Run the
reviewers](#run-the-reviewers)). Never mix the two in one gate.

Some duckdock chats have no `session_start`: a factory line's chat, for example. A subchat has it,
but duckdock refuses its call. There, report each participant as missing and return to the caller.
Do not use `$DISPATCH`.

1. Read `session_options`: the agents and models you may start, the subchat limit, the budget and
   the write right.
2. Take the pins from `~/.askrubberduck/config.toml` as below. A pin is `family:model:effort`. The
   family names the agent: `openai` is `codex`, `google` is `antigravity`, `anthropic` is `claude`.
   Pass the model and the effort apart: split a Google pin such as `gemini-4-neon-high` into
   `gemini-4-neon` and `high`. A configured `[effort]` value for the work then replaces the pin's
   effort. The agent must be on, and the `Allowed` line must permit the pin. The model list is a
   menu, not a limit: it can show `opus` for a full Claude id, or be empty. Pass the exact pin
   anyway. If the agent rejects the model, the pin is dead. Never substitute another model or an
   alias.
3. Start each seat with one `session_start`: `agent`, `model`, `effort` and the brief as `prompt`.
   Start independent seats together, up to the subchat limit. Leave `task`, `history` and `as`
   unset: the pin picks the model, and the seat must not see this chat. Set `alone: true` for every
   seat, a rival too. The feed and other chats can hold another seat's conclusions, and some agents
   ignore a brief that forbids them. If `session_start` has no `alone`, start no seat and report
   that duckdock needs an update. Leave `write` unset, except for a race or rally rival.
4. A reading seat shares your worktree. It may have no shell, and it may be refused any file outside
   that worktree. Before you start the seats, put everything they need into one untracked directory
   there. That is the captured diff, receipts, plans, and the files of a candidate that is not
   `HEAD` of this worktree. Then record `HEAD`, `git status` and a hash of `git diff HEAD`. Name the
   directory and both SHAs in the brief. Remove it after the comparison in step 5. Change nothing
   else in the worktree until then.
5. Get the answer with `session_wait` when that tool exists. Otherwise end your turn: the answer
   comes as a message. Never poll `session_read`. The seat still runs if your message waits for the
   human to deliver it, the wait times out, or the seat waits for the human's approval. In these
   cases, end your turn and wait for its message. A message cuts a long answer at 16,384 characters;
   one `session_read` then gives the whole. Check the result line by
   `duck-review`'s rules and keep the
   answer in the work record. Then free the place with `session_stop`. A race or rally rival stays
   as [the race page](race.md) says. After the last answer, compare the state you
   recorded in step 4, and report any change.
6. Give each disposition, each later round and each retry a new subchat. `session_send` would keep
   the earlier context; only a rally uses it.

A refusal by duckdock (agent off, model not allowed, subchat limit, budget, no write right) is the
human's setting, not an outage. Name the setting and report the missing participant. Never reach
that participant through `$DISPATCH` instead. `duck-review`'s outage and malformed-result rules
apply to a subchat as to any seat. A probe that waits for a vendor to answer again is a subchat too,
never the bare CLI: set one wakeup per probe.

A subchat loads the agent's normal setup, such as its `AGENTS.md` and skills; a `$DISPATCH` seat
does not. The brief's ban on reviewers of its own covers those skills. State that limit in the
report.

duckdock writes no row in `dispatches.tsv` and knows no round bound. Count the rounds yourself from
the records home, not from memory. A stage that writes no report notes each round in the work record
before it starts the seats. Stop at the bound in `[bounds]` unless the owner extends it. A
disposition carries the round number of its review and adds none. Before a third or later review or
disposition round, write the loop diagnosis in the work record; without it, start no seat. For each
seat, the report names the chat id, agent, model, effort, stage, round, candidate SHA, and verdict
or outage. It also gives each loop diagnosis.

## Run the reviewers

Outside duckdock, run each seat in the background with `python3 "$DISPATCH"`. `$DISPATCH` is an
absolute path, whatever the working directory. Take the first one that exists:

1. `[dispatch].script` in `~/.askrubberduck/config.toml`.
2. `../../scripts/dispatch.py`, resolved from the real path of `duck-setup`'s directory, after
   symlinks. A GitHub install or a linked clone has it.

If neither exists, no seat runs. Report each missing participant and name both sources. The script's
`--help` lists the flags. Get the seat's exit from the host's completion notice. If no notice
reaches you, wait on the exit in one bounded call, repeated as needed. This happens in a subagent or
a `claude -p` turn whose end kills a background seat (`error: interrupted`). Use a condition
monitor, or an until-loop inside the tool's time limit. Never `sleep`, then read the output file;
Claude Code refuses that call.

Take the pinned ids from `~/.askrubberduck/config.toml`, never from memory; a `[repo."<origin>"]`
table there overrides any key for that origin. The keys are `[models].review` (a review or a
disposition), `[models].race` and `[models].plan`. Each defaults to `[families].reviewers`
(default empty: the owner's setup names them).

```bash
python3 "$DISPATCH" --gate "$GATE" --round "$N" --stage review --setup independent --trust 0 --pin "$MODEL" \
  --prompt "$SP/codex/prompt.md" --out "$SP/codex/r$N.out" --add-dir "$SP/material" \
  --candidate "$CHECKOUT"
```

The script picks the vendor's CLI by the pin's family, isolates the seat, and stops it after
`[bounds].dispatch_timeout` (default 45m). The seat runs in the `--out` file's directory unless
`--workdir` names a worktree, so give each seat its own. It refuses:

- a round past the bound in `[bounds]`, unless `--extended` carries the owner's words;
- a third or later review or disposition round, unless `--diagnosis` carries the loop diagnosis.

Exit codes: 0 a verdict, 1 an outage with its cause, 2 a refusal, 3 the seat changed the
`--candidate` checkout. A race rival adds `--diff-base <sha> --diff-out <path>`: after a verdict,
the script writes the whole `--workdir` diff against that base. An outage writes no diff, and an
empty diff is an outage, because a race rival's answer is a change.

Each family has its limits:

- **Codex** runs commands. It loads none of the owner's AGENTS.md, config, plugins, memories or MCP
  servers. A review seat gets a fresh `HOME`, so tools under the owner's home do not run there.
  Codex is the only transport for a race or rally rival, through `--workdir`. A rival keeps the
  owner's skills and toolchains.
- **agy** reads only its `--add-dir` folders and runs commands in a sandbox without network. A seat
  ends with no answer if it writes with a tool, reads elsewhere, fetches a web page or asks to leave
  the sandbox. Its brief must ask for reading, not changing, name files under an `--add-dir` folder,
  and name no URL.
- **Claude** has read-only file tools, no shell and no MCP servers. Admin-managed settings still
  apply, including managed hooks. Inspect them before you claim a shell-free seat.

`--prompt` takes the path of a UTF-8 brief. The brief names the diff, corpus or files
**by absolute path** for the reviewer to open. Never paste that material into the command.

Sanity-check a new invocation form with the prompt `Reply with exactly: OK` through the bare CLI,
not `$DISPATCH`, which records that answer as an outage. These traps give plausible reviews at exit
0:

- An unpinned invocation can silently use the wrong model family. Prove a new pin with
  `duck-review`'s identity checks.
- The prompt must be an **argument**, as the script passes it. agy's `--print "<text>"` can drop it.
  A prompt on **stdin** is discarded; the reviewer answers with a greeting at exit 0. `codex exec`
  reads a stdin prompt, but appends piped stdin to an argument prompt.

## Wait out an outage

A `capacity` outage (overload, a bare rate limit) clears in minutes, so the one retry applies. A
`credits` or `quota` outage is the account's, and an immediate retry only adds a row. Send that
family no further seat until it answers again. To wait:

- at a stated reset time, set one wakeup then;
- otherwise, run a background probe: the bare CLI with `Reply with exactly: OK` every 15 minutes,
  within a budget the report names.

On `OK`, recheck each paused candidate's SHA and dispatch its seats. A family with a `credits` or
`quota` outage among its last twenty ledger dispatches runs one seat at a time. The next outage then
loses one review, not a batch. A `model rejected` outage is a dead pin: do not retry. Report the
missing participant, name the config file that holds the pin, and never substitute another model.

## Read the result

The script applies `duck-review`'s result-line rules; in duckdock, you do.

`$DISPATCH` writes one row per attempt in `~/.askrubberduck/dispatches.tsv` and finalizes it when
the seat ends. The file's first line names the columns. If dispatch is killed, its watchdog stops
the seat and finalizes the row with outage `-`. A row that stays `pending` means the ledger is
locked or SIGKILL ended the watchdog. A seat process that left its process group (`setsid`) can
still run.
