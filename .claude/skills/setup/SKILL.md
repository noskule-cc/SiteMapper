---
name: setup
description: Interview-form initial setup of aiDocs in a project. Use after copying the aiDocs docs/ and .claude/ folders into a new project, or when the user asks to set up / initialize aiDocs. Sets up issue tracking, the board and the CI docs check for GitHub only.
argument-hint: ""
---

Guide the user through the complete initial setup of aiDocs in this project. Work as an **interview**: ask one question at a time, apply each answer before moving on, and show a short summary of what you changed at the end.

## Step 0 — Preflight

Check what already exists and skip questions that are already answered:

- `docs/` copied? Git repo? GitHub remote?
- Tell the user: issue tracking, the board and the CI docs check are set up for GitHub only. With another host or tracker, question 5 is "none" and the tracker files are declined
- `git check-ignore .claude docs` prints a path? Then git ignores that part of the install and it never ships to other clones. Stop and ask before going on
- Which `*.template.md` files are still unfilled (placeholders like `[Your Project Name]`, `[Platform]`)?

## Step 1 — Interview

Ask in this order (skip what preflight already answered):

1. **Project** — name and one-sentence description
2. **Platform / tech stack** — language, framework, build tool, test runner
3. **AI tools in use** — Claude Code, Copilot, Cursor, Codex? (decides which root wrapper templates to activate: `CLAUDE.md.template`, `.github/copilot-instructions.md.template`, `.cursorrules.template`, `AGENTS.md.template`. Root `AGENTS.md` is the agents.md-spec wrapper that Codex, Cursor and other tools read natively; no `CODEX.md` exists)
4. **Wiki** — GitHub Wiki, docs folder, external (Confluence/Notion), or none. With none: which in-repo doc or folder holds discoveries?
5. **Issue tracking** — GitHub Issues with a Projects v2 board (the Focus board model in `issue-tracker.md`), plain issues, or none. Say first that this setup supports GitHub only: with another host or tracker the answer is "none" and the tracker files are declined. With a board: its `<owner>/<number>`, or a title for a new one? What do manual tests need (names the Human action test options)?
6. **Testing** — test categories, commands, and which source paths map to which category (feeds `testing.md`). If the project has acceptance scenarios already, record their location and format as a link (see "Acceptance Scenarios" in `docs/DOCUMENTATION_GUIDELINES.md`); if it has none, write nothing
7. **Feature map** — is the codebase organized by feature folders (feature→code mapping obvious from structure → decline) or by layers (instantiate `feature-map`, see `docs/feature-map.template.md`)?
8. **Method stack** — which workflow/method stack drives development (e.g. the pstack plugin), or none? aiDocs ships no development workflow; the answer fills the Method Stack table in `skills-and-agents.md`. When the stack generates per-project artifacts, recommend them in the closing report rather than running them: for pstack, `/create-verification-skill` when the project has something a user drives (app, CLI, service), and `/create-formal-verification-skill` where concurrency, state machines or parsers carry the risk. Record each one that gets generated under the Method Stack table
9. **Cycle-end event** — which real event triggers full maintenance (`/maintain full`): Focus close (the default with a board), release milestone close, or pre-release? (fills the Cycle-End Binding in `tools/jobs.md`)

## Step 2 — Apply

For each answer, make the corresponding change:

- Ensure the root `README.md` states the project name and description — the fixed `docs/README.md` routes humans there
- Instantiate templates by **renaming** them (drop the `.template` suffix): `architecture-rules`, `development`, `changelog`, `issue-tracker`, `wiki`, `skills-and-agents`, `tools/jobs`, plus `feature-map` and `tools/evals` when the user opted in — the template file must not remain next to its filled copy (the template lives upstream; `/update-aidocs` reports drift from there). Create `installation.md`, `testing.md`, `release.md` with real content, or decline them: no TODO stubs. `architecture-rules` can be declined too, when the project has no rules that pass the minimalism test. Delete shipped templates the project declines (e.g. `feature-map.template.md` and `tools/evals.template.md` when structure already reveals the mapping) and record each decline in the stamp (below)
- Fill the instantiated `docs/wiki.md` with the chosen wiki location, or with no wiki, the in-repo home per its No Wiki section
- Fill the Cycle-End Binding in the instantiated `docs/tools/jobs.md` with the chosen event
- With GitHub issues, fill the Labels table of the instantiated `docs/issue-tracker.md`: one label per product feature, mirroring the wiki sections. With plain issues, also drop its Board section and note that there
- Then set up the tracker with `python docs/tools/tracker-setup.py` (`issue-tracker.md` › Setup script):
  1. Run it without `--apply` and show the user the plan. Board: add `--project <owner>/<number>` or `--create-board "<title>"`, and one `--test-kind <name>` per kind of manual test
  2. After the user agrees, run it again with the same flags and `--apply`
  3. Relay every `manual` and `differs` line, and the workflow targets it prints
- With a board, ask the user to store a board token as the secret `PROJECT_TOKEN` (steps in `issue-tracker.md` › Board script)
- If the project is on GitHub, offer the docs check in CI: copy `docs/tools/docs-lint.yml` to `.github/workflows/docs-lint.yml`. It runs `check-docs.py` on every pull request and on push to the default branch. If the project has no GitHub remote or declines, say that the check then runs only by hand
- Activate the chosen root wrapper templates (rename, point them at `docs/AGENTS.md`)
- Fill the Method Stack table in the instantiated `docs/skills-and-agents.md`
- Update the instantiated `docs/skills-and-agents.md` (and `docs/project-index.md` if extra docs exist) to match what actually exists now — `INDEX.md` itself is a fixed standard file
- Write the version stamp `docs/.aidocs-version` recording the adopted upstream commit:

  ```text
  commit: <full sha of the aiDocs commit these files came from>
  source: https://github.com/noskule-cc/aiDocs
  updated: YYYY-MM-DD
  declined: docs/testing.md | no test suite
  ```

  This is what `/update-aidocs` later diffs against.

  Write one `declined:` line per declined file, with the reason after ` | `. The reason is required. The path is repo-relative and names a file the standard knows: the filled path of a template (`docs/feature-map.md`), a per-project file or a fixed file. `check-docs.py` and `/update-aidocs` read these lines. A declined file is not created, and a link to it raises no warning.
- Decline what the project cannot use. Without GitHub issues: `.claude/agents/issue-writer.md`, `docs/tools/tracker.py`, `docs/tools/tracker-setup.py`, `docs/tools/check-issues.py`, `docs/tools/issue-graph.py` and `docs/tools/tracker-in-progress.yml`. With plain issues and no Projects board: `docs/tools/tracker-in-progress.yml`. Keep `docs/tools/tracker.py`: the other tracker scripts import it. Record each as a `declined:` line

## Step 3 — Validate

1. Run `/validate-docs` and fix what it reports
2. Recommend running the Knowledge Test to verify a fresh LLM can navigate the result (see [Running the Knowledge Test](../../agents/validation-llm.md#running-the-knowledge-test))
3. Summarize: files created, files filled, open TODOs

## Rules

- **Installs are additive** — when copying into an existing project (especially `.claude/`), never overwrite a file that already exists; report the collision and let the user decide
- Never overwrite content the user already customized — ask first
- **No live user** (a dispatched run): answer each question from the repository, take the stated defaults, and list every assumption in the PR or closing report
- Apply Information Minimalism (`docs/INFORMATION_MINIMALISM.md`) to everything you generate: write real content or decline, never a stub
- UPPERCASE files are the fixed standard — do not edit them during setup
