# Documentation Index

Quick navigation to all docs. Read only what you need, when you need it.


## LLM Entry Point

**[AGENTS.md](AGENTS.md)** - Start here

- Mandatory Reading
- Situational References
- Before Opening a PR (documentation contract)
- Replying to the User (medium, sentence rules, tone)
- Skills and Sub-Agents (the standard's own; the project's own: [skills-and-agents.md](skills-and-agents.md), template: `skills-and-agents.template.md`)

**[README.md](README.md)** - Human entry point: orientation routing table (fixed; identity lives in the root README, wiki location in `wiki.md`)


## Development Process

**[DOCUMENTATION_GUIDELINES.md](DOCUMENTATION_GUIDELINES.md)** - What/where to document

- Information Minimalism
- Documentation Levels (Code, /docs, Wiki)
- Doc-System Layer Model (content axes, layers, verification diagram)
- Repo vs. Agent Memory (what belongs to the project, what stays with one agent)
- Diagrams (Mermaid conventions, when to use, placement)
- Code Documentation
- /docs Folder (file naming)
- Wiki (structure: behavior, rationale, components)


## Reference

**[CREATING_AGENTS.md](CREATING_AGENTS.md)** - Creating specialized AI skills and agents, and when a script does the job instead

- Script or Agent
- Skills vs. Agents
- Agent File Format
- Creating a New Skill or Agent
- Naming

**[INFORMATION_MINIMALISM.md](INFORMATION_MINIMALISM.md)** - 3-question test

- The Test (3 questions)
- Examples
- When to Document
- Underlying Principle (state what differs from the default; link the source)


## Tools

**[tools/STANDARD_JOBS.md](tools/STANDARD_JOBS.md)** - The standard's own jobs (fixed)

- Jobs with commands, trigger classes (per-change / cycle-end) and the fact that says when each applies
- Job details; the scripts find the board and repository themselves

**[tools/jobs.md](tools/jobs.md)** - The project's own jobs (template: `tools/jobs.template.md`)

- Project jobs with commands and trigger classes; cycle-end binding
- `/maintain` dispatches from both tables, the standard jobs first

**tools/tracker.py** - Board script for the Focus board model in `issue-tracker.md`

- `status` (where are we), `check` (board rules), `roadmap` (Mermaid dependency graph), `set` / `start` / `review` (move an issue)

**tools/tracker-setup.py** - Creates, completes or repairs the tracker setup, board or plain issues (GitHub only)

- Prints a plan; `--apply` adds what is missing; safe to rerun

**tools/check-issues.py** - Issue hierarchy checks (`issue-tracker.md` › Hierarchy) over the GitHub API

- Types (native or `type:` labels), feature labels, parents, epics, order written in prose, a Feature's wiki page; exit 1 on errors

**tools/issue-graph.py** - Work graph of an epic: sub-issues and blocked-by links as Mermaid, written into the epic body

**tools/update-aidocs.py** - Mechanical half of `/update-aidocs`: `plan` classifies every shipped file against the stamp, `apply` copies what is safe and writes the stamp

**tools/standard-set.json** - The shipped files by class (fixed, templates, per-project); `check-docs.py` reads it

**tools/docs-lint.yml** - GitHub workflow: runs `check-docs.py` on every pull request and on push to the default branch

- Copied to `.github/workflows/` by `/setup`; the copy is project-owned

**tools/tracker-in-progress.yml** - GitHub workflow: the first push of `<type>/<N>-<slug>` moves #N to In Progress, its PR to Review

- Copied to `.github/workflows/`; needs the `TRACKER_PROJECT` variable and a `PROJECT_TOKEN` secret

**[tools/evals.md](tools/evals.md)** - Triage eval cases (template: `tools/evals.template.md`)

- Bug-report-phrased questions with expected entry points; run by `/maintain full`, scored by `validation-llm`


## Platform Specific

**[installation.md](installation.md)** - First time setup

**[architecture-rules.md](architecture-rules.md)** - Enforceable design principles

- Layer Boundaries, Reuse Rules, Anti-Patterns, Extension Points

**[development.md](development.md)** - Writing code

- Tech Stack, Architecture, Code Patterns, File Organization
- Build Commands, Common Tasks, Troubleshooting

**[feature-map.md](feature-map.md)** - Feature → code routing for triage (template: `feature-map.template.md`)

- Per feature: entry point, gotchas, failure-mode hints; behavior links to the wiki

**[testing.md](testing.md)** - Running/writing tests

**[release.md](release.md)** - Publishing


## Project Management

**[issue-tracker.md](issue-tracker.md)** - GitHub Issues and Projects v2 (template: `issue-tracker.template.md`)

- Conventions (types, labels, sub-issues, project, "blocked by" prerequisites)
- Board: fields, Status columns, Focus (milestone), roadmap, manual test, views, board script
- Hierarchy (product versus work, types without issue types)
- Labels
- Setup script, issue script

**[changelog.md](changelog.md)** - Release history → GitHub Releases (template: `changelog.template.md`)


## Wiki (External)

**[wiki.md](wiki.md)** - Wiki location and access (template: `wiki.template.md`)

**Wiki** - What software does

- Fundamentals (domain concepts)
- Architecture (system design)
- Features (user-facing functionality)
- Devices (hardware-specific findings)


## Project-Specific Additions

**[project-index.md](project-index.md)** - Docs beyond the standard set (create when needed)


**This index is a fixed standard file — do not edit.** It covers the standard docs by their standardized names. List additional project docs in `project-index.md`; skills and agents belong in `skills-and-agents.md`.
