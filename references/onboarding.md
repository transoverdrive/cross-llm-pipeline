# Configuration Check and Onboarding

## Installation Versus Project Configuration

Install the shared files and host links once through `references/installation.md`. Connect a new harness to the same installed directory rather than making another body copy. After installation, confirm environment-specific models/roles below and project activation conditions. Reuse valid settings instead of repeating installation.

## Configuration Check (Every Skill Invocation)

Check for both files.

- Project configuration: `<project root>/.cross-llm-pipeline.yaml` (repository root for git projects)
- Shared configuration: `~/.config/cross-llm-pipeline/config.yaml`


Follow `references/configuration.md` for environment identity, configured modes, profile selection, and merging. Check the current environment's `configured_modes` before delegation, even when shared/project files already exist. A new environment starts the required onboarding below. Use existing settings as a proposal and ask only for missing choices. Malformed configuration is an error, not an invitation to overwrite it. Even with saved setup, resolve `cli-adapters.md`, Delegation method, then apply Authentication checks only to actual CLI routes.

For single consultation, confirm the needed participants using steps 1–3. Skip full pipeline role/access questions and save only consultation readiness. For the full pipeline, complete missing role/policy settings and save pipeline readiness. Reuse any prior consultation setup. Values explicitly given in the request need no repeated question.

## Onboarding (First Requested Mode in This Environment or Explicit Reset)

The main asks and saves confirmed settings. Never ask for/store credentials or tokens. Reuse a valid existing environment record on later invocations and repair only gaps. Confirming setup does not approve model calls.

### 0. Identify the Main Environment (No Question)

The environment running this skill on each invocation handles orchestration and planning.
For example, Claude Code is the main when onboarding starts there; Codex is the main when it starts in Codex.

- Use the environment currently conversing with the user, not an inference from installed CLIs.
- Register a non-conflicting ID such as `id: main` and `cli: session` for references to the current session. It automatically owns planning. Other IDs with cli: session refer to the same session, not other main candidates.
  Record the actual harness as `claude-code`, `codex`, `antigravity`, or `hermes` in the run record.
- State the detected main environment/model. Do not ask the user to select a planner.
- Reviewer/implementer sessions called by the pipeline do not onboard and cannot become the main.

### 1. Detect Before Asking

Resolve cli-adapters.md, Delegation method, first. Detect installed CLIs only for CLI routes; native-only work needs no CLI discovery or login.

```bash
for cli in claude codex agy hermes; do command -v $cli && $cli --version; done
```

Exclude uninstalled CLIs from choices and disclose their absence.

### 2. Select services and check authentication

For CLI routes, have the user choose services available through existing CLI authentication. If Hermes is selected, choose its existing profile with hermes profile list, then resolve provider metadata under configuration.md, Participants and Name Resolution. Ask for a nonsecret provider ID only when needed. Follow cli-adapters.md, Authentication checks, for selected external participants. Show CLI availability separately from authentication.

### 3. Environment, Model, and Reasoning per Role

Choose **environment, model, and reasoning** as one unit per role. Do not silently apply defaults.

| Role | Configuration | Required | Allowed environments |
|---|---|---|---|
| Orchestrator/planner | `planner` | No saved value required | Automatically the current session; record its actual model/reasoning |
| Plan review | `plan_validators` | Yes | CLI or main-host subagent |
| Implementer | `implementer` | Yes | Main, native subagent, or CLI |
| Implementation review | `impl_validators` | Yes | CLI or main-host subagent; fresh session if same environment as implementer |
| Final reviewer | `final_reviewer` | No | Main, CLI, or subagent; must differ from the implementer |
| Designer/researcher | `designer`/`researcher` | No | Main, CLI, or native agent |
| QA (test execution) | `qa` | No | Main, CLI, or native agent; test evidence is not independent review |
| Security reviewer | `security` | No | Fresh CLI/native agent separate from the implementer |

Procedure:

1. Resolve cli-adapters.md, Delegation method. Inherit the current model for a matching native participant; use the table below only for remaining model/reasoning discovery. Do not propose model names from memory.
2. Show one recommended role-assignment table with reasons/alternatives and allow other queried models.
3. The user may accept the table, edit some cells, or answer everything in prose.
   Convert prose back to a table and show it. Ask only about missing/ambiguous cells.
4. Resolve shortened names (for example mid) to exact queried model IDs/reasoning. Ask if resolution is not unique.
5. Save after the user confirms the final table.

Roles with identical environment/model/reasoning may share one participant. Use separate IDs if any differ.

| Environment | Model/reasoning discovery | Notes |
|---|---|---|
| Main (`cli: session`) | Current session model/reasoning | Read current values; saved session metadata never changes the acting main |
| Subagent (`cli: subagent`) | Values supported for subagents by the main host | Inherit when using the main model. Disclose if reasoning cannot be specified separately |
| Codex (`cli: codex`) | Codex query below | Lists only 6.1+ models and per-model reasoning levels |
| Antigravity (`cli: agy`) | `agy models` | If reasoning is encoded in the ID suffix (`-low`, `-high`, etc.), use that ID and leave `reasoning` null |
| Hermes (`cli: hermes`) | `hermes profile list` (models per profile), `hermes chat --help` (reasoning) | Select profile first; alternative models must use the same provider. Do not run `hermes model`, which changes the default model |
| Claude Code (`cli: claude`) | `--model`/`--effort` in `claude --help` | Use when not the main. Confirm alias or full model ID with the user |

