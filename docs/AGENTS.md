# AI Agent Guidelines

**Audience:** AI coding assistants (LLMs) working on this project

Behavioral instructions and workflow for AI assistants. Fixed standard file — do not edit; project-specific skills and agents are listed in [skills-and-agents.md](skills-and-agents.md).


## MANDATORY READING

**You MUST read the following files BEFORE starting any task:**

- This file (AGENTS.md) - workflow and situational references
- [INDEX.md](INDEX.md) - documentation map
- [skills-and-agents.md](skills-and-agents.md) - the project's own skills and specialized agents
- Wiki index (if exists) - see [wiki.md](wiki.md) for location


## Situational References

Read these **when you reach that situation**, not upfront:

| When you're...          | Read...                       |
|-------------------------|-------------------------------|
| Finding platform docs   | `INDEX.md`                   |
| Setting up / installing | `installation.md`            |
| Writing code / changing a system | `architecture-rules.md`, `development.md` |
| Triaging a bug / locating a feature | `feature-map.md` (if it exists) |
| Writing tests           | `testing.md`                 |
| Writing documentation   | `DOCUMENTATION_GUIDELINES.md` |
| Validating docs         | `.claude/agents/validation-docs.md` |
| Testing docs for LLMs   | `.claude/agents/validation-llm.md` |
| Creating skills/agents  | `CREATING_AGENTS.md`          |
| Creating GitHub issues, setting up or repairing the tracker | `issue-tracker.md` |
| Running a job           | `tools/STANDARD_JOBS.md`, `tools/jobs.md` |

**Project-specific situations** (threat model, special test docs, ...) are listed in [project-index.md](project-index.md), if it exists — never add rows to the table above.

**Don't know which doc?** Check [INDEX.md](INDEX.md) for section headers.


## Before Opening a PR

aiDocs prescribes no development workflow — how work is organised, reviewed, tested and shipped belongs to the project's method stack (listed in [skills-and-agents.md](skills-and-agents.md), if one is installed). Whatever drives the task, these must be true before a PR opens. "The wiki" is the home `wiki.md` names, an in-repo doc or folder when the project has no wiki.

- **Discoveries captured** — reusable technical knowledge from the session (API quirks, workarounds, how external systems actually behave) is on the wiki
- **Docs updated** — `changelog.md`, plus docs and wiki per [DOCUMENTATION_GUIDELINES.md](DOCUMENTATION_GUIDELINES.md), with the Information Minimalism test applied
- **Nothing left only with the agent** — decisions, evidence, and rules from the session are in the issue, the PR, `AGENTS.md`, or the wiki, not only in the transcript, scratch files, or agent memory (see "Repo vs. Agent Memory" in [DOCUMENTATION_GUIDELINES.md](DOCUMENTATION_GUIDELINES.md))
- **Maintenance run** — `/maintain change` ran on the branch diff and its findings are fixed (registries: [tools/STANDARD_JOBS.md](tools/STANDARD_JOBS.md), [tools/jobs.md](tools/jobs.md))


## Replying to the User

Use the first medium in this list that the content needs, and stop there:

| Content | Medium |
|---|---|
| Behaviour that depends on numbers or settings | A throwaway HTML page with live controls, in one file |
| A lifecycle, flow, decision or structure | A Mermaid diagram per [Diagrams](DOCUMENTATION_GUIDELINES.md#diagrams) |
| Two or more options compared on two or more attributes | A table |
| Actions the user does in order | A numbered list, one action and its expected result per step |
| An answer or a verdict | 1–3 sentences, answer first |

A throwaway page is not documentation. Keep it in a scratch or git-ignored folder and do not commit it.

**Sentence rules** (from ASD-STE100, without its dictionary). Procedures in docs, skills and agents follow them too:

- Write one instruction per sentence, in the imperative and the active voice.
- Keep procedure sentences to 20 words or fewer and descriptive sentences to 25 or fewer.
- Use one term for one concept. Do not change to a synonym for variety.
- Put the result first. Put a warning before the step it applies to.

**Tone:** direct and neutral. No praise, no filler. State verified facts without hedging. Say what is unknown or unverified.

These rules are the minimum. Where the project's method stack sets reply or sentence style, its rules win on conflict.


## Skills and Sub-Agents

Two kinds of specialized instructions:

- **Skills** (`.claude/skills/`) — lightweight, auto-triggered or invoked as slash commands
- **Agents** (`.claude/agents/`) — heavy, self-contained tasks with verbose output; each file carries its complete instructions (Claude Code runs them forked; other tools read and follow the file inline)

**Which skill or agent fits the task?** The standard's own are below. The project's own are in [skills-and-agents.md](skills-and-agents.md), with its trigger and the instruction file for any AI tool.

A row whose file the project declined (a `declined:` line in `docs/.aidocs-version`) does not apply.

| Skill | Purpose |
|-------|---------|
| [`/setup`](../.claude/skills/setup/SKILL.md) | Initial aiDocs setup in a project (interview form) |
| [`/update-aidocs`](../.claude/skills/update-aidocs/SKILL.md) | Pull upstream aiDocs standard updates |
| [`/validate-docs`](../.claude/skills/validate-docs/SKILL.md) | Validate doc structure (forked) |
| [`/maintain`](../.claude/skills/maintain/SKILL.md) | Dispatch maintenance jobs (`change`: diff-scoped pre-PR; `full`: cycle-end) |
| [`/documentation`](../.claude/skills/documentation/SKILL.md) | Documentation writing rules (also auto-triggered) |

| Agent | Purpose | Skill |
|-------|---------|-------|
| [`issue-writer`](../.claude/agents/issue-writer.md) | GitHub issue creation with correct type, labels, project fields | — |
| [`validation-docs`](../.claude/agents/validation-docs.md) | Validate docs quality (judgment half; script does structure) | `/validate-docs` |
| [`validation-llm`](../.claude/agents/validation-llm.md) | Write and score the docs knowledge test, the triage evals and the rebuild check; the invoking session starts the readers ([procedure](../.claude/agents/validation-llm.md#running-the-knowledge-test)) | — |

> **Setup:** See [CREATING_AGENTS.md](CREATING_AGENTS.md) for how to create and register skills and agents.


**Last Updated:** 2026-12-27
