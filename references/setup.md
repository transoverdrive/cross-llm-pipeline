# Project setup

Each project has its own settings, saved in `AGENTS.md` at the project root. Do not bring in another project's settings or use them as shared defaults.

| Situation | Steps |
|---|---|
| No settings, or "set it up" | Question 1 → question 2 → check → save |
| Only other environments are set up | Question 2 → check → add a row for the current environment |
| "Reset the pipeline" (파이프라인 재설정) | Show the current settings and ask what to change → check only the changed AIs, models, reasoning levels, and access → save |
| Consultation without settings | Check only install, login, and updates of the AI to call → start approval. Save nothing. |

If the user only asked for setup, save and stop there.

If there is an old `.cross-llm-pipeline.yaml`, ask once before the questions whether to move it to this format. Do not delete the old file until the new settings have worked once.

## Question 1. How would you like to use this in this project?

| Choice | What happens |
|---|---|
| A. Consultation only | Get another LLM's opinion on plans and documents. |
| B. Get reviews (recommended) | The main plans and implements. Another LLM reviews the plan and the code. |
| C. Hand off implementation | The main plans and another LLM implements. New sessions separate from the author review the plan and the code. |
| D. Describe it yourself | Write the order you want in your own words. |

For D, show a short summary of the order and ask only about what is missing or unclear. If it conflicts with "Always" in `SKILL.md`, say so before saving.

## Question 2. Does this setup look right?

First use the check command in [cli.md](cli.md) to see which AIs are installed and logged in and which models they offer. Then show a recommended setup in **one table** and ask only for corrections.

> You are in Claude Code. This is the recommendation for getting reviews.
>
> | Job | AI | Model | Reasoning |
> |---|---|---|---|
> | Plan and implementation | This session | Current model | Current setting |
> | Plan review | Codex | `<model>` | high |
> | Code review | Codex | `<model>` | high |
>
> Tell me what to change. If you confirm, I will make 1 short test call to Codex and then save.

- Recommend only AIs whose login is confirmed. Include an "unknown" one only if the user wants it.
- Prefer reviewers from a different family than the author. If there is none, recommend a new subagent with the same model and say it may miss the same problems.
- Recommend each AI's **most capable general-purpose model** with `high`. Mention it if higher levels exist.
- Do not write model names from memory. Read the descriptions in the list, and suggest an update if the first model is described as a previous generation. If there is no list, confirm values found in `--help` with the user.
- Turn short names such as "mid" into the exact model and reasoning level and show them.

### Only when handing off implementation

If another LLM will edit repository files, say that the implementer's network is open, including the internet (for a CLI other than Codex, treat it as open), and ask once whether it needs the access below. Keep everything below closed if there is no answer. If the main can do that part instead, suggest that first.

| Need | What to say |
|---|---|
| Writing outside the working folder | Open only the narrowest folder needed. |
| Git data | Commit history and git hooks could be changed too. |

Connecting to a database or local server needs no access setting, because the network is already open. Use development databases only. Get the address and port; for a Codex implementer, check with `--probe-tcp` that they are reachable.

Limiting access item by item works **only with the Codex CLI.** Say that limits do not apply when another AI or a subagent implements, or to MCP servers set up in Codex. If any access option is used, check the access with `run-implementer.sh --check` before saving.

## Checking the AIs to be used

Once the setup is decided, check all of them before saving. Reuse results of 1 to 3 from before question 2, and check again only AIs that were added or fixed. Leave out the current environment and its subagents.

| Order | Check | If there is a problem |
|---|---|---|
| 1 | Installed | Explain how to install it, or change to another AI. |
| 2 | Logged in | Give the login command. The user logs in. |
| 3 | Updates | Show the current and new version and ask whether to update. |
| 4 | Test call | Show the error and let the user choose to update, change the model, or leave it out. |

Use the check command for 1 to 3. For 4, have `run-reviewer.sh` get just "OK" as an answer. Make **one call for each different CLI, profile, model, and reasoning level**, and only one for the same combination. Say which calls and how many in question 2 or the reset, and make them once the user confirms the setup. Run it in a new empty temporary folder with `--allow-no-git`, so that no project content is sent. A consultation without settings skips this, because the real call is the test.

- **An AI counts as usable only after its test call succeeds.** With an old CLI, a model can be refused even when login is fine.
- Never update or log in automatically. If a newer version exists but the test call works, just mention it and continue.
- Check only the fixed AI again. Remove or replace an AI that could not be fixed before saving.
- Results differ by computer, so do not save them in `AGENTS.md`. From the next run on, check again only an AI that failed because of login or a refused model.

## Saving

Show the final text and get approval. Add or change only the `## cross-llm-pipeline` section of `AGENTS.md`, leaving everything else and the rows of other environments alone. If a new way of working conflicts with another environment's row, delete that row with approval and decide it again when that environment is next used. If the file does not exist, say that it will be created. If `AGENTS.md` is a link to somewhere outside the project, do not write to it; tell the user.

```markdown
## cross-llm-pipeline

Use these settings only when the user asks for the pipeline or to consult another LLM.

- Way of working: the main plans and another LLM implements. New sessions review the plan and the code.
- Consultation partner: `<name to call it>` = Antigravity `<model>`

| Main environment | Implementation | Plan review | Code review |
|---|---|---|---|
| Claude Code | Codex `<model>` high | Codex `<model>` high | New subagent |
| Hermes(oracle) | Codex `<model>` high | Claude `<model>` high | Claude `<model>` high |

- Access for Codex implementation from Claude Code: write `~/.cache/example`
```

This is an example of C. Write what question 1 settled as one sentence in the way of working, in the user's language. For A, write only "consult other LLMs only" and the partner, without the table. For D, rename the columns if needed.

- Write the exact model name the CLI takes. If it contains the reasoning level, do not repeat the level.
- Write Hermes as `Hermes(profile)`, with one row per profile.
- All environments share the way of working. Who implements in the table must match it.
- Say which environment's implementer the access is for. Do not carry old access over to a new implementer.
- Never write account details or secrets. Write the home folder as `~/`. Say that this file may be shared through git.
- If the user wants the pipeline suggested automatically for certain work, put the condition in the first sentence and check that the current tool reads `AGENTS.md`.