Codex query (raw `codex debug models` output exceeds 600KB; never run without filtering):

```bash
codex debug models | python3 -c '
import sys, json, re
for m in json.load(sys.stdin)["models"]:
    v = re.match(r"gpt-(\d+)(?:\.(\d+))?", m["slug"])
    if m.get("visibility") == "list" and (not v or (int(v[1]), int(v[2] or 0)) >= (6, 1)):
        print(m["slug"], *[r["effort"] for r in m.get("supported_reasoning_levels", [])])'
```

Use older models only when explicitly named by the user. Do not rewrite saved configuration based on this threshold.

If discovery fails, report and ask for direct input.
If a saved model disappears from the list or calls are refused, have the user reselect rather than substituting.
Warn once and recommend another family if an author/reviewer pair uses the same model family. Follow the user's choice if retained.

### 4. Review Policy

Review conduct is owned by references/validation.md. Choose fallback.policy (ask by default, auto with explicit per-role alternatives, or stop) and explicit quota-omission IDs, if any.

### 5. Implementer Access (When Not the Main)

Default to workspace writes only. Ask whether these tasks are needed for this project's implementation; recommend that the main handle them first.

| Needed task | Recommendation | Setting to grant implementer access | Required disclosure |
|---|---|---|---|
| DB/local-server access | Implementer writes code/tests; main runs them | `network: true`, `probe_tcp` | Cannot open only DB access; this opens the external Internet too. Development DB only |
| Outside-workspace writes (lock files, etc.) | Main executes the command writing that file | Parent folder in `writable_paths` | Use the narrowest containing folder |
| Git recording | Main commits after Gate 2 | `git_write: true` | Can also modify history and git hooks |

- These settings are project-specific: save **only in project `implementer_access`**. Ignore and disclose shared configuration values.
- Missing values mean all extra access is closed.
- These CLI grants currently apply only to Codex CLI implementers. Native access checks follow cli-adapters.md, Native delegation; for other CLIs, the main handles the task or the implementer changes.
- Before saving Codex CLI grants, run `scripts/run-implementer.sh --cli codex --check` with the proposed access options to verify actual access.
- Do not save full-access mode (`danger-full-access`) as configuration.

### 6. Activation Conditions and Project Instructions

Before saving, offer these three choices. For existing users, fill only this missing item during project setup/reset. Do not repeatedly ask during ordinary tasks merely because no policy exists.

1. Explicit invocation only — default/recommended; no file changes if existing instructions do not conflict.
2. Automatic proposal for project code changes — exclude one-line edits, questions, documentation-only work, and “파이프라인 없이”.
3. Automatic proposal for agreed conditions only — define actual conditions, such as authentication/payment/permissions/policy/EPIC changes.

Project AGENTS.md owns activation conditions. Do not duplicate policy in YAML. Automatic activation is a Gate 0 proposal, not unapproved execution. Explicit artifact consultation may use single mode even for documentation.

For choices 2/3, check the target root, nested instructions, and actual harness loading; **show the exact insertion text and obtain approval first**. Preserve existing content, updating one identifiable block. Replace the same block on reset rather than duplicating it. Disclose symlink/outside-project targets without automatic writes. Global automatic activation is discouraged.

```markdown
## Cross-LLM Work
- Propose cross-llm-pipeline when <agreed conditions> match; exclude <agreed exceptions>.
- When the user requests artifact review/completion via registered participants/aliases, propose single consultation. Respect explicit choices of another skill; confirm project-policy conflicts before calling.
- Before calling another LLM, briefly explain models/execution methods/stages/material/artifacts/permissions/call caps and obtain approval for this task. Activation policy/configuration-save approval is not execution approval.
```

Verify AGENTS.md is loaded. If needed, connect a verified short reference from existing CLAUDE.md/GEMINI.md/profile project instructions. Do not infer successful loading from filenames. If references are unsupported too, report and do not mark setup complete. Do not create `.agents/` or `.claude/` directories prohibited by project rules.

### 7. Save and Verify

Save the current environment record in shared configuration by default. Add the requested mode to `environments[environment key].configured_modes` only after its settings are confirmed. Keep participant definitions shared. Save a selected environment default profile by reference, not by duplicating its model values. Create project configuration only when the user wants project-specific differences,
and write only differing values when shared configuration exists. Ask whether to commit project configuration or exclude it via `.git/info/exclude`.
Leaving it untracked interferes with the pre-implementation `git status` check.
Show the assignment summary after saving. configured_modes records confirmed settings, not authentication readiness. Keep pending authentication in the setup summary or work record. Configuration-save approval is not LLM execution approval. If wanted, explain one smoke-test proposal and call only after Gate 0. For multiple configurations, use independent profiles from configuration.md; do not mix with flat settings.

Use the environment record and participant/profile examples in configuration.md, Per-environment setup and Example — Two Independent Profiles. Do not copy an example without recording this environment’s confirmed modes.

## Reset

Rerun onboarding for the current environment when the user asks to rerun onboarding, such as "파이프라인 재설정". Do not reset other environment records. If project configuration exists, first ask which file to change.
At task start, show a one-line assignment summary; ask only when changing it.
