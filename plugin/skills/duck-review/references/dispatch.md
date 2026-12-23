# Independent dispatch

Read this file only when a stage needs a participant from outside this session.

- **The host lists a `duck-setup` skill.** Load it now. It says how a participant runs on this
  machine, and which commands of its own it allows.
- **The host does not list it.** Use only a tool of this session that itself runs another model
  family. Without one, no participant runs: report each as missing and return to the caller, even
  when asked for the command. Never search the disk for a copy or a script, and never write a vendor
  command line of your own: it would run without the isolation this page requires.

Confirm existing authorization covers sending this repository to the named vendor. Record its source
and reuse it without asking again. A permission rejection is not an outage; never retry it through
another route. Without authority, return the missing requirement to the caller.

Record the doer's runtime family and each participant's pinned model id and family from provider or
harness metadata. Executable names and the model's self-description are not identity evidence;
unknown stays unknown. On an unfamiliar route, confirm it honors the pin: an invalid model must
fail, not select a default. Do not repeat a proven probe unless the route changed.

Give each independent participant its own scratch directory and initial context, with the same
criteria and source snapshot. Participants never read each other's draft conclusions. The scratch
directory is an absolute path under the host's sanctioned scratch root. Before you delete scratch
output, keep its essential evidence in the work record.

The brief must state:

- the answer language: the user's, unless they asked otherwise;
- that verdicts, rankings, paths and quoted errors stay verbatim;
- that the participant is one perspective and dispatches no reviewers of its own.

Quote each criterion from a repository rule verbatim, with its path and line. The task's
requirements and explicit owner requirements carry their recorded source, including applicable
earlier instructions. Include governing rules and deployment facts with their sources, and mark
facts as documented or assumed. Do not withhold a governing fact as an owner preference. Keep the
doer's hypotheses and unwritten owner preferences or precedents out of the initial brief; the
adjudicator checks them separately. Agreement on a premise the brief supplied is not independent
evidence for it.

Capture a code candidate from its fork point:
`git diff $(git merge-base <base> <candidate>) <candidate>`, and record both SHAs in the brief.
Otherwise a moved base shows reversed. For a dirty worktree, first load
[`duck-split`](../../duck-split/SKILL.md) and follow its git capture rules:

- include staged, unstaged and relevant untracked work;
- inventory ignored files;
- keep the user's checkout unchanged and build the snapshot in isolation.

The captured ref is the candidate.

A brief for round two or later carries the prior adjudication and the settled causes by stable ID.
It tells the participant not to re-report them in any wording and to refute one only with new
evidence. Dismiss a settled cause raised again without new evidence; the rest of that result still
counts.

Take the pinned model ids from the owner's setup or the owner's words, never from memory. The brief
names the diff, corpus or files **by absolute path** for the reviewer to open. Never paste that
material in, unless `duck-setup` says that its transport cannot reach the files.

## Judge what came back

Read-only seats give source evidence for break and proof, not executed behavioral checks. Treat
source-only findings as `tier = read`. Claim executed evidence only when the seat supplies observed
command output.

After a repair, the reviewer must show it read the new candidate. Its result opens with the
candidate's revision and one current line quoted from a named changed artifact. Compare each round's
output with the last; an identical body is an outage, not a verdict.

A zero-byte, greeting-only, timed-out or crashed dispatch is an outage. Report the missing
participant, and never substitute another model.

- A passing overload: retry once.
- An exhausted account: do not retry. Say once that the family's seats are paused. When it answers
  again, resume without the owner's word. If the owner's procedure offers a wait against a waiver,
  that offer comes first.
- A rejected model: the pin is dead. Do not retry or wait; the owner names another.

**A degraded answer can be full length, well formed and wrong.** The exit status cannot show it.
Before you trust any result, check that its quoted justifications support its verdict.

Tell participants to open with a labeled result line: `VERDICT: APPROVE | REJECT | NOTE` or
`PLAN: CONCUR | OBJECT`. Race and rally answers end with `VERDICT: DIFF`. Only the answer's first
and last non-empty lines count, never a label in the body. Ignore there a line that starts with `>`,
a fence marker and a bare `NOTE`, which is a severity heading. The result is unsupported if:

- the two lines hold different results;
- one of them is a bare result word, such as `REJECT` without its label, even in a fence or quote;
- one of them is a labeled result inside an open fence, or below a `>` line with no blank line or
  heading between them.

Apply these rules yourself unless `duck-setup` says its script did.

Two kinds of result are malformed:

- *unranked*: a verdict with findings that carry no severity. The participant counts; its findings
  are claims to adjudicate.
- *unsupported*: no verdict, or a verdict whose cited justification is the claim under attack. The
  participant did not answer and the gate is short a reviewer; its findings are still claims.

**A REJECT is never an outage.**
