# CLI Adapters

Follow SKILL.md, Execution and prompt handoff, for execution limits and prompt content. Check each CLI's `--help` when adapting flags.
For CLI reviews, use `scripts/run-reviewer.sh` rather than invoking CLIs directly. The wrapper fixes the commands below
and uses a Python 3.9+ helper for process-group cleanup without execution time limits. It enforces recursion guards, before/after git snapshots, and secret checks.

## Delegation method

Resolve the execution method before Gate 0 and before CLI discovery or authentication. This rule covers review, implementation, QA, design, security, and research.

Use a fresh native agent when the participant uses the current harness and the same model. A request for the current model uses inheritance; do not launch the same CLI just to obtain a separate context. When matching an explicit registered model, verify identity rather than assuming it from the CLI name or a provider default. Keep unknown model metadata unknown. Respect the requested reasoning level and Hermes profile/provider/toolsets; a different profile is not the same environment.

A saved cli: codex, claude, agy, or hermes value does not by itself require a CLI process. Apply this rule to existing entries without rewriting saved configuration, and record the actual native/CLI method with participant identity in the run record. cli: session remains the current main, never a fresh reviewer. An explicit user request to use a CLI takes precedence.

Use the CLI route when native delegation cannot supply the requested fresh context, model/reasoning, role tools, or required access restrictions, or when the participant belongs to another environment. Explain the missing capability and the proposed method in Gate 0. Use only the approved method and call cap. A failed native invocation is unavailable, not permission to retry through a CLI automatically. A method change after approval follows consultation.md, Gate 0. Native delegation needs no separate CLI installation or login.

## Read-Only (Review/Design/Security/Research) — Wrapper Commands

```bash
# Claude Code
claude --permission-mode plan --model <model> --effort <level> -p < <prompt-file>

# Codex (explicit sandbox; defaults may vary with configuration/trust)
codex exec --sandbox read-only -m <model> -c model_reasoning_effort=<level> - < <prompt-file>

# Antigravity
agy --mode plan --sandbox --print-timeout 0 --model <model> [--effort <level>] -p "<prompt>"

# Hermes Agent (explicit profile/model/reasoning/toolsets; prompt from file)
hermes --profile <profile> --model <model> --reasoning <level> chat --oneshot -Q --query-file <prompt-file> -t <toolsets>
```

Notes:

- `agy -p` consumes the immediately following token as the prompt, so put flags before `-p`.
  Specify `--model`; without it a lightweight model may be selected.
- Headless agy (`-p`) may automatically deny file/shell/URL tools and exit successfully with no response.
  If files are inaccessible, use the minimal input fallback in SKILL.md, Execution and prompt handoff. Do not forbid file reads when passing readable repository paths.
- Some headless agy versions automatically approve plan reviews,
  so `--mode plan` alone may not guarantee read-only operation.
- Prompts passed as arguments can be mistaken for options when beginning with `-` and face length limits.
  Codex/Claude use stdin; Hermes uses `--query-file`. Only agy uses a `-p` argument.
- Hermes one-shot execution automatically passes interactive approvals, so flags do not guarantee read-only access.
  `-t` can restrict toolsets for an invocation.
  Restrict reviewer profiles to reading/search, and prohibit internal subagent delegation in the prompt too.
- The wrapper's before/after git comparison is therefore a practical safeguard. Stop on changes to HEAD, tracked files, or untracked contents.
  It cannot detect gitignored files (`.env`, build artifacts, etc.) or changes outside the repository.

## Native delegation

Start agents without the main's conversation context. Inherit the main model when requested; specify another model only when supported and selected. Disclose reasoning values the host cannot set or verify. Follow SKILL.md, No recursion, in the handoff; the CLI recursion environment guard does not apply to native agents.

Use the host's native agent/delegation tool: Codex's fresh-agent facility, Claude Code's Agent tool, or Hermes delegate_task. For other hosts, inspect available capabilities. A reviewer uses a non-editing agent type where supported; an implementer uses a write-capable type. Do not invoke another local CLI to simulate a supported native agent.

