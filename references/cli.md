# Calling another LLM

Run the commands from the project root. `<skill>` is the folder this skill is installed in, and `<CLI>` is `claude`, `codex`, `agy` (Antigravity), `hermes`, or `opencode`. Python 3.9 or later is required.

## Which way to call

| Situation | Method |
|---|---|
| Same model as the current environment, and a new session, the reasoning level, and the access can all be matched | New subagent |
| Anything else | CLI call with the scripts below |
| The implementer's access limits must be enforced | Codex CLI through `run-implementer.sh`. If Codex is not available, ask the user whether the main should do that work. |

If the user names a CLI, use it. Do not switch from a failed subagent to a CLI without approval. Always go through the scripts instead of running a CLI directly.

## Check

```bash
python3 <skill>/scripts/runner.py check --cli <CLI> [--profile <Hermes profile>]
```

It shows the executable and version to be used, login (`ok`, `required`, or `unknown`), a newer version (`none` means up to date), and the models and reasoning levels to choose from. No model is called. Raw status output can contain an email address, so do not run those commands yourself and copy the output into the conversation.

- **Codex:** the newer of the terminal's Codex and the one inside the ChatGPT app is used, for listing models, checking access, and calls alike. The terminal's `codex` is not changed.
- **Antigravity:** there is no command that only checks for updates. `agy update` updates right away, so do not use it as a check.
- **Hermes:** choose a profile with `hermes profile list`; without one, `default` is used. The script reads the provider from the profile. `fallback` lists the models Hermes switches to by itself when the chosen one fails. `hermes model` changes the default model, so do not run it.
- **OpenCode:** the list shows OpenCode's own picks with descriptions: the OpenCode Go plan's models if its key is stored (`opencode_go`), otherwise OpenCode Zen's models (only free ones unless a Zen key is stored; both lists if login could not be read). `more` counts the rest by provider; use one only if the user names it. Models are `provider/model`, such as `opencode-go/deepseek-v4.1-flash`, and reasoning levels come from OpenCode's model cache. **If the user wants Go and `opencode_go` is `no key`, ask them to log in first with `opencode auth login` and choose OpenCode Go, then check again.** A stored key does not prove the plan is active; the test call shows that. `login` is `ok` if any provider has stored credentials. A newer version is looked up in OpenCode's latest GitHub release. `opencode upgrade` updates right away, so do not use it as a check.

## Asking for a review

```bash
<skill>/scripts/run-reviewer.sh --cli <CLI> --model <model> [--reasoning <level>] \
  [--profile <Hermes profile>] [--target <path>] [--read-path <path>] --prompt-file <prompt> --out <result file>
```

Leave out `--reasoning` if the model name already contains the level. OpenCode ignores a level its model does not have, so the script refuses one that the model cache does not list for that model, and any level for a model the cache does not know. OpenCode's own `model#level` form works too.

Keep the prompt and result files in a temporary folder outside the repository. Each CLI also reads the project's instruction files, such as `AGENTS.md`, by itself, so count them as sent. If another session edits the same repository during a review, that counts as a change too. For a Codex or OpenCode review, which cannot write (except through MCP servers set up in Codex), `--target` (repeatable) names the files and folders under review: the script then stops only if those change, and notes other changes at the top of the result. Each must be something git sees, so it refuses an ignored file, a path inside a submodule, or a different letter case. The script adds each CLI's read-only options and compares the git state before and after. Outside a git repository, say that changes cannot be detected, and use `--allow-no-git` only if the user agrees.

| CLI | Good to know |
|---|---|
| Claude, Codex | They read the files at the paths in the prompt. |
| Antigravity | A refused shell command can end the answer empty, so the script adds "do not run shell commands, use file tools only" to the prompt, for implementation too. It cannot run `git diff` either, so **put the diff in the prompt for a code review.** Prompts are limited to 64 KB, including that sentence, for both review and implementation. **Reading a file outside the working folder is refused:** run without a screen, it cannot ask for permission, so it refuses and the answer ends empty. So the script passes, for each call, a setting that allows reading the repository root only, and the allow list in Antigravity's global settings is not used. Open a path outside the repository that the prompt names with `--read-path <path>` (repeatable; a folder covers everything inside it), and list it under access in the start approval. This applies to review and implementation alike. Do not edit the global settings or use `--dangerously-skip-permissions` to get around it. `--target` is not accepted. |
| Hermes | It reads the files at the paths in the prompt. It has no read-only option, and its file tools can also write, so the script adds "do not change any file" to the prompt and relies on the change check. The shell and MCP are off, so **put the diff in the prompt for a code review.** For a profile with `fallback` models, the script refuses the call. Name those models in the start approval, and add `--allow-fallback` only if the user agrees. This applies to implementation too. |
| OpenCode | The script defines its own review agent for each call. It can read files and run only these exact commands: `git diff` and `git diff --cached`, each also with `--stat`, `git diff HEAD`, `git diff HEAD --stat`, `git status`, `git status --short`, `git log --oneline -20`, `git show HEAD`, and `git show --stat HEAD`. Any other argument is refused, because a pattern would also let through quoted options that write files or read outside the repository. **For a diff against an older commit, put it in the prompt.** It cannot open `.env` files, but their contents can still appear in search results or `git diff` output when git does not ignore them. The project's OpenCode settings, including plugins and extra instructions, are off for reviews, so the script tells the reviewer to read `AGENTS.md` itself and lists the allowed commands. Writing, other commands, MCP, the web, subagents, and files outside the working folder are blocked, even if the project's `opencode.json` opens them. It reads the files at the paths in the prompt and can run `git diff` itself. Each call starts its own server and is saved as an archived OpenCode session. |

