---
name: update-aidocs
description: Update this project's aiDocs standard files from the upstream aiDocs repository. Use when the user asks to update aiDocs or pull the latest standard. Takes the newest release by default.
argument-hint: "[release tag or git ref, default: newest release]"
---

Pull upstream changes of the aiDocs standard into this project without touching anything the project owns.

## Ownership Contract

Only shipped paths participate at all: `docs/`, `.claude/`, and the root wrapper templates (`AGENTS.md.template`, `CLAUDE.md.template`, `.cursorrules.template`, `.github/copilot-instructions.md.template`). Everything else in the upstream repo is repo-only (its own `README.md`, `AGENTS.md`, CI config, lint config) — never copy it.

Every shipped file classifies into exactly one of:

| Class | Files | On update |
|-------|-------|-----------|
| **Upstream-owned** | UPPERCASE `.md` in `docs/` (incl. `README.md`), `*.template.md` / `*.template`, upstream-shipped files under `.claude/`, tool scripts, `docs/tools/.gitignore` and `docs/tools/standard-set.json` | apply changes |
| **Project-owned** | Filled template copies (`issue-tracker.md`, `wiki.md`, `skills-and-agents.md`, `tools/jobs.md`, ...), `docs/project-index.md`, project's own docs/skills/agents, `docs/.aidocs-version` | never touch |

**Workflow copies.** `docs/tools/tracker-in-progress.yml` and `docs/tools/docs-lint.yml` are upstream-owned, but the copies under `.github/workflows/` are project-owned. Never touch them. When either upstream file changed, say so in the report so the user can re-copy it.

**Shipped-active skills** (e.g. `documentation`, `validate-docs`) are upstream-owned, but projects may customize them (platform wording, extra rules). That's allowed — `plan` turns upstream changes to a customized skill into a conflict for manual merge instead of an overwrite.

## Procedure

1. **Read the stamp** — `docs/.aidocs-version` holds `commit:` (the adopted upstream sha), `source:`, `updated:` and a `declined:` line for each file the project chose not to have. The format is in the [setup skill](../setup/SKILL.md).

2. **Fetch upstream** — clone the source into a temp dir with full history. Run the script from the clone, so the newest logic always runs. The new ref is:

   | `$ARGUMENTS` | New ref |
   |--------------|---------|
   | empty | the newest release: `git -C <clone> tag --list 'v*' --sort=-v:refname \| grep -E '^v[0-9]+\.[0-9]+\.[0-9]+$' \| head -1` |
   | a release tag, for example `v1.0.0` | that release |
   | `main` or another git ref | that ref. `main` holds changes that are not released |

   Releases are the tags `v<major>.<minor>.<patch>` of the upstream repository. Each has release notes on the upstream release page. Tell the user which release the project gets, and name it in the report. Two cases stop the run before the plan:

   - **No release tag found** (the command prints nothing): the clone has no full history, or `source:` names a repository without releases. Clone again with full history, or ask the user for a ref.
   - **The stamp is ahead of the new ref** (`git -C <clone> merge-base --is-ancestor <new> <stamp commit>` succeeds and the two differ): the project took `main` after that release. An update would downgrade it. Tell the user and stop, or take `main` again if the user says so.