For reviewers, use the short handoff in SKILL.md with target paths, without the main's conclusions or earlier verdicts. Run scripts/run-reviewer.sh --snapshot before and after; stop and report changes as exit 3. The main does not change repository files during review.

For implementers, pass the approved plan, scoped files, acceptance criteria, and project-level implementer_access. Keep one writer: the main and other agents do not edit while the implementer works. No git writes without git_write approval; report blocked operations under `메인이 실행할 작업`. The main reviews HEAD, status, and diff before accepting results; do not treat planned source edits as reviewer violations. Require changed files, tests/results, and plan deviations.

Native agents use host permissions, not the CLI wrapper's OS isolation or audit guarantees. Do not grant extra access implicitly. If the host cannot meet required restrictions, select the main or an approved CLI route under Delegation method. Do not bypass native tool restrictions. Missing or failed results are unavailable. Follow SKILL.md for unlimited active execution and explicit cancellation.

## Execution Time and Input Boundaries

`run-reviewer.sh` uses `reviewer-runner.py` without an execution deadline. GNU timeout/external setsid are unnecessary. Missing/old Python fails before model invocation. After normal/error exits or explicit INT/TERM cancellation, clean remaining group members with TERM, up to 10 seconds of grace, then KILL and group-absence verification. Cleanup verification can take up to four additional seconds; these bounds do not interrupt an active LLM. Processes escaping with setsid cannot be guaranteed recoverable. Legacy `--timeout 0` is accepted; positive timeout values are rejected rather than silently re-enabling a limit.

AGY accepts a final prompt up to 65,536 UTF-8 bytes. Compare total argv/environment bytes (including NUL/pointers) against SC_ARG_MAX minus 32 KiB. Unavailable/insufficient budget means exit 2 before calling. Actual exec E2BIG means model not started, unavailable/4. Preserve full text/newlines; do not log prompt bodies/environment values. Dry-run uses the same argv/preflight path without model invocation.

## Waiting from the Main

Use the host's background/completion-notification mechanism when its foreground tool cannot wait for an unbounded delegation. Do not impose a wrapper, parent-process, watcher, or CLI print timeout to make it fit a foreground tool. Keep explicit cancellation available.

## Authentication checks

Before presenting Gate 0, the main checks every external CLI participant in the proposed run, including conditional reviewers and fallbacks. Recheck after resuming and when the executable, account, working directory, or Hermes profile/provider changes. Native session/subagent participants need no external CLI login. Keep required unavailable participants pending. Disclose omitted optional participants and preserve the required review composition under `validation.md`.

The main confirms status-query syntax with local `--help`. If unsupported or unverified, do not invoke the helper; record unknown. The helper executes the verified status command and does not discover CLI capabilities. From the target project root, use its resolved path:

| Service | Metadata-only query |
|---|---|
| Claude Code | `python3 "<skill-dir>/scripts/check-auth.py" --cli claude` |
| Codex | `python3 "<skill-dir>/scripts/check-auth.py" --cli codex` |
| Antigravity | `python3 "<skill-dir>/scripts/check-auth.py" --cli agy` |
| Hermes | `python3 "<skill-dir>/scripts/check-auth.py" --cli hermes --profile <profile> --provider <provider>` |

Use the same PATH, working directory, account, and profile/provider as the planned call. Normally omit --executable; if specified, it must resolve to that PATH's command -v result. Wrappers do not support a separate executable path. Resolve Hermes metadata under `configuration.md`, Participants and Name Resolution.

The helper emits only allowlisted fields. Keep status-query stdout/stderr private; never copy raw output, account identifiers, tokens, or keys into conversation or records. Do not read credential files. Record only the service/profile/provider, check method, time, status, and sanitized reason. This guarantee covers status probes, not all diagnostics from model-call wrappers.

