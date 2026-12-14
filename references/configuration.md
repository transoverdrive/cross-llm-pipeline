# Participant, Alias, and Profile Configuration Contract

This document owns configuration interpretation. The main reads it, resolves assignments, and passes options to the selected native or CLI path. Wrappers do not read YAML. Never execute commands or expand environment variables from YAML. Configuration must be a UTF-8 YAML map; do not treat malformed files or duplicate keys as absent configuration.

## Files and Selection Order

- Shared: `~/.config/cross-llm-pipeline/config.yaml`
- Project: `<project root>/.cross-llm-pipeline.yaml`
- Profile selection: explicit invocation > project `profile` > current-environment `default_profile` > shared `default_profile`. First-use onboarding still applies even when a project/shared profile exists.
- If the selected name does not exist, stop and report. Do not silently fall back to flat configuration.
- If there are no `profiles` and no profile selection, preserve the legacy flat path. If profiles exist but no selection can be made, ask.
- One-off profile/participant choices do not change saved defaults. Show applied files, selection source, and actual assignments in the start summary and record.

## Per-environment setup

Store environment records in shared config `environments`, separate from the shared participant pool and named profiles. Keys are `codex`, `claude-code`, `antigravity`, and `hermes:<actual profile>`; use `hermes:default` for the default Hermes profile. Detect the current harness/profile from the session, not installed CLIs. If the Hermes profile cannot be identified, ask only for that identity before saving.

`configured_modes` lists confirmed setup for `consultation` and/or `pipeline`. A missing environment or missing requested mode enters the onboarding flow in `onboarding.md`. Single consultation needs only external-participant settings; it does not mark pipeline roles complete. Add each mode only after the user confirms its required settings. This flag never bypasses configuration validation or Gate 0.

Environment records must be maps; `configured_modes` is a list containing only `consultation` and/or `pipeline`, and `default_profile`, when present, is a nonempty string referencing an existing profile. Reject wrong types and unknown modes.

An environment can select an existing `default_profile`. Keep participants shared and avoid copying model IDs into every environment. Main model changes/new chats do not create new environments. Reuse valid settings and repair only missing/unusable values. Saved main metadata does not choose the orchestrator/planner. Environment-local `implementer_access` is ignored with a warning; only the project top level grants implementer access.

```yaml
environments:
  codex:
    configured_modes: [consultation, pipeline]
    default_profile: everyday
  "hermes:reviewer":
    configured_modes: [consultation]
  "hermes:builder":
    configured_modes: [consultation, pipeline]
    default_profile: everyday
```

For environment-specific role/fallback differences, use a named profile and save its reference in that environment. Do not overwrite shared defaults or other environment records during onboarding. Legacy flat settings remain valid for reuse; different saved roles require a previewed, user-approved profile migration rather than mixing flat/profile modes. If migration is declined, use confirmed one-off settings without claiming saved pipeline readiness. Project files do not override environment records; ignore project `environments` with a warning.

## Participants and Name Resolution

Merge `participants` by ID, applying project fields over shared fields. Add new project IDs. Duplicate IDs within one file are errors. Identify each participant by CLI, actual model, and reasoning level. For `cli: session`, use the running session's actual harness/model/reasoning, not saved metadata. Hermes participants record profile and may set toolsets for their role. They may record a user-confirmed `provider` ID for authentication checks. It is metadata, not a CLI provider override. If the effective provider is unknown or differs, leave authentication unknown rather than guessing. If reasoning is encoded in the model ID, as with AGY, keep separate `reasoning` null.

1. Match the input against an exact participant ID.
2. Then look up explicit `aliases`. Normalize comparison keys by trimming, collapsing consecutive whitespace to one space, then Unicode casefold. `Review   Model` equals `review model`. Do not remove punctuation, translate words, or infer similarity.
3. Finally, find a unique participant matching a registered model ID or CLI-provided display name. Ask if multiple participants match.

Compare IDs, model IDs, and profile names exactly and preserve their original spelling. Override shared aliases with project aliases by normalized key and disclose the source. Reject same-file normalized duplicate aliases, missing target IDs, and aliases conflicting with another participant ID before execution. Normalize participant IDs with the same comparison key for collision checks. Do not choose unregistered/ambiguous models from memory or similarity. Report models removed from the list or rejected by the provider and have the user reselect; do not silently substitute.