3. **Apply the migration map first.** These upstream renames and retirements must be treated as lineage, not as a plain delete+add:

   | Legacy name in project | Becomes |
   |------------------------|---------|
   | `docs/CODING_GUIDELINES.md`, `docs/coding-guidelines.md`, the `coding-workflow` / `architecture-rules` / `test-runner` / `test-recommender` skills | retired 2026-09 — see [Method-layer retirement](#method-layer-retirement) below |
   | `docs/SUBAGENTS.md` | replaced by `docs/CREATING_AGENTS.md` |
   | `docs/subagents/VALIDATION.md` + `.claude/agents/validation.md` | split into `.claude/agents/validation-docs.md` + `validation-llm.md` (full-bodied) |
   | `docs/tools/JOBS.md` | rename to `docs/tools/jobs.md` — filled copy; template added alongside |
   | `docs/issue-tracker.md`, `docs/wiki.md` (pre-template era) | already the filled copies — keep as-is; templates added alongside |
   | `docs/subagents/<name>.md` + thin `.claude/agents/<name>.md` wrapper | merge into one full-bodied `.claude/agents/<name>.md` (wrapper frontmatter + doc body) — applies to the project's own agents too |
   | `docs/subagents/index.md` | becomes the filled `docs/skills-and-agents.md` (project-owned registry; links point into `.claude/`) |
   | `docs/subagents/README.md` | replaced by `docs/CREATING_AGENTS.md` |
   | `docs/tools/code-index/` + `.claude/agents/code-analysis.md` | removed 2026-12: the tool imported modules that were never shipped, so it could not run. Delete both, plus the `code-analysis` row in the filled `skills-and-agents.md` and any generated `docs/code-index/` output. A project that repaired the tool for itself keeps its copy as project-owned |
   | filled `.github/copilot-instructions.md` that links `docs/AGENTS.md` | change the link target to `../docs/AGENTS.md`: the old target resolved to `.github/docs/AGENTS.md`, and `check-docs.py` now reports it as a broken link |
   | decline notes kept as prose in `docs/project-index.md` (e.g. a "Standard Docs Not Instantiated" table) | one `declined: <path> \| <reason>` line per file in the stamp, using the path of the standard file. The prose table can then go: propose it, confirm with user. A note that names a file the standard no longer ships (e.g. `design-sync.md`) is not a decline: leave it |
   | root `CODEX.md` | superseded by root `AGENTS.md` (agents.md spec — read natively by Codex, Cursor and others) |
   | `docs/tools/jobs.md` without trigger classes (pre-2026-08 format) | rebuild in the trigger-class format from `docs/tools/jobs.template.md` (per-change / cycle-end column, Cycle-End Binding), preserving the project's own jobs — confirm with user. Not a mere drift notice: `/maintain` cannot dispatch without this format |
   | `.claude/agents/agent-name.template.md` | rename to `.claude/agents/agent-name.md.template` — the `.md` ending made Claude Code load the blueprint as a live agent |
   | filled `docs/issue-tracker.md` with a sprint workflow (Sprint iteration, Sprint Status, estimates; pre-2026-11) | port to the Focus board model of `docs/issue-tracker.template.md`: Focus = milestone, built-in Status with the standard columns, Human action, "blocked by" links, `tracker.py`. The board itself changes too (fields, values, views) — propose the migration, confirm with user. Back up every item's values first. Send each existing Status option with its `id`: an option sent without one gets a new ID, and one left out is deleted |
   | filled `docs/issue-tracker.md` with `Waiting on owner` / `Owner action` (2026-11) | rename the column to `Needs decision` and the field to `Human action`: both through the board's UI, or through the API with every option's `id` sent. Change the Owner view's filter to `has:human-action`, add the `tracker-in-progress` workflow, enable Auto-close issue — propose, confirm with user |
   | filled `docs/issue-tracker.md` with an `## IDs` section | delete the section: the scripts find the board, fields and options by name. Run `python docs/tools/tracker-setup.py` to see what the board lacks |
   | a `declined: docs/tools/tracker.py` line while `check-issues.py` is installed | remove the line and add the file: `check-issues.py`, `issue-graph.py` and `tracker-setup.py` import it. `check-docs.py` reports this decline as an error |
   | a customized `docs/tools/tracker.py` (a `conflict` row) | merge upstream first: `check-issues.py`, `issue-graph.py` and `tracker-setup.py` import names from the upstream script and fail against an older copy |
   | filled `docs/README.md` (project-identity page) | replaced by the fixed standard `README.md` (generic orientation routing) — identity lives in the root README, wiki location in `wiki.md`; port anything unique to those homes first, confirm with user |
   | `docs/AGENTS.md` or `INDEX.md` with project rows from before the file was fixed | port the rows to `project-index.md`, `skills-and-agents.md` or the root wrapper, then take upstream |
   | `<project>-index.md`, `<project>-architecture-rules.md`, `<project>-development.md` | rename to `project-index.md`, `architecture-rules.md`, `development.md`. `[platform]-*.md` are project docs: keep them and link them from `project-index.md` |
   | `creating-agents.md` (lowercase) | port project content, delete it, take upstream `CREATING_AGENTS.md` |
   | `docs/features/` | retired: features live in the wiki. Move what is not there yet, delete the folder |
   | `docs/changelog.template.md` filled in place | rename to `docs/changelog.md` before `plan` |
   | root `changelog.md` | moves to `docs/changelog.md`. A git hook that guards the old path breaks silently: update it |
   | the standard's rows in the filled `docs/skills-and-agents.md` and `docs/tools/jobs.md` (2026-12) | the rows now live upstream: skills and agents in `docs/AGENTS.md`, jobs in the new fixed `docs/tools/STANDARD_JOBS.md`. This row is a forced edit in two project-owned files. Remove every standard skill and agent row (names in `standard-set.json` under `fixed`), and every standard job row with its Job Details section (names in the `STANDARD_JOBS.md` table). Keep every project row, the Method Stack and the Cycle-End Binding. Port wording the project added inside a standard row (for example a device or setup note on Verification map) to the project doc its subject lives in (for example the verification skill), never to a second job that runs the same command; or drop it with the owner's consent. A `declined:` line in the stamp replaces a deleted Triage evals row. Once the repository variable `TRACKER_PROJECT` is set, drop `--project` and `--repo` from project text: the scripts find both. `check-docs.py` warns about each row left behind |

4. **Plan** — `python <clone>/docs/tools/update-aidocs.py plan --root . --clone <clone> --new <ref>` changes nothing (`--json` for tools). Each shipped path gets one action. The script compares the local copy with the new version first, then with the baseline, ignoring line endings and trailing whitespace. A rerun after an aborted run is safe: files already applied are `same`.

   | Action | Meaning | Who acts |
   |--------|---------|----------|
   | `same`, `add`, `update`, `delete`, `declined` | nothing to decide: equal, absent, equals the baseline, removed upstream, or declined in the stamp | `apply` |
   | `conflict` | local differs from the baseline and from new, or was removed upstream but changed locally. A customized `.claude/` file is always one, never overwritten | you |
   | `unknown-base` | local differs from new and no baseline version is known | you |
   | `drift` | a template changed upstream and the project has its filled copy. The plan carries the upstream old-to-new diff | you |

   `add` never offers a template whose filled copy exists or is declined. Read every `delete` before `apply`. No stamp: the script finds each file's baseline in upstream history. An exact match of the local content is an old upstream version. Otherwise it names the nearest ancestor with its commit and diff size. That is evidence, not proof: the file stays a `conflict`. With no usable old ref at all, the plan still classifies file by file. An `add` may be a file the project deleted on purpose: check its git history.

5. **Apply** — `python <clone>/docs/tools/update-aidocs.py apply --root . --clone <clone> --new <ref>`. It performs only `add`, `update` and `delete`, then writes the stamp: new `commit:`, `updated:`, same `source:` and `declined:` lines. It leaves a path alone that needs you, and writes no stamp while a `conflict` or `unknown-base` remains (exit 2; `--stamp-anyway` overrides). Rerun it after you resolved them. Save the `drift` entries before the stamp moves: a later `plan` no longer shows them.

6. **Handle what remains**:
   - `conflict`, `unknown-base` (no baseline: read the file against the new version, keep it or take upstream with the user): show the user both diffs, the local change against the baseline and the upstream change (`git -C <clone> diff <old> <new> -- <path>`). Ask before touching. When the upstream change is a self-contained addition that the customization doesn't touch, merge it in by hand, keep every local line, and flag it in the report.
   - `drift`: port the relevant template changes into the filled copy by hand.
   - A file the user does not want among the `add`s: delete it and add its `declined:` line, with the reason, to the stamp. Decline a template by its filled path, which its `add` row names: `declined: .cursorrules | <reason>`, never `.cursorrules.template`. A project without GitHub issues or a Projects board declines the issue agent and tools: [which ones](../setup/SKILL.md#step-2--apply).

7. **Verify and report** — run `python docs/tools/check-docs.py`; fix errors the update introduced. Then summarize: updated / added / deleted / skipped (project-owned) / conflicts / template-drift notices. Recommend `/maintain full` — it surfaces the judgment-level drift (stale filled copies, unported template changes) that the update deliberately cannot touch.

## Method-layer retirement

aiDocs no longer ships a development workflow; method belongs to the project's method stack (see the Method Stack table in `skills-and-agents.md`). The filled `coding-guidelines.md` and activated skills are project-owned and usually customized, so this is a **port, then delete** — never a plain delete.

1. **Find the project-only lines** — diff the filled copy against the template at the stamp commit (`git show <old>:docs/coding-guidelines.template.md | diff --strip-trailing-cr -Z - docs/coding-guidelines.md`). Same for each activated skill against its `SKILL.md.template`. Where there is no template to diff (workflow kept in a project-own skill or a customized `docs/AGENTS.md`), read the file line by line and split rules from steps as in step 2. Then read the **template-origin** lines too: a real repo policy that arrived unchanged from the template ("never commit directly to `main`") is invisible in that diff and would vanish with the file — keep it as a rule.
2. **Keep rules, drop steps.** A project fact moves to its home: branching and PR targets → `release.md` / `development.md`; test tiers, commands, path→category mapping → `testing.md`; constraints, ask-the-owner-first areas, done-checks, anti-patterns → `architecture-rules.md`; commands and procedures run against the system → `development.md`. Step sequences, step tracking, stop-and-wait choreography, generic ask-the-user lists and the PR template are method: drop them. No `release.md` → branching goes to `development.md`. Already documented elsewhere → link, don't restate. A rule that was seen on every task only because it lived in the always-read workflow file (e.g. a security-review trigger) keeps its home but gets a pointer row in `architecture-rules.md`, so it doesn't drop out of sight.
3. **Ops repos: order can be the safety property.** Where a sequence protects a live system (snapshot *before* change, verify *before* capture), express it as a precondition rule in `architecture-rules.md`; a numbered command procedure in `development.md` may stay. When unsure whether a line is a safety fact or method, keep it as a rule.
4. **No invented content.** `testing.md` declined and the test skills hold only placeholders → drop them. An unmodified `SKILL.md.template` left in the project is upstream-owned: delete silently.
5. **Forced edits in project-owned files.** The retirement leaves dead references that only the project's files carry, so this migration is the one exception to "never modify project-owned files" — limited to: the Companion-skill line and the "skill auto-reads this file" intro sentence in the filled `architecture-rules.md` (if present); "coding workflow step 8.5" in the filled `tools/jobs.md` (now: pre-PR contract in `AGENTS.md`); the retired rows in `skills-and-agents.md`, any section they leave empty and any "declined" note about them, plus the new Method Stack section from the template; the stamp's `source:` line if it still names the pre-move repo URL; project meta-agents that audit or bootstrap the agent ecosystem and encode the old layout as procedure (they need a semantic rewrite, not a path swap). Then sweep the **whole repo** — docs, `.claude/`, root wrappers, code, CI workflows, git hooks, wiki — case-insensitively for `coding-guidelines`, `CODING_GUIDELINES`, `coding-workflow`, `skills/architecture-rules`, `test-runner`, `test-recommender`, a bare `workflow`, the names of project-own skills that held the workflow, `step 8.5`, `10-step`, `10 steps`, and "Step N" references to the old numbering; fix or report each hit. Typical finds: `/test-runner` inside `jobs.md` job details, agent→skill links, a `PER_PROJECT` mirror in a project script. Historical changelog entries stay.
6. **Mirrors and line endings.** Skills mirrored for other tools (`.agents/skills/`, `.codex/`) are usually generated: remove the retired names from the generator's list and regenerate — hand-deleted mirror folders come back on the next sync. Scripted edits must be EOL-aware; exact-match replaces miss on CRLF working trees, so make every replace assert that it matched.
7. **Record the port** — a table, one row per project-only line or tight group: source → new home, or "dropped: method". In a dispatched rollout (agent without a live user) the PR carrying this table is the confirmation the deletions require; the owner merges.

## Rules

- Never modify project-owned files, ever — not even formatting (sole exception: the forced edits named in a migration section)
- `apply` deletes only a file that equals the baseline. Read the plan's `delete` rows first; ask about anything else
- If the ownership class of a file is ambiguous, treat it as project-owned and report it