Statuses are reported_signed_in, login_required, and unknown. They reflect local observations; model_access remains unverified until an approved call succeeds. AGY login --status documents exit 0 as signed in. A silent exit 1 does not distinguish logout from other errors and returns unknown. Conflicting login/logout evidence or unrecognized output also returns unknown. Read status, not just exit 0.

A local login_required result keeps that participant pending with its CLI login action. A later reported_signed_in result clears that local-only pending state. A real model-call authentication rejection cannot be cleared by a local query alone: do not retry until the user reports corrective action. Then recheck. reported_signed_in allows the next call within verified Gate 0 approval; login_required stays pending; unknown requires disclosure and approval under Gate 0. Preserve the failure and corrective-action record. Never log in, install credentials, automatically retry, or silently replace a model. Continue configuring other services. Distinguish authentication rejection from quota, model-permission, and network failures.

For unknown without an unresolved actual authentication rejection, disclose uncertainty in Gate 0 and proceed only within approval. Subscription answers, configured_modes, CLI installation, and local credential files are not model-access proof. Smoke calls require Gate 0. Follow `validation.md`, Reviewers Unavailable, when participants cannot be used.

Probe stdin is closed. Execution is limited to 15 seconds, followed by up to two seconds of TERM grace and two seconds of KILL verification for remaining group members. Output is captured in anonymous owner-only temporary files and discarded after parsing. These limits never apply to active LLM work. Python 3.9+ POSIX process groups cannot recover descendants that escape the group.

| Outcome | Status/reason and helper exit |
|---|---|
| Parent exits and group cleanup succeeds | Classify parent output; exit 0 |
| Query expires, cleanup succeeds | unknown / probe_timed_out; exit 0 |
| Executable unavailable | unknown / probe_unavailable; exit 0 |
| Group creation fails | unknown / group_start_failed; exit 1; CLI not started |
| Group cleanup fails | unknown / cleanup_failed; exit 1; discard positive status |
| INT/TERM | unknown / probe_cancelled; exit 130/143 after cleanup; cleanup failure takes precedence with exit 1 |

## Usage Queries

- Antigravity: `agy usage --json` (`remaining_fraction`, `reset_time`). Gemini and Claude/GPT use separate model groups.
  Check both `weekly` and `5h` for the target group; either zero means exhausted.
- Hermes: `hermes --profile <profile> usage --provider <provider> --json` fetches supported provider account limits without starting a model session. A failed fetch is not by itself proof of logout or exhausted quota.
- Claude/Codex: no separate quota query is established here. Infer quota exhaustion from invocation errors.

## Write (Implementer)

Resolve Delegation method first. Call CLI implementers through `scripts/run-implementer.sh`; native implementers follow Native delegation. It fixes access options, runs access preflight, guards recursion, and waits without an execution time limit.

```bash
scripts/run-implementer.sh --cli <environment> --model <model> --reasoning <level> --prompt-file <file> --out <report-file>
```

Map project `implementer_access` to the options below. Do not pass permissions absent from configuration.

| Configuration | Wrapper option | What Codex opens |
|---|---|---|
| `network: true` | `--network` | All networking (local TCP/Unix sockets/external Internet) |
| `probe_tcp` | `--probe-tcp <host:port>` (repeat) | Only tests connectivity; does not grant it |
| `writable_paths` | `--writable-path <directory>` (repeat) | Writes to that directory |
| `git_write: true` | `--git-write` | `.git` writes |

- Even if global Codex configuration grants full access, the wrapper explicitly narrows it to `workspace-write`. Do not call `codex exec` directly.
  Codex `workspace-write` also permits temporary directories (`/tmp`, `$TMPDIR`) outside the workspace.
- After changing permissions, run `--check` with the same options first. This does not call a model.
- The wrapper rejects access options for Claude Code/Antigravity/Hermes because individual permission grants are unverified.
  They cannot be guaranteed to block outside access like Codex. Give Hermes implementers a profile separate from reviewers.
- Do not use permission-bypass flags (`--dangerously-skip-permissions`, `danger-full-access`, etc.).

