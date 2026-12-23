# Run a rival

`duck-race` owns the method. This page runs its rival on this machine. `$SP` is the scratch
directory and `$DISPATCH` the script that [dispatch](dispatch.md) resolves. Type its path out in
every command.

`$RIVAL_MODEL` is the first pin in `[models].race` outside the doer's family. `$DISPATCH` refuses
agy and Claude pins for `--workdir`. Outside duckdock, only a codex-transport pin in `[models].race`
can run. A list without one is a missing participant.

The brief travels as `--prompt`. It names a diff or corpus by absolute path, and the files to change
by path relative to the participant's worktree.

## In duckdock

When [the transport choice](dispatch.md#choose-the-transport) is duckdock, the rival is a subchat
and the `$DISPATCH` blocks below do not run. The rules here replace the shared worktree, the
stateless rival and the handover by `$SP` paths. Everything else in both modes holds.

- **Start.** `session_start` with the rival's pin, `write: true` and `alone: true`. duckdock gives
  the rival its own worktree. Therefore any family can be the rival. That worktree starts from the
  project's base, not from your commit. The first prompt tells the rival to run
  `git reset --hard <base SHA>` first, then commit its work, not push, and name the commit SHA. If
  the human's settings allow no write, name that setting and report the missing rival.
- **Handover.** The prompt holds the exact text of `problem.md`. A prompt takes at most 16,384
  characters. The rival may be refused files outside its worktree. So this transport lifts the ban on
  pasted material: paste only the excerpt it needs, and keep the full output in `$SP` for the
  receipt. Pass larger material as a commit.
- **Race.** `git diff <base SHA> <rival SHA>` is the rival's diff; an empty one is an outage. Finish
  and commit your own attempt before you call `session_wait` or end your turn: either one can show
  you the rival's answer. Before you stop the rival, check its commit out in a worktree of yours
  with `git worktree add --detach "$WT_RIVAL" <rival SHA>`, and adjudicate there.
- **Rally.** One rival subchat plays all its turns. `session_start` gives it the first turn and
  `session_send` each later one. Take its last accepted commit with `git merge --ff-only <SHA>`
  before `session_stop` ends it. Each side commits its turn and names the SHA. The other side runs
  `git merge --ff-only <SHA>` in its own worktree before it plays. After a rejected serve, each side
  whose worktree holds the rejected commit runs `git reset --hard <last accepted SHA>` before the
  next turn. After a void, both sides reset to the last green. Count the turns yourself against
  `[bounds].rally_turns`.
- **Retry.** End the failed subchat with `session_stop`, then start a new one. It resets to the base
  SHA, or to the rally's last accepted commit.

## Race by script

Launch the block below as one background call with every name set inside it, because each call is a
fresh shell. `$GATE` names the run. `$N` counts from 1. `$TRUST` is 1 for trust-touching work,
else 0. The problem is `$SP/problem.md`:

```bash
: "${DISPATCH:?}" "${GATE:?}" "${N:?}" "${TRUST:?}" "${RIVAL_MODEL:?}" "${SP:?}" "${WT_RIVAL:?}" \
  "${BASE_SHA:?}"
python3 "$DISPATCH" --gate "$GATE" --round "$N" --stage race --setup race --trust "$TRUST" \
  --pin "$RIVAL_MODEL" \
  --prompt "$SP/problem.md" --out "$SP/rival-r$N.out" --workdir "$WT_RIVAL" \
  --diff-base "$BASE_SHA" --diff-out "$SP/rival-r$N.diff"
```

`rival-r$N.diff` is the rival's change only after the call returned 0. [Dispatch](dispatch.md) gives
the other exit codes. Do not retry a refusal unchanged: fix the cause that its message names. The
doer finishes its own attempt before it reads `rival-r$N.out` or `rival-r$N.diff`.

## Rally by script

`$N` is the turn number, and `$SP/turn.md` is the turn's brief:

```bash
: "${DISPATCH:?}" "${GATE:?}" "${N:?}" "${TRUST:?}" "${RIVAL_MODEL:?}" "${SP:?}" "${WT:?}"
python3 "$DISPATCH" --gate "$GATE" --round "$N" --stage rally --setup rally --trust "$TRUST" \
  --pin "$RIVAL_MODEL" \
  --prompt "$SP/turn.md" --out "$SP/rival-t$N.out" --workdir "$WT"
```

Read the turn's output only after the script exits. It enforces `[bounds].rally_turns`.

## Retry after an outage

1. Reset the rival's worktree and index. In a race, run
   `git -C "$WT_RIVAL" reset --hard "$BASE_SHA" && git -C "$WT_RIVAL" clean -fd`. In a rally, run
   the same on `"$WT"` to its last commit.
2. Re-dispatch once in the same `--round` with `--id "$GATE-r$N-race-retry"`
   (`"$GATE-r$N-rally-retry"` in a rally).