For a shared Hermes participant named hermes-reviewer, a project can select its own Hermes profile in .cross-llm-pipeline.yaml:

```yaml
participants:
  - id: hermes-reviewer
    profile: project-reviewer
```

## Profile Mode

- `profiles` is a map of independent named configurations. A project definition of the same name **replaces the entire profile**. Do not inherit roles from other profiles.
- A valid full-pipeline profile requires `implementer` and nonempty `plan_validators` and `impl_validators`. The current session is always planner; `roles.planner` is optional. All active role references must be valid participant IDs.
- Missing/null/empty optional roles are off. Missing required roles are errors. Do not concatenate lists.
- Missing `fallback` or an empty map `{}` means `{policy: ask, skip_if_quota_exhausted: []}`. Fill missing keys in a partial map. A null map, wrong type, or undefined enum is an error. For auto, use ordered ID lists at fallback.<role_key> (for example fallback.plan_validators). Missing/empty lists provide no automatic alternative.
- Reject profiles mixed with top-level flat `roles` or `fallback`, including shared flat roles combined with project profile mode. Save migrations only after preview and approval.
- Reviewer lists and optional roles are explicit assignments. Do not derive additional participants from profile names, task types, or finding severity.

## Actual Main and Permissions

The session that invokes the skill automatically orchestrates and plans. If `roles.planner` is present, it must reference `cli: session`; treat that ID as an alias of the current session for this run. Saved harness/model/reasoning fields on session entries do not select or switch the main. Fill actual values in the run record and leave saved configuration unchanged.

All `cli: session` role references identify that same current session, even if their IDs differ. Do not call them headlessly or count different IDs as different people. Plan, implementation, and security reviewers must use fresh CLI/subagent sessions. A final reviewer mapped to the current session is invalid if the current session implemented. Compare resolved session identity, not just IDs. Explicit requests for an external model still require a CLI/subagent participant matching the actual requested model; a saved session alias cannot substitute another model.

Resolve native/CLI dispatch under cli-adapters.md, Delegation method, without rewriting participant cli values.

Do not ask the user to switch harnesses or choose a planner because stored session metadata differs. Show actual main/model in Gate 0, verify external-role capabilities and independence, and disclose same-family review limits under `validation.md`.

Read `implementer_access` **only from the project top level**. Ignore and warn about shared/profile-local values. Missing values use the closed defaults. Never pass implementer permissions to a single consultation. Do not pass pipeline `profile` as a participant's Hermes `profile` or wrapper `--profile`.

## Legacy Compatibility

These rules apply to shared/project files, top-level flat settings, and profile contents. If presets is present, warn once and ignore its value, including null, before flat/profile mixing checks. Absence needs no warning. Never rewrite saved files automatically.

Legacy roles.plan_validators_extra/roles.impl_validators_extra entries are inactive candidates, not role assignments. Exclude them from the active-role view before flat/profile mixing checks. For a map, extract only its use list; ignore when/conditions and other trigger fields. Null/empty entries supply no candidates. Unusable legacy shapes are warned about and ignored; unselected legacy entries do not invalidate active assignments. Validate participant IDs when selected. If the current request already names reviewers, use those IDs without adding or asking about legacy candidates. Otherwise show usable candidates in Gate 0 and confirm which IDs, if any, join the stage's list.


When profiles are unused, preserve participant merging, per-key role overrides, whole-list replacement, and optional-role null disabling. Apply only project-specified keys over shared values, retaining other subkeys in the same map. Ask only for missing required values, not full onboarding. Do not automatically convert existing files.

## Example — Two Independent Profiles

Replace model placeholders with actual queried values. Do not save this example unchanged as executable configuration.

```yaml
participants:
  - {id: main, cli: session}  # The actual running session, detected at invocation
  - {id: reviewer, cli: agy, model: <queried model>, reasoning: null}
  - {id: builder, cli: codex, model: <queried model>, reasoning: <supported level>}
aliases:
  "review model": reviewer
default_profile: everyday
profiles:
  everyday:
    roles:
      planner: main
      implementer: main
      plan_validators: [reviewer]
      impl_validators: [reviewer]
  delegated-build:
    roles:
      planner: main
      implementer: builder
      plan_validators: [reviewer]
      impl_validators: [reviewer]
```

The project needs only `profile: everyday` and its project-specific permissions. Participant information alone suffices for a single consultation; full role configuration is not required.
