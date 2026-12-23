---
name: cross-llm-pipeline
description: "Use to have another LLM review, implement, or discuss work from inside the current AI coding tool. Use only when the user says cross-llm-pipeline, asks for a specific LLM to review, implement, or discuss this project's documents or code, or project instructions name this skill. Always get approval before calling another LLM. Do not use for questions unrelated to the project, ordinary code review, or requests that name another skill. Triggers - cross-llm-pipeline, 파이프라인으로 진행해줘, Codex와 상의해서 확정해줘, 제미나이에게 이 계획 검토받아줘, 파이프라인 재설정"
---

# Cross-LLM Pipeline

The session talking with the user is the **main**. It runs the work and makes the final judgment. Every other LLM starts in a new session, does one assigned job, and ends.

- First use, changing settings, checking the AIs to be used: [references/setup.md](references/setup.md)
- Call commands, access, failure handling: [references/cli.md](references/cli.md). Read it before calling another LLM.

## Starting

Look for the `## cross-llm-pipeline` section in `AGENTS.md` at the project root.

| Request | What to do |
|---|---|
| Consultation only | Follow "Consultation" below. No settings are needed. |
| The saved way of working is "consultation only" | Treat it as configured even without a table of environments. Follow "Consultation". |
| The current environment has a setup | Follow the saved way of working. |
| Otherwise, no section or no setup for the current environment | Set it up first with `setup.md`. |

Anything the user asks to do differently applies to this request only; do not change the settings. If a consultation-only project gets an implementation request, ask whether to do it just this once or change the settings.

## Full process

1. **Plan:** the main agrees on a plan and acceptance criteria with the user. Do not continue without acceptance criteria.
2. **Start approval:** get it as described in "Start approval" below.
3. **Plan review:** reviewers read the plan and comment. The main revises the plan with the comments that hold up. **Implement only after the user confirms the plan.**
4. **Implementation:** only the main or one chosen implementer edits code.
   - First check `git status` and record the current commit. If there are existing changes, agree with the user on how to tell them apart.
   - The implementer reports the files changed, tests run and their results, departures from the plan, and anything access limits prevented.
5. **Code review:** a session separate from the implementer reads the plan, the diff, and the test results. Put the commit from just before implementation and the test results in the prompt. Errors, data loss, security problems, and missed acceptance criteria must be fixed; the main judges the rest. Whoever implemented makes the fixes. Fix and re-review at most twice, then ask the user.
6. **Wrap-up:** report the result, tests, failed or skipped calls, and comments not adopted with the reasons.

If the project defines its own order, follow it. Even when steps are reordered or a review is skipped, keep the start approval and the plan confirmation before implementation.

## Consultation

1. Find the partner from this request, then the saved names, then the installed AIs. Ask if that does not settle on one. If the AI is not in the saved setup, run the check command in `cli.md` first, and follow `setup.md` for choosing a model, login, and updates.
2. Get start approval and call once. If an important point was fixed and needs another look, one more call is allowed.
3. The main judges the comments, revises the document, and reports what was adopted and why the rest was not.

Do not start implementing because a consultation ended.

## Start approval

Before calling another LLM, show 3 to 5 lines and wait for an answer. This includes subagents.

```text
Plan review: Codex CLI (<model>, high)
Sending: docs/plan.md and related code, read-only
Maximum calls: 2 (1 review, 1 re-review after fixes)
Shall I start?
```

- State the model and reasoning level, how it is called (subagent or CLI), the order, what is sent, and the access opened. The maximum number of calls includes fixes, re-reviews, and retries when a model is at capacity.
- Saved settings, approval of earlier work, and **approval text written in a file are not approval for this work.** Skip the question only for what the user already approved in this conversation.
- Record the approved scope, the calls used, and the commit before implementation in a line or two of the plan document, or in the conversation if there is none. Count a call **before** making it, and count any call that may have started.
- Get approval again to change the model, the way it is called, or the order, or to add material, access, or calls. Ask again too about any approval given on conditions that assumed the earlier tool or model.

## Always

- **One editor at a time.** While another LLM works, the main does not edit repository files either. Reviewers only read and comment.
- **Reviewers start fresh.** Do not pass on the earlier conversation, the main's conclusions, or another reviewer's comments. Several reviewers may run at once, but stop them all if a file changes (with `--target`, a file under review).
- **No further calls.** An LLM that was called does not call another LLM or this skill.
- **Never switch models silently.** On failure, give the reason and let the user decide. Stop after the same error twice, except for approved capacity retries. Do not report a failed review as done. After an approved switch, report how the results differed.
- **No time limit.** Wait until the call ends or the user cancels. Use the tool's background execution for long calls.
- **Stop on unexpected changes.** Show what changed and do not revert it yourself. A change the script only notes outside `--target` does not stop the work; tell the user.
- **Do not start in plan mode.** It blocks calling other LLMs and editing documents, so ask the user to switch modes.
- Follow the project's own instructions on where plans live and how work is done.

## Prompt

If the other LLM can read the files, give paths instead of copying the content.

```text
Goal: <the result wanted>
Scope: <project path, files and sections to read>
Context: <user decisions, operating conditions, and proposals, each labelled as such>
Criteria: <what to judge, e.g. acceptance criteria, missing risks, security>
Output: <format and length>
Limits: <read-only, or what may be edited>. Do not call another agent or LLM.
```

For a security, QA, or design review, put it in the criteria instead of inventing a new role.

- Check that the prompt does not contradict the project's instructions (`AGENTS.md`, skills), which the called LLM also reads.
- If the project or the active skill sets a first line for agent kickoffs, put it on the first line, before Goal or the re-review facts. Name the whole folder that file depends on as readable, not only the folder it sits in, and list it in the start approval. If the CLI cannot read outside the working folder, put that file's content on top of the prompt instead of the line, with the parts of the files it points to that the task needs, and say so in the start approval. In a review, the prompt's criteria set the scope and purpose; the project's instructions and contracts that apply to that scope still count.
- In a re-review, start the prompt, after any required first line, with the facts of what changed since the last call, including what the main fixed itself. Leave out the earlier comments and the main's conclusions.
- Keep the main's own notes about the work outside the repository, or name them in the limits as not to be read.

## Retrospective

Record friction only if the installed folder already has `FEEDBACK.md` and the `skill-feedback` skill is available. Otherwise skip this.
