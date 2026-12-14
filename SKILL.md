---
name: cross-llm-pipeline
description: "Use for cross-LLM work explicitly requested as cross-llm-pipeline or assigned to it by project instructions. Supports the full planning/implementation pipeline and single consultations on project artifacts using registered participants or aliases. Explain the workflow and obtain user approval before calling another LLM. Do not intercept general questions, ordinary reviews, simple external queries, or explicit requests for another skill. Triggers - 교차 검증 파이프라인, cross-llm-pipeline, 파이프라인 재설정, 등록한 모델과 상의해서 계획 확정"
---

# Cross-LLM Pipeline (v0.7.0 English canonical)

> Scope: cross-LLM orchestration shared across projects. Repository files are relative to the project root; bundled paths are relative to this skill directory. This is the English canonical source.

Read details only when needed.

- Shared installation and Codex/Claude/Hermes links: `references/installation.md`
- Mode selection, existing-skill boundaries, Gate 0, and single consultation: `references/consultation.md`
- Participants, aliases, and profile selection/merging: `references/configuration.md`

- Delegation method, native agents, CLI invocation, and access limits: `references/cli-adapters.md`
- Configuration checks and onboarding (environment/model/reasoning): `references/onboarding.md`
- Selected reviewers, independence, and fallback: `references/validation.md`
- Minimum artifact invariants and manifest: `references/artifacts.md`
- Resolve delegation through `references/cli-adapters.md`, Delegation method. CLI reviewers use `scripts/run-reviewer.sh`; CLI implementers use `scripts/run-implementer.sh`.

## Core Principles

1. **The session running this skill is automatically the orchestrator and planner.** Read its actual harness, model, and reasoning. Record unavailable metadata as unknown instead of inventing values.
   Profiles cannot assign planning to another environment. Resolve `cli: session` role references to this current session for this run; never rewrite saved settings to do so.
   The context built with the user exists only in the planning session; delegate one-off tasks in fresh native or CLI sessions.
2. **Only one writer at a time.** Only the implementation-stage implementer edits source.
   Reviewers, designers, QA, and security reviewers return read-only text results; the main saves the files.
3. **Use the main harness's native artifacts.** If project instructions define planning/issue management, follow their storage and update rules.
   Otherwise, keep plans, task lists, and completion reports in the user's harness-native
   artifacts (such as Antigravity artifacts) or project documents. The skill specifies only
   minimum invariants such as identifying review targets, recording reviewers/models, and recording gate decisions; formats and wording are not mandatory. Pass actual paths/IDs in the brief.
   Create a snapshot copy only when external reviewers cannot access a native artifact; the native original remains authoritative.
4. **Worktrees are not the default.** Sequential work does not cause same-directory editing conflicts.
   Use worktrees only when several models implement the same task concurrently for comparison.
5. **No recursion.** A called agent must not call other agents or run this skill again.
   Wrapper scripts block recursion using `CROSS_LLM_PIPELINE_DEPTH`.
6. **Identify participants down to the model, not just the harness.** Hermes in particular can change its profile, model, and reasoning
   per invocation, so record the actual model and reasoning level in role assignments, not just the CLI name.
   Separate reviewers from the author's conversation context and default to another model family (`references/validation.md`, Independence).

## Roles

### Core roles

| Role | Owner | Input | Output | Access |
|---|---|---|---|---|
| Planner (main) | Session conversing with the user | Requirements, codebase | Native planning artifact | Write planning artifacts |
| Plan reviewer | Selected reviewers; sessions separate from planner | Plan artifact (path/ID/hash) | Review text (main saves in native location) | Read-only |
| Implementer ×1 | Main by default; explicitly select another participant to change | Approved plan (including design artifacts, if any) | Code changes + completion report | Write |
| Implementation reviewer | Selected reviewers; separate from implementer | Plan artifact, `git diff`, test results | Review text (main saves in native location) | Read-only |
| Final reviewer (optional) | Participant other than implementer (main allowed) | Plan, `git diff`, test results, previous reviews | Included in Gate 2 summary | Read-only |

