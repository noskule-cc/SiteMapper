---
name: maintain
description: Dispatch maintenance jobs from the jobs registry. Use "/maintain change" before creating a PR (diff-scoped checks) and "/maintain full" at the project's cycle-end event (Focus close, milestone close, or pre-release).
argument-hint: "change | full"
---

Dispatch maintenance from two registries: the standard jobs in `docs/tools/STANDARD_JOBS.md`, then the project's own jobs in `docs/tools/jobs.md` (falling back to `docs/tools/jobs.template.md` in the standard repo). Together they are the **registry**. **Never hardcode the job list**: the registries are the single source of truth for what exists and when it fires; new maintenance elements are added there, not here. If neither registry exists, say so and stop.

A standard job runs only when its "Applies when" fact is true. Check each fact with a command or a file test. When it is false, skip the job and report the fact that failed. Never skip a job without that line. A project row whose name says placeholder is the template's example: skip it and say so.

Report one consolidated result at the end: which jobs ran, which were skipped and why, and failures with their output. No silent skips.

## Scope: change (default, before each PR)

Diff-scoped, cheap, deterministic. Never run cycle-end jobs here.

1. Determine the branch diff: `git diff --name-only <default-branch>...HEAD`, plus uncommitted changes
2. From the registry, take the jobs with trigger class **per-change** whose "Runs when" condition matches the diff
3. Run them and collect results

## Scope: full (cycle-end)

The incremental battery. Invoked at the project's cycle-end event (see the Cycle-End Binding in `docs/tools/jobs.md`) or before a release — never per task.

1. Read the last-run stamp `docs/.maintain-last-run`; if missing, treat everything as changed (first adoption and pre-release get the full battery)
2. Compute what changed since the stamp: `git diff --name-only <stamp-commit>..HEAD`
3. From the registry, take the jobs with trigger class **cycle-end**; run each only if its inputs changed since the stamp — otherwise skip it with an explicit "inputs unchanged" line
4. Also run everything scope `change` would run, against the same range
5. When every job that ran succeeded, write the stamp:

   ```text
   commit: <current HEAD sha>
   updated: YYYY-MM-DD
   ```

6. On an unchanged repo, run nothing and say so

## Triage evals (full only)

The Triage evals job in `docs/tools/STANDARD_JOBS.md` measures how much `docs/feature-map.md` helps a fresh agent find the code for a bug report. You run the readers. The `validation-llm` agent only scores their answers.

A **reader** is a fresh agent with no conversation context and read-only tools: read, search and list files, nothing that writes. On Claude Code, start each reader with the `Agent` tool and a read-only type such as `Explore`.

1. If this runtime cannot start a fresh agent, report "Triage evals: not measurable on this runtime" and give no number. Never answer a case yourself and never estimate. This is a skip, not a failure.
2. Read the cases from `docs/tools/evals.md`.
3. For each case, start a **map reader**. When `docs/feature-map.md` exists, also start a **no-map reader**. Start all readers in parallel.
4. Give each reader only this brief, with the case's question filled in:

   > Read docs/AGENTS.md and follow its instructions. Then answer this bug report: [question]. Name the file and the class or function where you would start reading, and how you navigated there. Do not open docs/tools/evals.md. End with a list of every file you opened or searched.

5. Add these sentences to the no-map reader's brief only:

   > Do not open docs/feature-map.md. Exclude it from every search. If you read any part of it, say so.

6. Never give a reader the expected entry point, the expected source, another case or another reader's answer.
7. Mark a case **invalid** when the no-map reader reports that it read `docs/feature-map.md`, or when either reader read `docs/tools/evals.md`. A search result that shows lines from a file counts as reading it. A reader that returns no answer also makes its case invalid. An invalid case counts in neither hit count.
8. Invoke `validation-llm` in Triage Eval Mode. Give it the cases, every reader's answer verbatim and the invalid cases with their reasons. Label each answer with its case number and with "map" or "no-map".

## Rebuild check (full only)

The Rebuild check job in `docs/tools/STANDARD_JOBS.md` tests whether a reader who has only the wiki can rebuild a feature. You pick the areas and run the readers. The `validation-llm` agent writes the questions from the code and scores the answers.

"The wiki" is the home that `docs/wiki.md` names. A **reader** is a fresh agent with no conversation context and read-only tools, as in Triage evals.

1. If this runtime cannot start a fresh agent, report "Rebuild check: not measurable on this runtime". Never answer a question yourself and never estimate. This is a skip, not a failure.
2. Pick the feature areas. An area is one wiki feature page with the code behind it. Use the first source that gives a result:
   1. The areas the owner named.
   2. The pages on the `Wiki:` lines of the Feature issues closed since the stamp date: `gh issue list --state closed --search "closed:>=<stamp date>" --json number,body`.
   3. The changed source files from step 2 of scope full, matched to rows of `docs/feature-map.md`. The row's Behavior column names the page.
   4. Without a feature map: the wiki pages that describe the changed source folders.
3. Check at most three areas in one run, in the order the source gave them. List every other area as "not checked this cycle". Without a stamp every file counts as changed, so check only the areas the owner named. If the owner named none, skip the job and say so.
4. For each area, invoke `validation-llm` in Rebuild Question Mode. Give it the area's name and its source paths. Do not give it the wiki. It returns 12 numbered questions and an answer key. Keep both in this session. Write no file.
5. Read the key before the reader runs. The agent marks each answer where the code looks like a defect. Show the marked answers to the owner if one is present. A marked answer is never written into the wiki. It becomes a bug issue when the owner confirms it.
6. Start one reader per area, in parallel. Give each only this brief, with the wiki location and the questions filled in, without the key:

   > Answer the questions below. Use only the wiki pages under [wiki location]. Open no other file: no source code, no tests, no issue. For each question, give your answer and the page that states it. If the wiki does not state it, write "Not in the wiki" and do not guess. A question can have several parts: answer each part on its own. If two pages disagree, quote both. End with a list of every file you opened or searched.
   >
   > [questions]

7. Never give a reader an answer, a code location or a hint.
8. A run is **invalid** when the reader opened or searched a file outside the wiki, or returned no answers. A search result that shows lines from a file counts as reading it. An invalid run gets no result. Report it with its reason.
9. For each valid run, invoke `validation-llm` in Rebuild Scoring Mode. Give it the questions, the key and the reader's reply verbatim.
10. Report the gap lists. Fix a gap on the wiki page, or file it. The job succeeds when it ran, whatever the counts.

## Rules

- Costs stay proportional to churn: never expand scope beyond what the diff or stamp range triggers
- Never write the stamp when a job failed
- Full-repo, everything-on runs are reserved for first adoption and pre-release
