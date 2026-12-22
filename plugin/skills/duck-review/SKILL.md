---
name: duck-review
description: Review work from multiple angles or deliver an independent judgment. Use for designs, plans, documents, code, local changes, completed work or PRs; findings-only reviews; an independent or decorrelated second opinion; a release gate; or to answer a review you received, saying which comments still apply to what you pushed since and drafting the replies. Findings-only review stays in-session; independent and release reviews use cross-model scrutiny and return APPROVE, REJECT, or NOTE. It does not fix, repeat, or land.
---

# Duck Review

Review the specified work at its current stage. Test a design's assumptions without demanding an
implementation. Judge completed work against observable results. The doer validates the candidate
first; a reviewer does not replace the doer's attempts to break it.

Load a linked skill before you follow its named part, within existing authority.

**One invocation, one pass.** Never edit the candidate, create its prerequisite evidence, repeat
until reviewers approve, or land it. The caller owns repairs, owner decisions and the next
authorized action.

## Findings or independent judgment

An explicit independent, cross-model, decorrelated or release-gate review uses the workflow below
and needs a participant outside the doer's family. A findings-only, analysis-only or "multiple
angles" request, or an answer to a received review, uses this in-session path. If no scope is given,
`[review].default` in `~/.askrubberduck/config.toml` decides (default `findings`).
[`duck-run`](../duck-run/SKILL.md) and [`duck-land`](../duck-land/SKILL.md) name the release-gate
path when they call it. A findings pass never satisfies a required gate.

Resolve the target, base, constraints and prior dispositions as in preparation steps 1–2, and for a
re-review step 5. Use distinct lenses. A participant from another family runs through
[dispatch](references/dispatch.md) like a gate reviewer. Where the dispatch script runs it, pass
`--setup independent` and one `--gate` id for the whole findings pass, such as
`findings-<PR or branch>`. Never reuse a release gate's id.

Adjudicate findings against the current target with the criteria below. Answer why a value, guard or
construction in the history exists with [`duck-why`](../duck-why/SKILL.md)'s decision trace, not a
guess. Return one consolidated list with stable IDs, severity, evidence, proposed fixes and coverage
limits. Issue no gate verdict. Write a receipt only when policy or a downstream handoff requires
one. Report in-session. Posting comments, submitting a GitHub review, resolving threads, commit and
publication each need their own existing authorization. Then return to the caller; a later selection
authorizes the caller's scoped local fixes, not another review or approval round.

## Answer a received review

If the user is the author of reviewed work, judge each thread against the current candidate, not the
revision the reviewer saw. Give each thread one disposition with evidence: still valid, already
fixed, disagree, out of scope, or a challenge to the approach. A thread that questions the
mechanism, not a line, gets no patch: before any edit, apply [`duck-shape`](../duck-shape/SKILL.md)
to the problem and propose a shape. Draft one reply per thread, as short as its disposition allows,
in the reply format the user requests. "Resolve all" covers resolving only, and only threads already
fixed; list the rest, which stay open.

## Prepare the review

1. Resolve the exact target, its version and the requested judgment:
   - for a code release, the last released tag through the candidate;
   - for a PR, its own base;
   - for a design, plan or document, the supplied revision or snapshot, which needs no PR, commit or
     Git base.

   You may review a dirty worktree captured as [`duck-split`](../duck-split/SKILL.md) describes (a
   ref, not a stash); a later landing needs an authorized exact commit. Review a change with what
   depends on it: callers, config and tests for code; citing sections and consumers for a document.
   A finding outside the change is in scope; report what you read beyond it. Reading only the change
   is a coverage limit to state, never the default.
2. Use the caller's recorded outcome, constraints and acceptance baseline across rounds. For a
   standalone review, set that baseline and the effort bound once; the default bound is the setup's
   budget in [challenge selection](references/challenge.md). Name the coordinating caller who owns
   convergence, prior findings and the remaining round bound. [`duck-run`](../duck-run/SKILL.md)
   defines the default loop contract: stable cause IDs, reopening, blocker versus proposal. If new
   evidence refutes the goal or criteria, return the contradiction; never rewrite acceptance
   criteria to pass or fail the candidate.
3. Select the required participants and the effort bound with [challenge
   selection](references/challenge.md). Record the selected set before dispatch.
4. Check the caller's evidence under [`duck-proof`](../duck-proof/SKILL.md)'s durable-home rules. A
   release gate needs a proof receipt tied to the final candidate. Packet-sized or trust-touching
   work also needs the settled [`duck-plan`](../duck-plan/SKILL.md) record with its actual challenge
   and any required independent input. Trust-touching work needs
   [`duck-break`](../duck-break/SKILL.md) evidence for the changed surface. Include a rally receipt
   when one ran. If the task or policy required a rally that did not run, record the reason and its
   effect on readiness. A shared work record with explicit proof, plan and break sections equals
   separate receipts.
5. Spot-check cited commands or artifacts. File presence is not evidence, and a repair invalidates
   the relevant earlier checks. For a re-review:
   - name the previous reviewed revision and the current target;
   - inspect the new delta and affected contracts or paths;
   - reopen affected findings;
   - reuse only evidence whose assumptions still hold;
   - report which causes closed, stayed open or reopened.

   If the previous target is unavailable or changed contracts invalidate wider evidence, name the
   gap and broaden the review. Missing material evidence bars gate approval; a standalone opinion
   may still report what it can establish.