Reviewer count and optional roles follow the user's request or explicit configuration (project or shared). See references/validation.md for review conduct. Do not automatically assign designers, QA, security reviewers, or researchers from task type. Do not automatically start the pipeline for documentation-only work; use single consultation when requested.

## Mode Selection and Mandatory Start Approval

First check the routing boundary in `references/consultation.md`. Distinguish the full pipeline from a single consultation and respect explicit requests for another skill. Do not nest an existing query skill inside work owned by this skill.

**Gate 0 — before actually calling another LLM:** explain participating models, execution methods, stages, material scope, artifacts, permissions, and call cap in 3–5 lines, then obtain explicit approval for this task. Activation conditions, configuration-save approval, and approvals for past tasks do not authorize execution. Subagents and smoke tests are included. Before approval, only local reads and metadata queries without model inference are allowed.

Do not ask again for re-review within the approved scope. Show changes to models/providers/material/permissions/call caps and obtain renewed user approval; record approval references and scope before the first call. Reuse verifiable approval for the same task on resumption. Run single consultations through `references/consultation.md`; do not automatically start the full pipeline below.

## First use in each environment

Before delegation, follow `references/onboarding.md` for the current environment and requested mode. The running session is already the main. Onboard only missing external-participant, role, and default-profile settings. Shared settings from another environment are proposals, not proof that this environment is configured.

## Execution and prompt handoff

These rules apply whenever this skill runs, without requiring AGENTS.md.

- Do not impose elapsed-time limits on LLM delegation, including wrapper/supervisor calls, handoffs, or resumes. Wait for completion, failure, or explicit cancellation. Keep process cleanup after exit/cancellation.
- Prefer repository paths/links and the relevant file sections to copied material when the receiver can read them. If it cannot, supply only the needed source text and context. Do not silently omit required evidence.
- Keep instructions to the goal, scope, acceptance criteria, and output format. Do not restate what the receiver already has or can ordinarily determine from the task.

Use only the handoff fields the receiver needs. Add a constraint only when it changes the receiver's action:

```text
Goal: <requested result>
Scope: <repository/root, target paths or links, relevant sections>
Criteria: <what to judge>
Output: <required result format>
```

For a reviewer, use the perspectives and independence rules in `references/validation.md`. Do not attach this whole skill or repeated workflow rules to every prompt.

## Development Pipeline Sequence and Gates

At every start, check both project and shared configuration as described in the Configuration Check section of `references/onboarding.md`.
Run full onboarding when required full-pipeline configuration is missing. Single consultations need only participant information, not complete role assignments. Interpret configuration using `references/configuration.md`.

**The main session does not use plan mode.** Plan mode blocks file writes, preventing review results and the manifest from being saved.

