# Shared Installation and Per-Harness Links

Expose this bundle as one skill. Keep the development/release source separate from the installed files. The installer copies the approved skill files and both README translations into one shared installation; selected hosts use that installation.

## Installation Structure

```text
development checkout or extracted release/  → installer copies release files
~/.agents/skills/cross-llm-pipeline/          ← real shared installation
    ├── SKILL.md / README.md / README.ko.md  ← regular files
    ├── references/ / scripts/ / evals/      ← real directories and files
    ├── .source.json                        ← origin and installed-file hashes
    └── FEEDBACK.md                         ← preserved local feedback
~/.claude/skills/cross-llm-pipeline          → shared installation
~/.hermes/profiles/<selected profile>/skill-set/cross-llm-pipeline → shared installation
```

Codex discovers the real directory in .agents/skills; no separate Codex link is needed. With --host codex, the installer backs up and removes an old .codex/skills/cross-llm-pipeline entry during migration. Hermes loads selected profiles' skill-set links; the default-profile path is ~/.hermes/skill-set. The installer checks that skills.external_dirs includes that directory.

All installed payloads are real files. The development checkout can move or disappear without breaking the installation. Source edits do not change the installed version until the installer runs again. Claude and Hermes share the installed files, keeping references inside the resolved skill root. For optional feedback integration, follow SKILL.md, Auto Retrospective.

## Preview, Check, Apply

Choose only the apps you use with `--host`. Without `--host hermes`, the installer does not read Hermes profiles, registries, or YAML, so PyYAML is not required. When selecting Hermes, use an installed instance with existing profiles. Explicitly selected missing profiles or invalid loading configuration remain errors.

A profile registry is optional and used only when you pass `--mounts <file>` with `--host hermes`. The path must be nonempty and valid. Selected named profiles and this skill must be registered; the default profile does not require registry membership. Without this option, registration checks are skipped with a warning. No parent directories are searched.

A selected named profile needs a map in profiles, even when the skill is listed in common. This registry example registers reviewer and the common skill. Alternatively list the skill in that profile’s owned or refs list. Explicit path options reject empty values.

```yaml
common: [cross-llm-pipeline]
profiles:
  reviewer: {}
```

A new FEEDBACK.md uses a built-in heading. To reuse a shared format, pass `--feedback-template <file>`. Preview reads that file only when a new log is needed and reports unreadable input. Existing feedback is preserved without reading a template. If a managed entry has lost its log, preview warns and `--apply` restores only that file.

Run the installer with Python 3 from the external release/source directory. Script paths below are relative to that directory. When invoking an installed copy of the installer, pass --source-root pointing to an external release.

```bash
# Default: preview only, without changing files/configuration/links.
python3 scripts/install-links.py --host codex --host claude --host hermes --hermes-profile reviewer

# Check filesystem links only; this does not prove actual discovery/loading.
python3 scripts/install-links.py --host codex --host claude --host hermes --hermes-profile reviewer --check

# Apply only after deployment gates and review of the preview.
python3 scripts/install-links.py --host codex --host claude --host hermes --hermes-profile reviewer --apply
```

- Repeat `--host` and `--hermes-profile` as needed. Explicitly select Hermes profiles; do not automatically link all profiles. Choose default with `--hermes-profile default`. Multiple-profile example: `--hermes-profile reviewer --hermes-profile builder`.
- `--home`, `--hermes-home`, `--source-root`, `--mounts`, and `--feedback-template` select explicit alternate/test paths. Link only existing Hermes profiles; do not create profiles.
- Do not automatically edit configuration or the mount registry. The installer also leaves project AGENTS/model configuration untouched.
- Do not overwrite another copy/link at a target. After preview, replacement requires `--replace-with-backup`. Preserve backups outside discovery roots at `~/.local/state/cross-llm-pipeline/backups/<id>/`. Preserve existing shared-installation feedback.
- On intermediate failure, roll back this run's copied installation, host links, and backup moves. Leave other skills unchanged. Reject symlinked parents and profile traversal names. This is not an OS permission boundary against concurrent filesystem replacement by the same user.
- Refuse `--apply` for a source titled KO draft or carrying `DEPLOYMENT_HOLD`. This check does not replace content audit or authenticate user approval.

For profile-local Hermes links, the selected profile's config.yaml must load its skill-set directory:

```yaml
skills:
  external_dirs: [skill-set]
```

The installer checks this setting but does not edit it. Hermes profile links point to the shared installation, whose references are real files within that directory. Verify the actual loader when other search directories can take precedence.

## Post-Installation Checks

1. Use `--check` to verify installed-file hashes and host link targets against the release source.
2. Verify actual `cross-llm-pipeline` discovery and instruction/reference loading in each harness. Start a new session if list refresh requires it. Do not advertise unverified slash syntax.
3. Verify script paths/forwarded options with dry-run/fake CLI without model calls. Actual model smoke tests require Gate 0 approval.
4. Check project AGENTS activation conditions and model/role settings per project. Do not repeat installation; configure each project. Reuse valid configuration/approval.

Installation, discovery, content loading, and requested execution are distinct results. `filesystem_ready` alone does not prove harness support. The installer's `loader_verified` always remains false; record actual observations separately.

## Feedback and Updates

For optional feedback integration and log location, see SKILL.md, Auto Retrospective. Edit and validate the development source, then reinstall the release with --replace-with-backup. The installer backs up the old installation, replaces its payload, removes obsolete release files, and preserves FEEDBACK.md. It detects installed-file drift and never silently overwrites it. Do not copy feedback or checkout metadata into a release.

## GitHub Distribution

Publish SKILL.md, README.md, README.ko.md, references/, scripts/, and evals/ at the standalone repository root. Publish the same files in tagged release archives. Exclude local installation metadata, feedback, and author-specific verification material.

Download a tagged release or clone the repository outside ~/.agents/skills/cross-llm-pipeline, then run this same installer. Clone the v0.7.0 release:

```bash
git clone --branch v0.7.0 "https://github.com/transoverdrive/cross-llm-pipeline.git" "$HOME/.local/share/cross-llm-pipeline/source"
cd "$HOME/.local/share/cross-llm-pipeline/source"
python3 scripts/install-links.py --host codex --host claude --host hermes --hermes-profile default
python3 scripts/install-links.py --host codex --host claude --host hermes --hermes-profile default --apply
```

Choose only installed apps and existing Hermes profiles. Installation does not install those CLIs, log in, or call models. Hermes selection requires PyYAML and the loader configuration above. For an update, obtain the chosen release in the external source directory, review the preview, then apply with --replace-with-backup. Keep the external source separate from the installation; do not use the installed directory as its own release source.