Include the approved plan path, change scope, acceptance criteria, opened permissions, no-commit rule (unless `git_write`), report fields, and this instruction in implementer prompts:
"Do not bypass permission blocks. List unexecuted commands and reasons under `메인이 실행할 작업` in the completion report."

The main must not blindly execute listed commands. Verify plan scope first, execute, and return results in a new invocation.
Do not put DB credentials in prompts; use the project's existing environment configuration.

### Codex Long-Command Handoff

Codex implementers use the Python 3.9+ standard-library supervisor (`scripts/codex-wait-loop.py`). **Synchronous execution is the default; handoff-instruction injection and automatic resumption require explicit `--wait-loop`.** Model, delegated-command, and resumed execution have no elapsed-time limit. Legacy --timeout accepts only 0.

- `--live-log <file>`: accumulate JSONL events while running; inspect with `tail -f` in another terminal. Final `--out` contains only the audit header and last response. These paths and the prompt path must differ.
- `--max-resumes <N>`: cap automatic resumptions after delegated commands (default 8; 0 prohibits delegated commands).
- `--wait-loop`: explicitly enable handoff injection/delegated commands/resumption. Select only when cost/time benefits have been verified for the task.
- `--no-wait-loop`: explicitly select the default synchronous mode without handoff injection. Keep group cleanup/git checks. Combining with `--wait-loop` is a usage error (exit 2).

Only with explicit `--wait-loop`, the supervisor instructs the model to hand off commands expected to take 120+ seconds via `next_cmd.json` with `cmd`, `label`, and optional `cwd`, then return exactly `상태: 대기(핸드오프)` in the **final response**. A commentary-only header or empty final is invalid; original completion formats such as JSON apply only to completion turns. Do not execute inconsistent headers/request files. Consume validated requests before execution and pass exit status/elapsed time/log path/a tail of at most 8KB/40 lines to `resume` in the same thread. An intermediate handoff is not completion. Preserve the two-same-error failure limit and permission-block reporting rules.

This explicitly enabled headless handoff uses its own waiting mechanism: do not nest `codex-queue-wakeup`. For long commands directly run by the main Codex app/TUI, use codex-queue-wakeup only when installed. Otherwise use the host's available background/completion mechanism without an execution deadline. The main's wait for wrappers follows its host's background/completion-notification mechanism too.

**Permission guarantee:** initial `exec`, delegated `sandbox`, and `resume` share OS file/network isolation settings. Delegation bypasses Codex's internal `execpolicy` decision path. `codex execpolicy check` exists but cannot establish complete policy equivalence for arbitrary shell strings. Minimal forbidden-pattern checks are supplementary and do not cover `git -C ... push`, variables, or scripts. For strict project command policies, disable handoff and have the main review/execute. `--network` opens the external Internet too.

Read temporary handoffs using retained directory FDs, symlink rejection, and regular-file/owner/64KB checks. Create logs exclusively with mode 0600 in a separate 0700 directory; diagnose through final-header `log_dir` (temporary logs may be OS-cleaned). At every stage, clean remaining same-group children before proceeding, regardless of normal/error/signal exit. Children leaving the group with `setsid` cannot be guaranteed recoverable. Check unauthorized git changes at every stage and stop with `exit 3`; invocation/protocol/resume-cap failures yield `unavailable` and `exit 4`.

## QA (Test Execution)

Request test execution through a read-only call and explicitly prohibit source edits.
Test outputs/cache files may trigger wrapper change detection,
so prefer main-run tests with results passed to QA for judgment only. CLI QA judgment still must not bypass Gate 0 or the reviewer wrapper.

## Hermes Profiles

Prefer prepared per-role profiles (for example `reviewer`, `researcher`, `qa`, `implementer`).
Profiles separate models/reasoning/toolsets/memory and avoid repeatedly passing long option lists.
When no profile exists, specify wrapper options (`--profile`, `--model`, `--reasoning`) for the invocation,
and record actual values at the top of the review artifact. The wrapper does this automatically.
