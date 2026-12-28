# Creating Skills and Agents

How to create and register specialized AI instructions for your project. Everything lives in `.claude/` as the single source of truth; `docs/skills-and-agents.md` is the project's registry that routes every AI tool there.


## Script or Agent

Decide this before you create anything. Work that code can do is a script. A script is faster, repeatable, costs no tokens, and runs under any agent.

A skill or agent is for what code cannot do:

- **Judgment**: weighing a decision, noticing a wrong assumption
- **Ambiguity**: matching a partial name, deciding whether two things are the same
- **Dialog**: work whose input is a human's answers and corrections
- **Prose**: turning findings into text someone reads

Never mechanise these. A script that replaces the human's corrections produces output nobody checked.

The trigger is repetition. Do a task by hand the first time to learn its shape. A script written before that is built on guesses. From the second time, the mechanical part is a script, and the skill or agent handles only what the script reports.

The standard follows this rule itself:

- [`check-docs.py`](tools/check-docs.py) checks structure; the [`validation-docs`](../.claude/agents/validation-docs.md) agent judges content
- [`update-aidocs.py`](tools/update-aidocs.py) plans and applies an update; the [`/update-aidocs`](../.claude/skills/update-aidocs/SKILL.md) skill resolves the conflicts with the user

Prefer a script over parallel agents when the items need no judgment. Fan out only when each item does.


## Skills vs. Agents

Both are specialized instructions. Choose based on weight and trigger style:

| | Skills (`.claude/skills/<name>/SKILL.md`) | Agents (`.claude/agents/<name>.md`) |
|---|---|---|
| **Context** | Runs inline in conversation | Runs in isolated context (forked) |
| **Trigger** | Auto-triggered by description match, or slash command | Explicitly invoked |
| **Best for** | Lightweight rules, quick jobs, knowledge injection | Heavy computation, verbose output, multi-step workflows |
| **Other AI tools** | Read the SKILL.md and follow it inline | Read the agent file and follow it inline |

**When to create which:**

- **Skill** — simple rule enforcement, slash command for a tool, lightweight knowledge
- **Agent** — produces long output, needs full isolation, requires many tool calls
- **Both** — an agent whose triggering should be automatic gets a thin companion skill that invokes it

Full instructions live **in the skill or agent file itself** — never split "trigger here, knowledge elsewhere". One capability, one file, one registry row.


## Agent File Format

Each `.claude/agents/<name>.md` carries YAML frontmatter plus its complete instructions (see `agent-name.md.template` for the blueprint; the `.md.template` ending keeps Claude Code from loading it as an agent):

```markdown
---
name: agent-name
description: One line — when to invoke this agent
tools: Read, Grep, Glob
model: sonnet
---

# agent-name

One-line description.

## Purpose
## When to Invoke
## Before Starting        (prerequisite reads)
## Responsibilities
## Key Files
## Patterns               (code patterns and examples)
## Checklist
## Related Agents
## References
```

Omit a section only when it genuinely doesn't apply.

### Choosing a model

`model` picks what the agent runs on. Not every task needs the most capable model; match the model to what the task demands and what a wrong answer costs:

| Model | Use for | Examples |
|-------|---------|----------|
| `fable` | Deep reasoning where a mistake is expensive or hard to see | architecture analysis that drives a design, schema migrations and data integrity, anything that touches real user data |
| `opus` | Complex features, debugging, refactoring; code with subtle domain logic | feature builders, test writers, device and platform specialists |
| `sonnet` | Pattern matching and consistency: reviews, audits, conventions, filing | documentation validation, issue filing, board updates, the "fresh agent" in a documentation quiz |
| `haiku` | Simple, repetitive, well-specified operations | commit messages, branch creation, mechanical renames |

Omit the field to inherit the calling session's model. Review the choice when the agent's scope changes.


## Creating a New Skill or Agent

1. Identify a repeatable task area (skip one-offs, things an existing skill/agent covers, and work a script can do: see [Script or Agent](#script-or-agent))
2. Create the file: `.claude/skills/<name>/SKILL.md` or `.claude/agents/<name>.md` (copy `agent-name.md.template` and drop the `.template` ending)
3. Register it in `docs/skills-and-agents.md` (purpose, trigger, companion skill if any)
4. Test it on a real task

`docs/AGENTS.md` is a fixed standard file — never edit it; it already points every tool at the registry.


## Naming

Lowercase, hyphenated:

- `db-expert` not `DatabaseExpert`
- `unit-test` not `UnitTesting`


**Last Updated:** 2026-12-25