6. Never dispatch beyond the caller's recorded bound without the owner's recorded extension. The
   script refuses such a round; in duckdock you keep the count. Never dispatch an unchanged
   candidate just for a friendlier verdict. In both cases, return the unresolved status and evidence
   without approval. A third or later round requires the caller's recorded loop diagnosis, which the
   script takes as `--diagnosis`. Judge progress by unresolved causes, not wording or finding
   counts.

Use [dispatch mechanics](references/dispatch.md) for identity, isolation, export authority and
transport checks. Pass review material by absolute path with source access. The brief carries
requirements and receipts as claims to attack, never a coverage map. Reviewers seek a credible
counterexample and a simpler valid path, substantiate their findings, and accept a claim that
survives.

## Reviewer result contract

Each reviewer must open with the line `VERDICT: APPROVE | REJECT | NOTE` and rank findings
`BLOCKER | SHOULD | NOTE`. A reviewer's `APPROVE` claims no release-blocking defect; its `REJECT`
claims at least one. Its `NOTE` is not `APPROVE-W-CONDITIONS` nor an outage. They are inputs to the
superreview, not votes. [Dispatch mechanics](references/dispatch.md) defines malformed results.

## Adjudicate the claims

Before adjudication, read relevant project constraints and `defect-classes.md`. Find its home with
[`duck-proof`](../duck-proof/SKILL.md), section "Evidence and handoff". Check applicable classes
against the candidate; `defect-classes.md` supplies counterexamples, not a finding quota. An absent
`defect-classes.md` does not block a narrow review; state the coverage limit.

Inspect the current target for each finding. In the report, classify it as a substantiated
`BLOCKER`, retained `SHOULD`, retained `NOTE`, or dismissed with a reason.

**If the adjudicator built the candidate, say so in the report.** Then dismiss only on evidence a
third party can re-check from the artifacts. Let a finding you cannot settle stand. Under the Broad
setup, the other family first gives a disposition on each family's findings. Each disposition is one
findings-list dispatch, smaller than a review, recorded with `stage = disposition`. Where the
dispositions agree, the doer synthesizes; where they disagree, the doer dismisses only on executed
evidence. A finding still unsubstantiated after that is a `NOTE` naming the disagreement, not a
`BLOCKER`.

- Judge a code change where it will run. That is a system that upgrades from an older state and can
  roll back, not a fresh or invented one. A new way to fail is a change to that system.
- If a change adds a guard for a race that appeared after another guard's removal, flag the removal:
  the removed guard was load-bearing.
- A changed contract is incomplete until all other parties move in the same change, or compatibility
  keeps the old contract working until a named follow-up.
- A delta nobody asked for is a finding until someone explains it.
- Check the repository's own conventions before you accept a demand for a new artifact.
- Before you recommend a patch, ask whether the mechanism delivers the stated benefit. Challenge the
  goal itself only when asked. If a blocker follows from a recorded design or plan decision, name
  that decision; the doer reopens it instead of a patch around it. If removing the feature, flag,
  branch or check ends the defect without losing a required outcome, recommend deletion.
- On a mostly-deletion diff, inspect the diff prefix and post-change file before you accept that a
  fact disappeared. Context lines and moved facts create false blockers.
- Settle framework-behavior disagreements from the dependency source, not by vote. A disagreement
  about what *should* be goes to the owner through [`duck-decide`](../duck-decide/SKILL.md) at every
  risk level. Examples are design intent, a public boundary, a policy, and a cost or schedule
  tradeoff.
- If supplied history shows repeated findings from the same rule, ask whether that rule needs to
  exist. Check the substantiated blockers of two consecutive rounds. Say so in the report if they
  target remediation code, not the original candidate. Say so too **if they fall in one
  `defect-classes.md` class, whatever code they land on**, and name the class. Then recommend the
  caller's circuit breaker ([`duck-run`](../duck-run/SKILL.md)'s loop diagnosis) instead of the next
  round.
- Count concepts, not lines. Look for a new branch or exception, a second home for a fact, or a unit
  with a second job. Look too for an abstraction without a required contract or credible change
  path. [`duck-shape`](../duck-shape/SKILL.md) owns this lens at change time; here, report a miss.
- A false comment about the code is a defect, ranked by what it misleads about. A demand for
  explanatory comments is not: if the code is unclear, the fix is the code.
- Judge the change, not the paperwork. A receipt or commit-message defect is a `NOTE` unless it
  makes the underlying artifact claim unverifiable.

## Synthesize one result

Return exactly one superreview result:

- `APPROVE` — a gate decision was requested, **every required reviewer returned a usable verdict**,
  and no substantiated `BLOCKER` remains. An outage on a required reviewer bars `APPROVE`: retry it
  once within the effort bound, or return `NOTE` and name the missing participant.
- `REJECT` — at least one substantiated `BLOCKER` remains.
- `NOTE` — something material stands out, but no gate decision was requested, or the available
  criteria and evidence do not support one. `NOTE` neither authorizes nor rejects the candidate.

Only a substantiated `BLOCKER` justifies `REJECT`; `SHOULD` and finding-level `NOTE` items do not.
Reviewer unanimity is neither required nor sufficient. You may dismiss a false `REJECT` with
evidence. An `APPROVE` cannot erase a defect the superreview substantiates. A release workflow may
land only `APPROVE`.

Report:

- the authoritative result, and the exact target and criteria reviewed;
- each reviewer's pinned model id, family and raw verdict;
- every finding's adjudicated classification and evidence;
- any outage or downgrade.

For a duckdock seat, the report also carries the fields that dispatch mechanics list.

**Write that report where the landing gate can read it**: the durable records home of the receipts.
Never keep it only in the caller's context or `$SP`, and never commit it on the candidate branch.

Then stop.