- Do not enter plan mode during the pipeline (including Claude Code's `EnterPlanMode`).
- If already in plan mode, do not start; ask the user to switch modes and wait. A mode change is not Gate 1 approval.
- Even outside plan mode, do not change source before Gate 1 approval. Only write plan/review/manifest files.
- A reviewer's read-only `plan` option is separate and remains valid.

1. **Plan:** the main discusses with the user and writes a native planning artifact in its harness.
   Record participants (harness/profile/model/reasoning), role assignments, and artifact paths/hashes in the manifest.
   Do not start plan review without acceptance criteria. Record stages for any selected optional roles in the approved plan.
   If the main is not implementing, identify stages requiring DB access, outside-workspace writes, or git recording and record in the plan whether the main handles them or grants access to the implementer.
2. **Plan review:** call the selected plan reviewers under `references/validation.md`.
   Select the actual method under `references/cli-adapters.md`, Delegation method; then follow its native or CLI review path.
   The main synthesizes reviews, updates the native plan, and records reasons for accepting/rejecting each finding in the manifest.
   - **Gate 1 (human):** a person must approve the finalized plan before implementation.
     Show any permissions opened to the implementer and why.
3. **Pre-implementation check:** verify `git status` is clean. If dirty, commit or ask the user.
   This commit becomes the diff/rollback baseline.
4. **Implement:** the main implements by default. If another participant implements, resolve Delegation method in `references/cli-adapters.md` and use its native implementation or Write (Implementer) path.
   Default access is workspace writes only. The implementer reports blocked tasks without bypassing restrictions; the main executes them and returns results. The main commits after Gate 2.
   Codex defaults to synchronous execution; handoff/automatic resumption requires explicit `--wait-loop`.
   Require changed files, tests/results, and deviations from the plan in the completion report.
5. **Implementation review:** call the selected implementation reviewers as in step 2, then the final reviewer if configured.
   Follow `references/validation.md` for finding resolution, re-review, and repair-loop limits.
   - **Gate 2 (human):** summarize review results; the user decides whether to merge/commit.

## Failure Handling

Native failures and checks follow references/cli-adapters.md, Native delegation. Wrapper exit codes below apply only to CLI routes.

- Reviewer call failures (quota/authentication/timeout/missing CLI/empty response) are recorded as `unavailable` by the wrapper,
  which returns exit code 4. Then follow Reviewers Unavailable in `references/validation.md` and disclose the failure at the gate.
- If the workspace has changed after a read-only invocation, the wrapper stops with exit code 3.
  Stop and report to the user. Do not revert changes without user approval.
- Implementer-wrapper exit code 5 means access preflight failed and implementation did not start. Code 3 means unauthorized git recording; 4 means invocation failure.
  Code 4 may leave partial workspace changes: inspect the diff and ask the user.
- After two failures with the same error, do not retry; report to the user.
- If the main orchestrator exhausts its credit, hand the manifest, latest plan/handoff document, completion report, and baseline `git diff` to the next harness. For a temporary main, let the new session automatically orchestrate and plan, record `임시 메인 교체(사유)` in the manifest, and recheck author/reviewer overlap. Do not change the saved shared main configuration; preserve completed human gates and resume from unfinished stages.

## Installation

Follow `references/installation.md` for the shared file installation, host links, and release updates.

`scripts/install-links.py` defaults to preview and refuses operational linking of a source under `DEPLOYMENT_HOLD` or titled KO draft. Replacing an old copy requires explicit backup; check Hermes loading when selected and its registry only when one is in use. Verify discovery, content loading, and execution separately for each harness. Installation alone does not complete project activation/model configuration.

## Combining with Other Skills

This skill is the orchestration layer. Domain skills (design, tests, security, frameworks, etc.)
do not replace it; invoke them within individual stages.

- **Priority:** this skill defines role assignments, read-only access, human gates, and no recursion.
  If domain-skill instructions conflict with these, this skill takes precedence.
- **Stage composition:** use research skills during research, design skills during design,
  testing skills during QA, security skills during security review, and implementation skills during implementation.
  Do not ask reviewers to run another cross-review skill (recursion).
- **Context economy:** always read this skill's main instructions; load domain skills only in their stage.

### Application

Configure project activation and use the insertion text in [onboarding, Activation Conditions and Project Instructions](references/onboarding.md#6-activation-conditions-and-project-instructions). Activation only proposes Gate 0; it does not authorize execution.

## Red Flags

- Do not call an external model without Gate 0 even when activation conditions match.
- Selecting a profile does not switch the current harness. Do not save shared defaults from a one-off selection.
- Finalizing a plan in a single consultation does not approve implementation/commit/deployment. Do not report failed consultation as successful.

## Auto Retrospective

If `skill-feedback` is available in the current repository or running environment, and the installed common entry with its regular, non-symlink FEEDBACK.md already exists, read the skill and record friction immediately, no later than the completion report. Do not create an entry directory or feedback file for this integration. The only feedback home is the common entry's `~/.agents/skills/cross-llm-pipeline/FEEDBACK.md`. Do not link this file into the canonical source.

If the skill, installed entry, or existing feedback file is unavailable, skip integration and continue the pipeline. Do not install it automatically or require its presence. Report friction in the completion report without writing a feedback log.

Include a retrospective statement in the user's language, reporting none or the count and categories of friction. When friction is reported without a saved log, disclose that it was not saved.
