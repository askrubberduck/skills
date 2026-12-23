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

[Dispatch mechanics](../duck-review/references/dispatch.md) defines the scratch directory, an outage
and the identity checks. If the host lists a `duck-setup` skill, load it before the freeze: it gives
the commands that run a rival on this machine. Its rules replace the shared worktree, the
stateless rival and the handover by path below where its transport differs.

If the host does not list it, and no tool of this session itself runs another model family, the
rival is missing: say so and stop. Never search the disk for a script or write a vendor command line
of your own.

## Freeze (both modes)

1. Write the problem to `problem.md` in the scratch directory: task, acceptance criteria and exact
   base commit SHA. Record its hash. Every participant receives the same bytes. A clarification that
   reaches only one participant voids the run. Resolve mid-run ambiguity in writing in that file.
2. Name the participants and families first. The doer (this session's family) is one. The rival must
   be a **proven different family** from `[models].race` in the
   owner's setup (default: its reviewer list). Before you spend a
   round, prove the rival's family and pin with the identity checks. No such rival is a missing
   participant: say so and stop.
3. Confirm that the owner authorized the transfer of this repository to the rival's vendor. An
   outage is not a forfeit. Unless dispatch mechanics rules out a retry, reset the rival's worktree
   and index to the base commit (in a rally, to the last commit), then re-dispatch once.

   **Name a diff or corpus by absolute path. Name the files to change by path relative to the
   participant's worktree. Paste nothing in.** `problem.md` and every `turn.md` end with
   `End your answer with the line: VERDICT: DIFF`. An answer without that line is an outage.

## Race mode

Give each racer its own worktree at the repo root, from the same base SHA. Start the rival in the
background, and work on the doer's attempt meanwhile. The rival's change is the whole diff of its
worktree against the base; an empty diff is an outage. **The doer finishes its own attempt before it
reads the rival's answer or diff**; a peek is the void condition.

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
`turn.md` states this turn's role, the problem path and the current state.

A rally is one red-green pair. The serve alternates each rally.

1. **Serve (test):** Write ONE failing test against the frozen outcome contract, not only the
   existing implementation. The handoff requires proven red: the test run's output, saved in the
   scratch directory and named by path. The test must fail for the intended reason, not an import
   error. Reject and re-serve a serve without a runnable red proof; it still counts against the turn
   cap.
2. **Return (implement):** Write the minimum that turns the suite green. The handoff requires proven
   green: the full suite output, saved in the scratch directory and named by path. **Do not edit any
   test in the same turn**; an edit to the served test is the void condition. A test that the
   returner believes wrong goes back to the server with a written objection. Commit each red serve
   and each green return in the shared worktree, so that a retry resets to a commit and keeps the
   served test.
3. Hash the suite's test files at handoff and again at green. Unequal hashes are the returner's void
   condition, caught after the fact.

A void ends the run. The last green before it stands. A re-run starts a new turn count.

Stop when any of these holds:

- Every acceptance criterion has a passing test.
- The turn ceiling `[bounds].rally_turns` (default 10) is reached. Every serve, return, rejected
  serve and objection counts as one turn.
- Both sides serve a no-new-test-ideas pass back to back.

Then run and record the full suite once more. The last green is the candidate's evidence.

**Rally at class level.** If the serves would be instances of one defect class, serve the table.
That is one test that drives every surface position with the class's catalogue, on every
implementation. The return closes the class.

## Contract (both modes)

- Attempts and turns are scratch commits in the racers' own worktrees (a rally's shared one), never
  on the candidate branch. Never push them. Apply the result to the candidate as a diff, and commit
  it there only if the owner authorized a commit.
- If an outage survives one re-dispatch, only one family remains. Say so; the work is no longer
  different-family.
- Write the receipt to `race-rN.md` in the durable records home that
  [`duck-proof`](../duck-proof/SKILL.md) resolves, never to the scratchpad or a commit on the
  candidate branch. The receipt holds:
  - the problem hash, base SHA and mode;
  - participant identities with pinned model ids (and the fields `duck-setup` lists, when it is available);
  - both diffs in full, not as a scratch path;
  - test output and environment per candidate **and for the merged or final candidate**;
  - the divergence findings, or the rally's red and green proofs and objections;
  - the decision with its evidence.
- Never commit raw CLI stdout. Keep it in the scratch directory.
- **Adjudication is synthesis, not approval.** The tested candidate enters the normal pipeline
  ([`duck-proof`](../duck-proof/SKILL.md), then [`duck-review`](../duck-review/SKILL.md)).

## Common mistakes

- A race on a problem statement that names an implementation approach: it compares two copies of one
  assumption.
