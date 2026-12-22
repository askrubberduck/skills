---
name: duck-race
description: Put two different model families on the same problem and let executed evidence pick the result. Use when the user says "race it", "duck race", or "ping-pong", wants two models tackling one problem, a task has several plausible implementations worth comparing, generated tests keep passing without catching real defects, single-attempt builds of similar work kept failing review, or a review-fix loop keeps faulting the fixes instead of the original change.
---

# Duck Race

Two model families work the same problem. Executed evidence decides what survives, never prose
taste or a vote.

Load a linked skill before you follow its named part, within existing authority.

**Race** answers *which implementation*: both families attempt it independently, in parallel;
the doer compares the diffs. **Rally** answers *which edge cases*: the families alternate. One
writes a failing test, and the other satisfies it.

`$SP` is the scratch directory that [dispatch mechanics](../duck-review/references/dispatch.md)
defines.

## Freeze (both modes)

1. Write the problem to `$SP/problem.md`: task, acceptance criteria and exact base commit SHA.
   Record its hash. Every participant receives the same bytes. A clarification that
   reaches only one participant voids the run. Resolve mid-run ambiguity in writing in that file.
2. Name the participants and families first. The doer (this session's family) is one. The rival must
   be a **proven different family** from `[models].race` in `~/.askrubberduck/config.toml` or the
   owner's setup. `$RIVAL_MODEL` is the first pin in that list outside the doer's family.
   `$DISPATCH` is the path that [dispatch mechanics](../duck-review/references/dispatch.md) resolve,
   typed out in every command, run as `python3 "$DISPATCH"`. Before you spend a round, prove the
   rival's family and pin with dispatch mechanics' identity checks. `$DISPATCH` refuses agy and
   Claude pins for `--workdir`. Outside duckdock, only a codex-transport pin in `[models].race` can
   run. A list without one is a missing participant.
3. As dispatch mechanics requires, confirm that the owner authorized the transfer of this
   repository to the rival's vendor. An outage (dispatch mechanics defines it) is not a forfeit.
   Unless dispatch mechanics rules out a retry:
   1. Reset the rival's worktree and index. In a race, run
      `git -C "$WT_RIVAL" reset --hard "$BASE_SHA" && git -C "$WT_RIVAL" clean -fd`. In a rally,
      run the same on `"$WT"` to its last commit.
   2. Re-dispatch once in the same `--round` with `--id "$GATE-r$N-race-retry"`
      (`"$GATE-r$N-rally-retry"` in a rally).

   The brief travels as `--prompt`. **Name a diff or corpus by absolute path. Name the files to
   change by path relative to the participant's worktree. Paste nothing in.** `problem.md` and every
   `turn.md` end with `End your answer with the line: VERDICT: DIFF`. An answer without that line is
   an outage.

## In duckdock

When dispatch mechanics choose duckdock subchats, the rival is a subchat and the `$DISPATCH` blocks
below do not run. The rules here replace the shared worktree, the stateless rival and the handover
by `$SP` paths. Everything else in both modes holds.

- **Start.** `session_start` with the rival's pin, `write: true` and `alone: true`. duckdock gives
  the rival its own worktree. Therefore any family can be the rival. That worktree starts from the
  project's base, not from your commit. The first prompt tells the rival to run
  `git reset --hard <base SHA>` first, then commit its work, not push, and name the commit SHA. If
  the human's settings allow no write, name that setting and report the missing rival.
- **Handover.** The prompt holds the exact text of `problem.md`. A prompt takes at most 16,384
  characters. The rival may be refused files outside its worktree. Paste only the excerpt it needs,
  and keep the full output in `$SP` for the receipt. Pass larger material as a commit.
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

## Race mode

Give each racer its own worktree at the repo root, from the same base SHA.
Launch the block below as one background call with every name set inside it, because each call is
a fresh shell. Work on the doer's attempt meanwhile. `$GATE` names the run.
`$N` counts from 1. `$TRUST` is 1 for trust-touching work, else 0:

```bash
: "${DISPATCH:?}" "${GATE:?}" "${N:?}" "${TRUST:?}" "${RIVAL_MODEL:?}" "${SP:?}" "${WT_RIVAL:?}" \
  "${BASE_SHA:?}"
python3 "$DISPATCH" --gate "$GATE" --round "$N" --stage race --setup race --trust "$TRUST" \
  --pin "$RIVAL_MODEL" \
  --prompt "$SP/problem.md" --out "$SP/rival-r$N.out" --workdir "$WT_RIVAL" \
  --diff-base "$BASE_SHA" --diff-out "$SP/rival-r$N.diff"
```

`rival-r$N.diff` is the rival's change only after the call returned 0. Dispatch mechanics gives the
other exit codes. An outage takes the retry above. Do not retry a refusal unchanged: fix the cause
that its message names. **The doer finishes its own attempt before it reads `rival-r$N.out` or
`rival-r$N.diff`**; a peek is the void condition.

### Adjudicate

1. In each candidate's own worktree, run the shared outcome checks and that candidate's relevant
   tests. Where possible, derive the shared oracle from the frozen requirements, independent of the
   implementations. A pass on its own tests proves nothing comparative.
2. Compare the diffs, and record relevant divergent assumptions even when both pass. Different
   permitted outputs are not defects.
3. Pick the winner on the evidence. Keep it whole unless combined parts improve the required
   behavior or shape. If you combine, **rerun the common outcome checks and relevant suites on the
   assembled result**. Resolve divergences against permitted behavior, including order and
   tolerances, never by vote.
4. The race needs at least two finished attempts.

## Rally mode

Use one shared worktree and sequential turns. The rival keeps no state between turns: every
dispatch replays the context (problem path, current diff path, relevant file paths) **by file**.
`$SP/turn.md` states this turn's role, the problem path and the current state.

```bash
: "${DISPATCH:?}" "${GATE:?}" "${N:?}" "${TRUST:?}" "${RIVAL_MODEL:?}" "${SP:?}" "${WT:?}"
python3 "$DISPATCH" --gate "$GATE" --round "$N" --stage rally --setup rally --trust "$TRUST" \
  --pin "$RIVAL_MODEL" \
  --prompt "$SP/turn.md" --out "$SP/rival-t$N.out" --workdir "$WT"
```

`$N` is the turn number. Read the turn's output only after the script exits.

A rally is one red-green pair. The serve alternates each rally.

1. **Serve (test):** Write ONE failing test against the frozen outcome contract, not only the
   existing implementation. The handoff requires proven red: the test run's output, saved under
   `$SP` and named by path. The test must fail for the intended reason, not an import error. Reject
   and re-serve a serve without a runnable red proof; it still counts against the turn cap.
2. **Return (implement):** Write the minimum that turns the suite green. The handoff requires
   proven green: the full suite output, saved under `$SP` and named by path. **Do not edit any
   test in the same turn**; an edit to the served test is the void condition. A test that the
   returner believes wrong goes back to the server with a written objection. Commit each
   red serve and each green return in `$WT`, so that a retry resets to a commit and keeps the
   served test.
3. Hash the suite's test files at handoff and again at green. Unequal hashes are the returner's void
   condition, caught after the fact.

A void ends the run. The last green before it stands. A re-run starts a new turn count.

Stop when any of these holds:

- Every acceptance criterion has a passing test.
- The turn ceiling `[bounds].rally_turns`, which `dispatch.py` enforces outside duckdock, is
  reached. Every serve, return, rejected serve and objection counts as one turn.
- Both sides serve a no-new-test-ideas pass back to back.

Then run and record the full suite once more. The last green is the candidate's evidence.

**Rally at class level.** If the serves would be instances of one defect class, serve the table.
That is one test that drives every surface position with the class's catalogue, on every
implementation. The return closes the class.

## Contract (both modes)

- Attempts and turns are scratch commits in the racers' own worktrees (a rally's `$WT`), never on
  the candidate branch. Never push them. Apply the result to the candidate as a diff, and commit it
  there only if the owner authorized a commit.
- If an outage survives one re-dispatch, only one family remains. Say so; the work is no longer
  different-family.
- Write the receipt to `race-rN.md` in the durable records home that
  [`duck-proof`](../duck-proof/SKILL.md) resolves, never to the scratchpad or a commit on the
  candidate branch. The receipt holds:
  - the problem hash, base SHA and mode;
  - participant identities with pinned model ids (a subchat's fields as dispatch mechanics list
    them);
  - both diffs in full, not as a `$SP` path;
  - test output and environment per candidate **and for the merged or final candidate**;
  - the divergence findings, or the rally's red and green proofs and objections;
  - the decision with its evidence.
- Never commit raw CLI stdout. Keep it in `$SP`.
- **Adjudication is synthesis, not approval.** The tested candidate enters the normal pipeline
  ([`duck-proof`](../duck-proof/SKILL.md), then [`duck-review`](../duck-review/SKILL.md)).

## Common mistakes

- A race on a problem statement that names an implementation approach: it compares two copies of one
  assumption.
