# Standard Jobs

The jobs the aiDocs standard ships. **Fixed standard file** — do not edit; `/update-aidocs` replaces it. A project's own jobs and its Cycle-End Binding are in [jobs.md](jobs.md). `/maintain` dispatches from both tables, this one first.

A job applies when the fact in its "Applies when" column is true. A file the project declined (a `declined:` line in `docs/.aidocs-version`) does not exist, so the jobs that need it do not apply. A job that does not apply is skipped, not deleted.

Commands carry no project values. `tracker.py`, `check-issues.py` and `issue-graph.py` find the board and the repository themselves: the flag (`--project`, `--repo`), then the environment (`TRACKER_PROJECT`, `GITHUB_REPOSITORY`), then GitHub (the repository variable `TRACKER_PROJECT`, `gh repo view`).

## Available Jobs

| Job | Command | Trigger class | Applies when | Runs when |
|-----|---------|---------------|--------------|-----------|
| [Check docs (mechanical)](#check-docs) | `python docs/tools/check-docs.py` | per-change | `docs/tools/check-docs.py` exists | any doc or feature-map change (runs in CI when [`docs-lint.yml` is installed](../../.claude/skills/setup/SKILL.md#step-2--apply)) |
| [Validate docs (judgment)](#validate-docs) | Invoke `validation-docs` agent | cycle-end | `.claude/agents/validation-docs.md` exists | docs/ or wiki changed since last run |
| [Triage evals](#triage-evals) | `/maintain full` starts fresh readers, then invokes `validation-llm` (Triage Eval Mode) to score them | cycle-end | `docs/tools/evals.md` and `docs/feature-map.md` exist | feature-map, evals, or routing docs changed since last run |
| [Rebuild check](#rebuild-check) | `/maintain full` starts a fresh reader per feature area, then invokes `validation-llm` (Rebuild Scoring Mode) to score it | cycle-end | `.claude/agents/validation-llm.md`, `docs/wiki.md` and `docs/testing.md` exist (the project has code and a wiki) | source code or the wiki changed since last run |
| [Check tracker](#check-tracker) | `python docs/tools/tracker.py check` | cycle-end | `docs/tools/tracker.py` exists and a board is set: `$TRACKER_PROJECT`, or `gh variable get TRACKER_PROJECT` returns one | always (the board changes outside git) |
| [Check issues](#check-issues) | `python docs/tools/check-issues.py` | cycle-end | `docs/tools/check-issues.py` exists and the repository has issues enabled | always (issue state is not in any diff) |
| [Issue graph](#issue-graph) | `python docs/tools/issue-graph.py <epic> --write` | cycle-end | the same as Check issues, and `docs/tools/issue-graph.py` exists | for each open epic whose sub-issues or blocked-by links changed since the last run |
| [Verification map](#verification-map) | `/maintain-verification-skill` (method stack) | cycle-end | a verification skill exists: `.claude/skills/verify/SKILL.md`, or `verify-*/SKILL.md` from older generators | app UI or the skill changed since last run |

**Trigger classes:**

- **per-change** — diff-conditional; dispatched by `/maintain change` before each PR (pre-PR contract in `AGENTS.md`)
- **cycle-end** — judgment and eval battery; dispatched by `/maintain full` at the bound event, scoped to changes since the last-run stamp (`docs/.maintain-last-run`)

## Job Details

### Check docs

Mechanical structural checks: link resolution (case-sensitive), orphan pages, index consistency, template hygiene, standard-set references, feature-map entry-point resolution.

1. Run `python docs/tools/check-docs.py`
2. Exit code non-zero on errors; warnings don't fail the build

### Validate docs

Judgment checks a script can't do: duplicated knowledge, stale content, wiki structure, file focus.

1. Invoke the `validation-docs` agent (auto-discovered from `.claude/agents/`)
2. The agent's instructions (`.claude/agents/validation-docs.md`) run check-docs.py first, then the judgment checklist
3. Output: report with issues to fix

### Triage evals

Routing-effectiveness test: fresh agents answer the bug-report-phrased questions from `evals.md`, with and without `feature-map.md`, and are scored on landing at the expected entry point.

1. `/maintain full` starts the readers and invokes the `validation-llm` agent — see Triage evals in `.claude/skills/maintain/SKILL.md`
2. Output: both hit counts as measured, each with its number of valid cases, misses diagnosed with navigation traces. A runtime that cannot start a fresh agent reports "not measurable on this runtime" and no number

### Rebuild check

Tests the purpose of the docs: can a reader who has only the wiki rebuild the feature? Questions come from the code, answers from the wiki, and each answer the wiki cannot give is a documentation gap.

1. `/maintain full` picks the feature areas, starts the readers and invokes the `validation-llm` agent — see Rebuild check in `.claude/skills/maintain/SKILL.md`
2. Output: a gap list per area, each gap with the code location that holds the answer, plus contradictions between pages and suspected code defects. One line of plain counts, never a percentage or a pass mark. A runtime that cannot start a fresh agent reports "not measurable on this runtime"

### Check tracker

Board rules from `issue-tracker.md` that a script can verify: closed but not Done, open but off the board, Test without a `## Manual test` section, Human action missing or left set, more than one open Focus, Ready but blocked, issues without an epic.

1. Run `python docs/tools/tracker.py check` (needs a logged-in `gh`)
2. Exit code non-zero on errors; fix each on the board, warnings are judgment calls

### Check issues

The issue hierarchy of `issue-tracker.md` that a script can verify: type and level, feature labels, parents, epics with acceptance criteria, order written in prose instead of native "blocked by", the wiki page of a Feature.

1. Run `python docs/tools/check-issues.py` (needs a logged-in `gh`; repeat `--repo` for each repository of a project that spans several)
2. Exit 0: no errors (warnings never fail); exit 1: errors found, fix each in the issue, warnings are judgment calls (a closed-out epic is proposed to the owner, never closed by the agent); exit 2: GitHub could not be read, so the run says nothing about the issues

### Issue graph

Regenerates the Mermaid work graph in an epic's body from its sub-issues and "blocked by" links.

1. Find the open epics whose links changed (the Epics view), run `python docs/tools/issue-graph.py <epic> --write` for each
2. Output: "written" or "already current"; the graph is never edited by hand. Exit 0: printed or written; exit 2: not finished (GitHub unreadable, epic or repository not found, or `--write` refused because of a cut-off graph or broken markers), nothing was changed. Broken markers means a full marker comment is missing, repeated, quoted in the body, or not on a line of its own; the message says which. Fix the body by hand, naming any quoted marker without its comment brackets, and rerun. It never exits 1

### Verification map

For projects whose method stack generated a verification skill (pstack's `/create-verification-skill`). Keeps its feature map true to the app: source readers per feature, one live pass that drives every feature, at most one PR of proven corrections. Product defects it finds become issues, never doc edits.

1. Invoke `/maintain-verification-skill`
2. Output: outcome `clean`, `changed` (one PR) or `blocked`, with coverage and product defects
