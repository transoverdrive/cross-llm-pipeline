# cross-llm-pipeline

English | [한국어](README.ko.md)

## Introduction

Use several LLMs to review a plan or carry out a development task. The session you are using coordinates the work and prepares the plan. Other models provide independent reviews or implement an approved plan.

Choose a single consultation to review and finalize an existing artifact. Choose the full pipeline for planning, plan review, implementation, and implementation review. See [SKILL.md](SKILL.md) for the workflow and approval gates.

CLI adapters support Claude Code, Codex, Antigravity CLI, and Hermes. External CLI participants need their CLI installed and access to the selected model. Review requests and git checks do not provide complete isolation. See [CLI adapters](references/cli-adapters.md#read-only-reviewdesignsecurityresearch--wrapper-commands) for access limits.

For current-environment delegation, see [native and CLI selection](references/cli-adapters.md#delegation-method).

## Installation

### Requirements

Use Python 3.9 or later on a POSIX system. Install the coding apps you want to use separately. Hermes requires an existing profile and PyYAML in the Python environment used for the installer.

The installer places the English skill files and both README translations in `~/.agents/skills/cross-llm-pipeline/`. Codex discovers that folder directly; Claude and selected Hermes profiles link to it. Installation does not log in or call models.

### Get the release

Download and extract a tagged release, or clone the standalone repository outside the installation folder. Clone the v0.7.0 release:

```bash
git clone --branch v0.7.0 "https://github.com/transoverdrive/cross-llm-pipeline.git" "$HOME/.local/share/cross-llm-pipeline/source"
cd "$HOME/.local/share/cross-llm-pipeline/source"
```

If you extracted a release, change into its directory containing `SKILL.md` and this README instead. Keep this source directory separate from `~/.agents/skills/cross-llm-pipeline/`.

### Install Codex and Claude Code

Preview the targets, then apply after reviewing the output:

```bash
python3 scripts/install-links.py --host codex --host claude
python3 scripts/install-links.py --host codex --host claude --apply
```

Select only the apps you use. Existing installations or conflicting paths require the backup-preserving update command below.

### Include Hermes

If the installer Python lacks PyYAML, create an isolated environment in the external source directory:

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install PyYAML
```

To connect all three apps and the existing default Hermes profile:

```bash
python3 scripts/install-links.py --host codex --host claude --host hermes --hermes-profile default
python3 scripts/install-links.py --host codex --host claude --host hermes --hermes-profile default --apply
```

For a named profile, replace `default` with its existing name. Repeat `--hermes-profile` for multiple profiles. Hermes must load the selected profile's `skill-set` directory; see [Hermes loading configuration](references/installation.md#preview-check-apply). The installer checks this setting without changing it or creating profiles.

### Update and verify

Obtain the chosen new release in the external source directory. From that directory, preview and update with the same host/profile selection. For Codex and Claude Code:

```bash
python3 scripts/install-links.py --host codex --host claude
python3 scripts/install-links.py --host codex --host claude --replace-with-backup --apply
python3 scripts/install-links.py --host codex --host claude --check
```

Include the Hermes options above when updating its links too. Replacements keep backups outside skill discovery and preserve the installed `FEEDBACK.md`.

`--check` verifies installed-file hashes and link targets. Open a new app session and confirm the skill is available; filesystem checks do not prove actual loading. First-use model/role setup follows [onboarding](references/onboarding.md#configuration-check-every-skill-invocation). For backup locations, optional registry integration, and rollback behavior, see the [installation reference](references/installation.md).

## Usage

After installation, open your project in an app that loads the skill. Ask for work by name:

```text
Use cross-llm-pipeline to consult <registered participant> and finalize docs/plan.md.
```

```text
Use cross-llm-pipeline to plan and implement this feature.
```

On first use in each environment, the skill guides you through [onboarding](references/onboarding.md#configuration-check-every-skill-invocation). A single consultation needs participant settings. The full pipeline adds role assignments.

Before calling another LLM, the coordinating session explains the proposed workflow and asks for your approval. A configured activation condition does not authorize a model call. See [start approval](references/consultation.md#gate-0--mandatory-start-approval).

For named participants, aliases, and saved workflow profiles, see [configuration](references/configuration.md). These names must resolve to your registered models. To request onboarding again, ask to rerun onboarding, for example `파이프라인 재설정`.

To propose the workflow automatically for selected project changes, configure the project's activation conditions during onboarding. See [project instructions](references/onboarding.md#6-activation-conditions-and-project-instructions).

Delegated LLM work has no elapsed-time limit. You can explicitly cancel it. For cancellation behavior and input limits, see [execution boundaries](references/cli-adapters.md#execution-time-and-input-boundaries).

## Repository layout

Paths below are relative to this skill directory:

| Path | Purpose |
|---|---|
| [README.md](README.md) | English introduction, installation, and usage |
| [README.ko.md](README.ko.md) | Korean introduction, installation, and usage |
| [SKILL.md](SKILL.md) | Entry instructions, roles, workflow, approval gates, and prompt handoff |
| [references/onboarding.md](references/onboarding.md) | First-use setup and project activation conditions |
| [references/configuration.md](references/configuration.md) | Participants, aliases, profiles, and environment settings |
| [references/consultation.md](references/consultation.md) | Single consultations and start approval |
| [references/installation.md](references/installation.md) | Shared file installation, host links, and updates |
| [references/cli-adapters.md](references/cli-adapters.md) | CLI invocation and access limits |
| [references/validation.md](references/validation.md) | Review criteria, independence, and fallback |
| [references/artifacts.md](references/artifacts.md) | Plan and review records |
| [scripts/check-auth.py](scripts/check-auth.py) | Sanitized CLI authentication status checks |
| [scripts/install-links.py](scripts/install-links.py) | Installation preview, file deployment, host links, and checks |
| [scripts/run-reviewer.sh](scripts/run-reviewer.sh) | Reviewer invocation wrapper |
| [scripts/reviewer-runner.py](scripts/reviewer-runner.py) | Reviewer input checks and process cleanup |
| [scripts/run-implementer.sh](scripts/run-implementer.sh) | Implementer invocation wrapper |
| [scripts/codex-wait-loop.py](scripts/codex-wait-loop.py) | Codex execution and optional handoff/resumption |
| [evals/evals.json](evals/evals.json) | Evaluation scenarios |
