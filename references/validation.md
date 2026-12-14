# Review Rules

User requests and configuration choose participants; this document defines review conduct.

## Modes and Start Approval

Pipeline and single consultation both follow Gate 0 in consultation.md. Single consultation has one initial review and at most one approved re-review. It does not start implementation or replace Gates 1/2.

## Review Stages

| Stage | Configuration | Execution |
|---|---|---|
| Plan review | `plan_validators` | Call the selected participants in the approved workflow |
| Implementation review | `impl_validators` | Call the selected participants in the approved workflow |
| Final review (optional) | `final_reviewer` | Run only when selected, after implementation findings are addressed |

Reviewer count and optional roles come from the user's request or explicit configuration (project or shared). Do not add reviewers or roles based on task type, severity, or a built-in grade. If further review is needed, propose its participant and scope; do not call an unselected model. Legacy configuration is interpreted under configuration.md.

## Independence

- Use fresh sessions/agents without the planner's or implementer's conversation context, even when the model and environment match.
- The final reviewer must not be the implementer. The main may review if it did not implement.
- Recommend another model family when choosing a reviewer, but preserve the user's selection. Disclose same-family/context-only independence limitations instead of adding another reviewer automatically.

## Review Perspectives

Review specification/plan alignment and risk/falsification. One reviewer covers both; when several are selected, divide perspectives without increasing headcount. Independent reviewers receive the current artifact, not another reviewer's conclusions.

## Final Review

The selected final reviewer reads the plan, baseline diff, and test results directly. Check previous findings too; summaries do not replace source evidence.

## Handling Findings

- Fix P0/P1; the main decides P2 and records unaddressed findings and reasons.
- The planner revises plans; the implementer revises code.
- Selected reviewers recheck changed areas within the approved call cap. Adding a reviewer requires selection and Gate 0 scope confirmation.
- Limit repair loops to two per stage. Beyond that, report for a decision.

## Reviewers Unavailable

Do not silently skip or replace selected participants. A single consultation's named model is never automatically replaced. Pipeline fallback is limited to approved candidates/order/methods/call caps.

1. Classify quota, authentication, empty response, or another failure. Use the selected CLI's supported metadata query only on an actual CLI route; native delegation does not require CLI discovery.
2. Omit for quota only IDs explicitly listed in fallback.skip_if_quota_exhausted. Disclose the omitted review and redistribute perspectives among remaining selected reviewers. If none remain, follow fallback.policy.
3. For fallback.policy, auto uses the approved per-role fallback list/order, ask requests a choice, and stop ends the task. Do not infer an alternative model from the task type or author's family.
4. Without an available reviewer, report main-only results as not cross-validated. A configured security review is not replaced with self-review.
5. An unavailable implementer requires a user decision.

Apply omission/fallback first. Do not repeat the failed call before a known reset; wait for reset only when the user chooses to wait. Active execution still follows SKILL.md's no-deadline rule.

## Gate Disclosures

- Actual selected participants/models, review stages, and verdicts
- Unavailable/omitted/substituted participants and reasons
- Independence limits and unaddressed findings
