---
name: duck-diet
description: Put agent context, memory, and token costs on a diet without starving the essential guidance. Use when the user asks for minimum tokens, a session-cost analysis, an agent setup health check, or trimming of agent instruction files or memory, when picking which model tier or agent type a stage runs on, or before a long campaign or multi-agent run.
---

# Duck Diet

Reduce measured waste in agent context and work: repeated reads, duplicated guidance, unnecessary
dispatches or retries. Smaller output alone does not prove lower cost or better results.

Load a linked skill before you follow its named part, within existing authority.

Respect existing edit authority. An audit reports proposed changes. A request to trim applies
justified local edits and verifies them without another approval request. Preserve owner decisions
and model choices, safety rules, security boundaries, non-obvious constraints, repository
requirements and required workflow evidence.

## Runtime rules

1. **Preserve state at context boundaries.** Compact or isolate a session when useful, not
   automatically per stage. The handoff carries the fields
   [`duck-proof`](../duck-proof/SKILL.md)'s "Evidence and handoff" lists. A scheduled continuation
   needs a supported, authorized host mechanism and a confirmed booking; a written next step is not
   a scheduled task.
2. **Keep the signal.** Never compress away an error, contract or contradictory observation.
3. **Route by demonstrated capability.** If delegation costs more than the separation is worth,
   reuse the current worker. Another worker or round needs a question it can resolve. Delegation of
   mechanical work to a cheaper model needs a verified pinned identity and a named executable check
   that catches its failure. Run the check before you accept the result. Without both, no cheaper
   route is validated. On failure, examine the cause and escalate when capability is the limit; two
   failed attempts at one slice end the experiment. `[models].worker` names the model for delegated
   workers, and `[models].explore` for read-only search. `duck-setup`, when it is available,
   reads them. The default of both is the host's choice.
   Identity and check still apply. A same-family worker is never an independent reviewer.
   Independent or high-risk judgments follow [`duck-review`](../duck-review/SKILL.md)'s
   challenge-selection policy.
4. **Keep raw output separate.** Raw logs stay in authorized scratch storage. Before cleanup, put
   decisive evidence a later stage needs into the work record. Never commit raw session logs or
   private prompt contents.

## Session cost audit

Use actual host usage records; `duck-setup`, when it is available, names the transcript stores, and
[`duck-learn`](../duck-learn/SKILL.md) says how to count owner tasks. Count subagents and retries
without double-counting derived logs. Report input, cached input and output usage, elapsed time,
repeated reads/dispatches and retry outcomes. A missing field or inaccessible store is unknown,
never zero.

Separate measured tokens, context size and billed cost. Bytes and word counts are size proxies,
not tokens. Cached-input volume alone does not prove the dominant billed cost; conversion needs
model rates and billing semantics. Before a monetary recommendation, verify current official
pricing, or leave cost uncomputed. Never invent a savings percentage.

Tie each recommendation to an observed source of waste and a check that useful behavior survives.
Claim savings only from a before/after comparison on equivalent work. Label estimates and their
assumptions.

## Installed-config audit

Examine the active host's actual configuration, instruction includes, skill/plugin discovery and
broken links. For a health question, run the host's own diagnostics.
Separate always-loaded content from on-demand bodies.

Find duplicated or stale guidance and locate its authoritative home. Keep a reference where
another host needs it. Never delete a host's only working instruction path. Compare invocation
evidence when available. Absence of explicit invocation does not prove an implicitly applied rule
unused, and unreadable logs do not justify disabling a skill.

Delete an instruction that:

- tells the agent what the code or a `--help` already shows;
- asks for care, thoroughness or deep thought;
- repeats a rule, of the same scope and strength, that the same session already loads;
- repeats what a linter, automatic check or script enforces, except one plain sentence;
- corrects a mistake the current model no longer makes. Test that with
  [`duck-break`](../duck-break/SKILL.md)'s agent trials first.

Write a rule as a normal sentence, not in capitals, and give its reason. Audit again when the model
changes. Do not change an unresolved owner policy as a compression. Report proposed and applied
cuts, measured size change and verification limits. After edits, recheck links and host loading, and
compare with the old text for a rule that lost its only copy. Restore it if the behavior is still
required.
