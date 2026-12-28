# Issue Tracker

Project management using GitHub Issues. Adopted from the aiDocs framework.

**Proposals, open decisions and planned work live here — not in the repo.** There
is no `docs/proposals/` folder: a decision not yet made is an issue, so it has one
home, a discussion thread and a close state. See `knowledge-placement.md`.

## Conventions

Types, labels and fields are discoverable via the GitHub API. These rules aren't:

1. **Use issue types** for classification — not labels
2. **Use labels** for the feature area the issue touches
3. **Label the feature, not the data.** Most issues need one label
4. **Use the sub-issue feature** to link children to their parent; the
   [hierarchy](#hierarchy) says which type sits where
5. **Set the estimate** — Fibonacci (1, 2, 3, 5, 8, 13), stated in the body
6. **Title format** — imperative verb + concise description
7. **Epic estimate** — sum of its sub-issue estimates
8. **Update the wiki** when closing an issue that adds significant
   functionality — see the Wiki Mapping table below
9. **Sign as an agent, on the first line** — if you are an AI agent, open every
   issue body and every comment with your name
   (`*Filed by <agent/model name> (AI agent)*`, for a comment `*Posted by …*`), then a
   blank line. At the top, because a reader should know who wrote a text before
   reading it, not after scrolling to the end. Humans never sign
10. **Link prerequisites** with GitHub's native "blocked by" relation, never in
    prose — the epic's work graph is built from it
11. **Link PRs to issues** — `Closes #N` only when the PR leaves nothing owed,
    else `Part of #N`

### Estimate scale

| Points | Complexity                                         |
|--------|----------------------------------------------------|
| 1      | Trivial — config change, copy fix                  |
| 2      | Small — single file, data already available        |
| 3      | Medium — new component, aggregation logic          |
| 5      | Large — schema migration, new data capture, multi-file |
| 8      | XL — architectural change, cross-cutting concern   |
| 13     | XXL — epic-scale, should probably be split         |

### Available types

`Task` · `Bug` · `Feature` · `Spike` · `Documentation` · `Story` · `Refactor` ·
`Epic` · `Idea`

Set the type with the GraphQL API — the `gh` CLI has no `--type` flag:

```bash
gh api graphql -f query='mutation{updateIssue(input:{
  id:"<issue-node-id>", issueTypeId:"<type-id>"}){issue{number issueType{name}}}}'
```

Look both ids up with:

```bash
gh api graphql -f query='{repository(owner:"noskule-cc",name:"SiteMapper"){
  issueTypes(first:20){nodes{id name}} issue(number:N){id}}}'
```

## Hierarchy

| Level | Types | Closes when |
|-------|-------|-------------|
| **Epic** | Epic | its last sub-issue closes, and the owner agrees |
| **Feature** | Feature, Story | the wiki page it changes is updated |
| **Task** | Task, Bug, Spike, Refactor, Documentation, Idea | its PR merges |

[`check-issues.py`](#scripts) checks these rules:

1. At most three levels: epic, feature, task, or epic, task, sub-task
2. An epic is top level and has acceptance criteria. Every other issue's parent
   chain ends at an epic; only a bug may stay parentless, with nothing under it.
   A feature sits directly under an epic
3. Every issue has a type and a feature label (at most two)
4. A standing epic says `Standing: yes` in its body. An agent proposes closing
   an epic, the owner closes it
5. A Feature names the page it changes in a `Wiki: <page or link>` line. A spike
   ends in a decision that the affected wiki page links

## Labels

| Label | Wiki pages |
|-------|------------|
| `runner` | `architecture-runner.md`, plus `features-` pages for run behavior |

`tracker-setup.py` reads this table. When to add a label:
[Differences](#differences-from-the-aidocs-baseline).

## Wiki Mapping

The feature-area label ([Labels](#labels)), else the issue type, maps to wiki page
prefixes (see [wiki.md](wiki.md) for the wiki's structure). When closing an issue
that adds significant functionality, update the wiki page it maps to.

| Type | Wiki target |
|------|-------------|
| `Feature` touching maps or workflows | `concepts-site-map` / `concepts-workflow`, or a `features-` page |
| `Documentation` | usually `docs/` itself, not the wiki |
| `Bug` | no wiki page — unless the fix changes documented behavior |

## Epics are the unit of work

There are no milestones, sprints or releases in this repo. Work is grouped into
**EPIC issues** with sub-issues (e.g. #18, the headless runner; #27, the
dashboard). An epic closing is this project's cycle-end event — it is what
`/maintain full` binds to, see [tools/jobs.md](tools/jobs.md).

## Scripts

| Command | Does |
|---------|------|
| `python docs/tools/check-issues.py` | Checks the [hierarchy](#hierarchy) of the open issues; exit 1 on errors, exit 2 when GitHub could not be read. The `issue-writer` agent runs it after creating issues, `/maintain full` at cycle end |
| `python docs/tools/issue-graph.py <epic> [--write]` | Renders an epic's sub-issues and "blocked by" links as Mermaid; `--write` puts the graph into the epic's body between its marker lines. Never edit it by hand |
| `python docs/tools/tracker-setup.py` | Compares GitHub's labels with this document; `--apply` adds what is missing |

## Differences from the aiDocs baseline

- **No Projects v2 board.** The aiDocs rules "add every issue to the project" and
  "set Status to Backlog", its Board section and its Focus milestones do not apply
  until one exists.
- **Estimates stay.** The aiDocs baseline dropped them; here they go in the issue
  body.
- **The one feature-area label is `runner`.** The GitHub default labels that
  name a kind (`bug`, `enhancement`, `documentation`) duplicate the issue types;
  set the type instead. Do not invent a label in an issue body; check
  `gh label list` first and add a feature-area label to the repo deliberately
  if one is genuinely missing.