For a required kickoff first line, in a review or an implementation, open the root folder its file depends on with `--read-path` on Antigravity (for pustack, the package root). On OpenCode, put the file's content in the prompt instead.

Put this sentence in the limits of every review prompt:

> Do not create, edit, or delete any file, including temporary files outside the repository. Use only tools that read; if you use any other tool, say which and why. Read a path outside the project only if this prompt names it, and report how you read it. If a check would need to write output, mark it NOT RUN and say what you would run.

If a prompt is too large, do not cut it; ask whether to split the scope. More calls need approval again.

**Reviewing with a subagent:** do not pass on the earlier conversation, and use a type that cannot edit if there is one. Compare the output of `<skill>/scripts/run-reviewer.sh --snapshot` before and after, and stop if it differs. Outside a git repository, get agreement as above and skip the comparison.

## Asking for an implementation

```bash
<skill>/scripts/run-implementer.sh --cli <CLI> --model <model> [--reasoning <level>] \
  [--profile <Hermes profile>] [--read-path <path>] --prompt-file <prompt> --out <report file>

# Check access only (no model is called)
<skill>/scripts/run-implementer.sh --cli codex --check [access options]
```

It runs only in a git repository. By default Codex can write only to the working folder and temporary folders. **During an implementation its network is open, including the internet;** say so in the start approval. Add only the access that is needed.

| Setting | Option | What it opens |
|---|---|---|
| Connection test | `--probe-tcp <host:port>` | Nothing more. Checks that the address is reachable. |
| Folder | `--writable-path <folder>` | That folder. `~/` is allowed. |
| Git data | `--git-write` | Commit history, git settings, and hooks. |

- Access options and `--check` work with Codex only. Other CLIs can implement, but nothing guarantees that they stay inside the folder, and their network should be treated as open too. Say so in the start approval.
- OpenCode's implementer cannot use file tools outside the working folder, subagents, or questions to the user. Its shell, MCP, and the web stay open.
- The limits cover the commands Codex runs. They do not cover MCP servers set up in Codex.
- Never use options that open everything, such as `danger-full-access` or `--dangerously-skip-permissions`.
- Put the path of the confirmed plan, what may be edited, the acceptance criteria, and the access opened in the prompt, along with this sentence:

> If access limits block something, do not work around them; list the commands you could not run and why at the end of your report. You may read a path outside the working folder only if this prompt names it; report how you read it.

The main runs a command the implementer listed only after checking that it is within the plan. Never put database credentials or secrets in a prompt.

## Results and failures

| Exit code | Meaning | What to do |
|---|---|---|
| 0 | Done | Read the result and judge it. |
| 2 | Bad option or input, a call from a called LLM, or a secret in the prompt | No model was called. Fix the option or input and run again. Remove the secret, or ask the user if that is not possible. **If a called LLM made the call, stop.** |
| 3 | Files changed during a review (with `--target`, files under it), or changes could not be checked | **Stop.** Show what changed and do not revert it. |
| 4 | The call failed, was cancelled, or the answer was empty | Give the reason and let the user decide. After an implementation, look at the remaining changes first. |
| 5 | The access check failed | Implementation did not start. Give the reason, and get approval again to change access or who implements. |

- When Codex stops because the model is at capacity, `--retry-capacity <most calls>` makes the script call the same model again, for reviews and implementations. It waits 1 minute, or 30 minutes if the call ended within 5. It stops after three such quick endings in a row, at the limit, on any other error, or if files changed during a review (with `--target`, files under it). Use it only if the user approved that number of calls, and run it in the background. Each call is a new session, so tell an implementer in the prompt to check what is already done and continue from there.
- If Antigravity is refused a path it was not allowed to read, the script says "read permission refused" with exit code 4. If the path was needed, call again with `--read-path` after the user approves; otherwise take the path out of the prompt.
- Tell login, used-up quota, a refused model, and network errors apart. For login or a refused model, check that AI again.
- The first line of the result file holds the CLI, version, model, reasoning level, number of calls, and exit code. If it differs from the exit code the script returned, trust the script.

## Limits

- The check for changes during a review misses files ignored by git and changes outside the repository.
- Child processes are cleaned up when a call ends or is cancelled, except those that detached themselves.
- The block on further calls does not reach commands that Hermes runs during an implementation. Only the sentence in the prompt stops it.
- The scripts' access limits and block on further calls do not apply to subagents.
- An OpenCode review is limited by OpenCode's own permission rules, not by an operating-system sandbox. Review a repository you do not trust with Codex.
- Git commands a reviewer may run still follow the repository's own git settings, such as diff programs, except the file monitor, which is turned off. In a partial clone they do not fetch missing objects.
