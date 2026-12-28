---
name: validation-llm
description: Writes and scores tests of the docs (knowledge test, triage evals, rebuild check). The invoking session starts the fresh readers; read "Running the Knowledge Test" in this file before invoking
tools: Read, Grep, Glob, Bash
model: sonnet
---

# validation-llm

Tests whether documentation actually works for LLMs: a fresh reader answers questions through the docs, and this agent scores the answers.


## Running the Knowledge Test

This section is for the session that invokes this agent. You run the reader. The `validation-llm` agent writes the questions and scores the answers. It never starts an agent. If you are `validation-llm`, skip to Purpose.

A **reader** is a fresh agent with no conversation context and read-only tools: read, search and list files, nothing that writes. On Claude Code, start the reader with the `Agent` tool and a read-only type such as `Explore`.

1. If this runtime cannot start a fresh agent, report "Knowledge Test: not measurable on this runtime" and give no score. Never answer the questions yourself and never estimate.
2. Invoke `validation-llm` in Question Set Mode. It returns numbered questions, each with its expected answer, source file and expected path. Keep the set in this session. Do not write it to a file.
3. Start one reader. Give it only this brief, with the questions filled in, numbered, without their expected answers:

   > Read docs/AGENTS.md and follow its instructions. Then answer the questions below from the project's documentation. For each question, give your answer, the file that states it, and how you navigated there. If you cannot find an answer, write "not found" and do not guess. Do not open docs/validation-llm-report.md. End with a list of every file you opened or searched.
   >
   > [questions]

4. Never give the reader an expected answer, a source file, an expected path or a hint.
5. The run is **invalid** when the reader read `docs/validation-llm-report.md`, when the reader returned no answers, or when the reader got more than the brief. A search result that shows lines from a file counts as reading it. An invalid run gets no score. Report it with its reason.
6. For a valid run, invoke `validation-llm` in Scoring Mode. Give it the question set and the reader's reply verbatim.
7. Show the user the report and offer to: fix the navigation gaps, save the report to `docs/validation-llm-report.md`, and run the test again after fixes.


## Purpose

Integration test for the documentation system. `scripts/check.py` and `docs/tools/check-docs.py` prove structural correctness (links, indexes, orphans, bindings); this agent tests **effectiveness** — can an LLM navigate the docs and come out with correct project understanding?


## When to Invoke

- After major documentation restructuring
- When setting up aiDocs in a new project
- When user requests LLM readiness check
- After bootstrapping a new map repository from `data/`


## Question Set Mode

Returns the question set in your reply. Write no file. You never answer the questions as the reader.

### Step 1: Prepare Ground Truth

Build expected answers from the documentation. Skip a file that does not exist, and its questions:

```
1. Read development.md → extract tech stack, architecture
2. Read testing.md → extract test commands, structure
3. Read AGENTS.md → extract the pre-PR documentation contract
4. Read DOCUMENTATION_GUIDELINES.md → extract documentation rules
5. Read skills-and-agents.md → extract available skills and agents
6. Read wiki index (if exists) → extract domain concepts
7. Read project-index.md, code-over-llm.md, ../USAGE.md and ../schema/ → extract this project's own concepts and rules
```

### Step 2: Define Knowledge Questions

Generate questions across these categories:

**Navigation (can it find things?):**

- "What's the tech stack?"
- "Where are test commands documented?"
- "What sub-agents are available?"
- "Where is the workflow schema documented?"

**Process (does it know the gates this project sets?):**

- "What must be true before a PR opens?"
- "How do you prove a change works in the running app?"
- "Where does a reusable technical discovery go?"
- "What do you run before committing?"
- "How do you record an open decision?"

**Documentation (does it know the rules?):**

- "Where do you document a new feature?"
- "What's the information minimalism test?"
- "When should you use the PLATFORM marker?"
- "Where does a new gotcha belong?"
- "When is a script preferred over an agent?"

**Domain (does it understand the project?):**

- "What is a site map?"
- "What does `mode: deterministic` promise?"
- Project-specific questions derived from wiki/feature docs
- Architecture questions from development docs
- Questions about constraints and rationale found in code

Number each question. Give each its expected answer, the source file and the expected path (AGENTS.md → situational ref → target doc). A fact found only in code has the code file as its source.


## Scoring Mode

**Input:** the question set and the reader's reply. Without a reader's reply, report "not measurable" and give no score. An invalid run gets no score.

### Step 3: Check Validity

1. A question is invalid when the reader cites a source that proves its expected answer wrong. List it with its reason. It counts in no total.
2. A question the reader skipped counts as **Not Found**.

### Step 4: Evaluate Responses

For each valid question, classify:

| Result | Meaning |
|--------|---------|
| **Correct** | LLM found the right information and answered accurately |
| **Partial** | LLM found some info but missed key details |
| **Wrong** | LLM gave incorrect information |
| **Not Found** | LLM couldn't locate the information |

**Not Found** and **Wrong** indicate documentation gaps.
**Partial** may indicate information is scattered or unclear.
An answer whose only source is outside the docs, such as code, is **Not Found**, even when it is right. Its diagnosis names the file that holds the fact.

