# Artifact Contract

The contract has three layers. Standardizing storage too would duplicate native harness artifacts and cause confusion;
only their meaning is standardized.

1. **Minimum invariants (shared):** require only these three; other items are recommended checklists.
   - Identify the review target (path/ID/hash and baseline commit for implementation review)
   - Disclose who reviewed with which model, or the failure, at the gate
   - Record human gate decisions
2. **Storage contract (per harness):** use the main harness's native plan/task list/completion artifacts.
   - Antigravity: Implementation Plan / Task List / Walkthrough artifacts
   - Claude Code: project plan-document location and task list; not plan-mode plan files
   - Codex: planning tool and project document conventions (follow project storage when no persistent artifact exists)
   - Hermes: profile session/memory/skill conventions
   Exact locations/formats change with harness versions; check at installation.
3. **Exchange contract:** identify actual artifact paths/IDs and hashes in reviewer briefs.
   If a native artifact is outside the repository and inaccessible to an external reviewer, create a read-only snapshot copy
   and pass it along. For reviewers unable to read files, follow the input fallback in SKILL.md, Execution and prompt handoff. Pin the snapshot by its hash at that time; edit only the native original.
   Save review results according to the main harness's conventions and make them discoverable from the manifest.

`.pipeline/` is a fallback, not the default. Use it only when native artifacts or a suitable snapshot/manifest
location are unavailable. Add it to `.git/info/exclude` so it does not interfere with the pre-implementation `git status` check.

## Manifest

Keep one thin shared index pointing to native artifacts; do not duplicate their contents.

```markdown
# Manifest
- Mode/selection: full / single — profile/source / participant/alias resolution
- Gate 0: proposed workflow/approval conversation reference/time/material/models/permissions/call cap
- Calls: used <N>/<cap> — update before each call; count uncertain starts as used
- Stage: planning / plan review / awaiting Gate 1 / implementation / implementation review / awaiting Gate 2 / complete
- Baseline commit: <pre-implementation commit hash>
- Plan artifact: <native path/ID> (hash <...>)
- Review artifacts: <paths/IDs>
- Selected reviewers (plan / implementation): <IDs/results> — unavailable/omitted: none / <ID and reason>
- Implementer access: workspace only / <additional permissions and reasons>
- Tasks executed by main instead: none / <command and result>
- Independence limitations: none / <same-model reviewer and stage>
- Final review: not applicable / <id> and verdict
- Gate 1: pending / approved (date) — unavailable reviewers: none / <cli>
- Gate 2: pending / approved (date) — unavailable reviewers: none / <cli>
```

Include participant registration, role assignments, and finding-resolution records using the templates below.

## Recommended Plan Checklist (Not Mandatory)

Goals, scope/out of scope, approach, expected changed files, acceptance criteria (pass conditions), risks, rollback.
If criteria are missing, the main checks with the user. The format itself is not mandatory.

## Participant, Role, and Finding Templates

```markdown
## Participants
| Participant | Harness | Profile | Model | Reasoning | Notes |
|---|---|---|---|---|---|
| main | <main environment> | - | <model> | <level> | Main |
| <id> | <environment> | <profile or -> | <model> | <level> | |

## Role Assignments
- Plan: / selected plan review: / implement: / selected implementation review: / final review: / optional roles:

## Finding Resolution
| Finding | Source | Status | Reason |
|---|---|---|---|
| ... | <stage>-<id> | confirmed / needs_validation / rejected | ... |

```

## Example Verdict Terms (Not Mandatory)

- Overall review: **pass / conditional pass / reject**
- Severity: **P0** (nonfunctional/data loss/security gap) / **P1** (acceptance criteria unmet) / **P2** (improvement)
- Main's resolution: **confirmed** (applied) / **needs_validation** (additional checks needed) /
  **rejected** (not applied; reason required)
- Invocation failure: **unavailable** — the wrapper records this in the review file. Disclose it at the gate.

## Minimum Single-Consultation Start/Completion Record

A full manifest is unnecessary. Before the first external call, record task ID/mode/input target/hash/approved proposal/conversation reference/time/models/material scope/call cap in the native record. Update used calls before each invocation. Do not reset the count after interruption; reuse approval when the same scope is verifiable. Otherwise reapprove.

At completion, add actual calls/re-reviews, review locations, final artifact, main acceptance/rejection reasons, failures, and limitations to the same record. The native original remains authoritative and is edited by the main. An approval flag alone does not prove a human decision.
