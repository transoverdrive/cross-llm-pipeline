# cross-llm-pipeline

English | [한국어](README.ko.md)

**A skill that lets the AI coding tool you are using hand reviews and implementation to other AIs.**

While working in Claude Code, you can have Codex review a plan, hear what Gemini thinks, and let Claude finish the work. There is no copying between windows.

```text
You     Settle this plan with Codex.

Claude  I'll ask Codex (GPT-6.3 Astra, high) to review docs/plan.md once.
        Codex only reads; I'll revise the plan. Shall I start?

You     Yes.

Claude  Codex raised 3 issues.
        I worked 2 into the plan and left out 1 that was already covered.
```

## Why use it?

An AI rereading its own plan or code tends to repeat the same assumptions and miss the same problems. Asking another AI helps, but you have to explain the background and carry the answers back every time.

This skill does that for you. **The AI you are talking to runs the process**, tells the other AI which files to read and what to judge, and sorts out the results.

## What you get

- **Everything in one place.** Plans, reviews, and implementation results all come back to your conversation.
- **Fresh eyes.** Reviewers work in a new session that has not seen your conversation and judge from the files.
- **It asks first.** You see which AI will do what, and nothing is called until you approve.
- **One AI edits at a time.** If repository files change during a review, it stops and tells you.
- **Your existing accounts.** It uses the CLIs you are already logged in to, so this skill needs no API keys of its own.

## When to use it

| What you want | Say something like |
|---|---|
| A second opinion on a plan or document | "Talk this design over with Gemini" |
| Another AI to review your work | "Build the login feature with the pipeline" |
| Another AI to implement | "You plan it and have Codex implement it" |
| Your own order | "Have Codex draft it, you revise it, then get a final review from Gemini" |

For one-line edits and quick questions, it is faster without this skill.

## Supported tools

Claude Code, Codex, Antigravity CLI (Gemini), Hermes Agent, OpenCode

Start the conversation in one of them and call the others from there. OpenCode can be called from the others; starting a conversation in OpenCode has not been tested. The tools you call need their CLI installed and logged in. Starting from Antigravity CLI requires version 1.5.16 or later.

## Getting started

### 1. Install

You need Python 3.9 or later. To hand off implementation, the project must be a git repository. Reviews also work without git, but file changes cannot be checked.

Paste this into the AI tool you use (Claude Code, Codex, Antigravity CLI, or Hermes Agent). The same request also updates an existing installation.

```text
Install or update the cross-llm-pipeline skill from
https://github.com/transoverdrive/cross-llm-pipeline.

1. Check that python3 is 3.9 or later and that git is available.
   Clone the repository into a new temporary folder.
2. See which of claude, codex, agy, and hermes are installed, and ask me
   which of them I start conversations in.
3. In the cloned folder, run python3 scripts/install.py with one --host for
   each chosen tool (claude, codex, antigravity, hermes). This only shows the
   changes. Explain them to me.
4. When I approve, run the same command with --apply. If it said existing
   files are in the way, also add --replace-with-backup and tell me where the
   backup is.
5. For each linked Hermes profile, check that skills.external_dirs in its config.yaml
   includes that profile's skill-set folder. If it does not, show me the change
   and make it only if I approve.
6. Delete the temporary folder and tell me what was installed.

Do not call any models, log in, or change any other settings.
```

When it is done, open a new conversation so the tool finds the skill.

You only need to choose the tools you start conversations in. A tool you only call from another one needs nothing installed. Hermes is linked to its default profile (`~/.hermes`). To use the skill in another profile, add something like "Also link the Hermes profile work." to the request.

### 2. Set up your project

Each project is set up separately. You can skip this if you only want consultations. Open a new conversation in the project and say:

```text
Set up cross-llm-pipeline.
```

There are two questions.

1. **How would you like to use this in this project?** Choose consultation only, getting reviews, or handing off implementation, or describe the order you want.
2. **Does this setup look right?** It checks which AIs and models you can use and recommends a setup. Just say what to change.

Once you decide, it checks that the AIs are installed, logged in, and up to date, and makes one short test call for each combination of tool, model, and reasoning level you chose. If something is wrong, it tells you how to fix it. Updating and logging in are up to you.

Both answers are saved in that project's `AGENTS.md`, so every project can work differently. When you first open the same project in another tool, only the second question is asked again.

## Using it

After setup, just ask in your normal conversation. There are no commands to memorize.

### Consult another AI

```text
Settle docs/plan.md with Codex.
Ask it to look for anything missing on security.
```

1. You see what will be sent to which model, and approve it.
2. The other AI reviews the document in a new session.
3. The AI you are talking to judges the comments, revises the document, and tells you what it left out and why.

It does not start writing code.

### Take a feature from start to finish

```text
Build the password reset feature with cross-llm-pipeline.
```

| Step | What happens | What you do |
|---|---|---|
| 1. Plan | The AI you are talking to writes the plan and acceptance criteria. | Say what you want. |
| 2. Start approval | It shows the AIs to call, the order, their access, and the maximum number of calls. | **Approve it.** |
| 3. Plan review | Another AI reviews, and the AI you are talking to revises the plan. | **Confirm the plan.** |
| 4. Implementation | The one AI you chose writes the code. | Wait. |
| 5. Code review | A session separate from the implementer looks at the changes and test results. | Wait. |
| 6. Wrap-up | It sums up the result and any open problems. | **Check the result.** |

### Do it differently this time

Just say so. Your saved settings stay as they are.

```text
Have Codex implement it this time.
Have Gemini review the code too.
Skip the plan review.
```

### See or change the settings

```text
Show me the current pipeline settings.
Reset the pipeline.
```

You can also edit the `cross-llm-pipeline` section of the project's `AGENTS.md` yourself.

### When something goes wrong

| Situation | What happens |
|---|---|
| You are logged out or out of quota | It tells you why it failed and asks whether to use another model. It never switches on its own. |
| Files change during a review | It stops and shows you what changed. It does not revert anything on its own. |
| You want to stop | Use your tool's stop button or Esc. Files changed so far stay as they are. |

## Good to know

- Calling another AI uses your quota for that service. You see the maximum number of calls before it starts.
- The contents of files needed for a review are sent to that AI service.
- Reviewers are asked to read only, and file changes are checked, but **this is not full isolation.** Changes to files ignored by git or outside the repository are not detected.
- A Codex implementer's network is open during implementation, **including the internet**. Limiting an implementer's folder and git access item by item works only with Codex, and does not cover MCP servers you have set up in it.

For details, see [process and rules](SKILL.md), [setup](references/setup.md), and [CLIs and access](references/cli.md).

## License

[MIT](LICENSE)