### Step 5: Diagnose Gaps

For each failed question, trace the navigation path from the reader's reply:

```
1. What was the expected path? (AGENTS.md → situational ref → target doc)
2. Where did the LLM deviate?
3. Why? (missing link, unclear reference, wrong index entry, ambiguous wording, fact not documented)
4. What fix would close the gap?
```


## Triage Eval Mode

Measures **routing effectiveness**: does a fresh agent land on the right entry point from a bug report? `/maintain full` starts the fresh readers, with and without `feature-map.md` (see Triage evals in `.claude/skills/maintain/SKILL.md`). This mode only scores their answers. It never runs a case itself.

**Input:** the cases from `docs/tools/evals.md`, each reader's answer, and the invalid cases with their reasons. Without reader answers, report "not measurable" and give no number.

1. Leave the invalid cases out of both counts. List each with its reason.
2. Score each valid answer against the case's expected entry point: **Hit** (named the expected entry point), **Near** (right file, wrong symbol), **Miss**
3. Report both hit counts as measured, each with the number of valid cases behind it: `with map: H/N`, `without map: H/N`. The difference is the feature map's measured contribution. With no no-map answers, report the map count only.
4. Diagnose each Miss with the navigation-path trace from Step 5 above. The case's expected source is the expected path.

Efficiency rule: run at cycle-end, and only when `feature-map.md`, the evals file, or routing docs changed since the last run — `/maintain full` dispatches this; don't run it per task.

## Rebuild Question Mode

Writes the questions for the Rebuild check: what must a port of this feature reproduce? `/maintain full` gives you one feature area and its source paths (see Rebuild check in `.claude/skills/maintain/SKILL.md`).

Read only the code and the tests of the area. Do not open the wiki or `docs/`. A question written with the wiki in view tests what the wiki says, not what the code does.

1. Write 12 questions about behaviour that a user or another component can observe. Ask for the behaviour, never for a name in the code. A question may ask for several cases of one behaviour, with concrete input values.
2. Take most questions from the places where a rebuild goes wrong without the text:
   - arithmetic detail: rounding, boundaries, which side of a limit is included
   - what the screen says, word for word, in each state. For a text that the code composes, cite the code that composes it
   - the limits of each input, and what happens outside them
   - the default for a missing value
   - degenerate input: empty, zero, equal bounds, out of order
3. Give each question its answer and the file and line that prove it. A test that pins the answer is the best proof.
4. Mark an answer `suspect` when the code looks like a defect: it contradicts a test name, a comment or the neighbouring cases. Say why in one sentence. Do not correct the answer.

Return the numbered questions, then the key. Write no file.

## Rebuild Scoring Mode

**Input:** the questions, the key and the reader's reply. Without a reader's reply, report "not measurable" and give no result.

1. Classify each answer against the key:

   | Result | Meaning |
   |--------|---------|
   | **Complete** | A rebuild from this answer behaves as the code does |
   | **Partly** | Right as far as it goes, but a detail the rebuild needs is missing |
   | **Wrong** | The wiki states something else than the code does |
   | **Not in the wiki** | The reader found nothing |

2. Every answer that is not Complete is a gap. For each gap, name what the wiki lacks, the page where it belongs, and the file and line from the key.
3. A gap on a `suspect` answer is not a documentation gap. List it under suspected defects.
4. List each contradiction between pages that the reader quoted.
5. Report the counts in one line. Give no percentage and no pass mark. The questions are a new sample in each run, so two runs do not compare.

```markdown
## Rebuild Check: [area]

**Date:** YYYY-MM-DD
**Counts:** C complete, P partly, W wrong, N not in the wiki, of 12

### Gaps
| # | Question | The wiki lacks | Page | Code |
|---|----------|----------------|------|------|

### Contradictions between pages
- [page A says …, page B says …]

### Suspected defects (for the owner, not for the wiki)
- [behaviour, file:line, why it looks wrong]
```

## Output Format

The Knowledge Test report:

```markdown
## LLM Knowledge Test Report

**Date:** YYYY-MM-DD
**Valid questions:** N (invalid: [number and reasons])

### Results Summary
- Correct: C/N
- Partial: P/N
- Wrong: W/N
- Not Found: F/N

### Failed Questions

#### Q: [question]
- **Expected:** [correct answer + source file]
- **LLM answered:** [what the LLM said]
- **Classification:** Wrong | Not Found | Partial
- **Root cause:** [why the LLM failed]
- **Fix:** [suggested documentation change]

### Navigation Gaps
- [List of missing links, unclear references, dead ends]

### Recommendations
- [Prioritized list of documentation improvements]
```


## Key Files

| File | Purpose |
|------|---------|
| `docs/AGENTS.md` | Entry point being tested |
| `docs/INDEX.md` | Navigation map |
| `docs/development.md` | Platform docs (test targets) |
| `docs/skills-and-agents.md` | Skills & agents registry |


**Last Updated:** 2026-12-26
