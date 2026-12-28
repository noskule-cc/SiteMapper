# Documentation Guidelines

## Core Principle

> Document what a seasoned developer or AI agent would need to **reconstruct** the project on the same platform, or **translate** it to another platform — skip what they already know.

## Information Minimalism

Before adding documentation, run the 3-question test — *needed? wrong without it? duplicate?* — defined once in [INFORMATION_MINIMALISM.md](INFORMATION_MINIMALISM.md). Fail any question → don't write it.

### What to Document

| Type | When | Example |
|------|------|---------|
| **Behavioral intent** | Expected outcome matters | `// Session survives rotation — user expects no data loss` |
| **Constraint rationale** | A limit/threshold exists | `// 500ms debounce — faster causes UI jank on low-end devices` |
| **Domain knowledge** | Values a dev wouldn't know | `// RMSSD typically 20-200ms for healthy adults` |
| **Non-obvious "why"** | Decision isn't self-evident | `// Room over DataStore: need relational queries for history` |
| **Quirks/workarounds** | Platform or device-specific | `// PLATFORM: Coospo BLE requires 500ms post-connect delay` |
| **Complex behavior** | Signature doesn't tell the story | `@param windowMillis Sliding window; resets on new session` |

### What to Skip

- What the code does (read the code)
- Obvious parameters (`@param id The ID`)
- Standard patterns the platform expects (ViewModel lifecycle, Composable structure)
- Commented-out code (delete it)

### Platform-Specific Marker

Use one marker for platform-specific quirks that need evaluation when porting:

```kotlin
// PLATFORM: Coospo BLE requires 500ms post-connect delay before notifications work
```

Everything *without* this marker is implicitly cross-platform intent. No separate INTENT marker needed — if it's not platform-specific, it's a requirement.

## Documentation Levels

| Location | Contains | Examples |
|----------|----------|----------|
| **Code** (docstrings, comments) | Intent, rationale, edge cases, API behavior | Function docs, inline "why" comments |
| **/docs folder** | Developer operations, platform guides, contribution workflow | Build, test, run, release, agent behavior |
| **Wiki** | How software functions (user perspective), architecture, domain concepts | Features, behavior, system design |

## Doc-System Layer Model

The documentation set is partitioned by **content, not audience**. Every audience (LLM, developer, user) follows references into every source, so audience cannot be the partitioning key — instead, each content type has exactly one home and everything else links to it (single source of truth).

**Two content axes:**

| Axis | Home | Organized by | Answers |
|------|------|--------------|---------|
| **Feature/behavior** | Wiki | user-facing features | "What does the software do, and why?" |
| **Operations/code** | `/docs` | developer operations and code structure | "How do I build, test, navigate, and release?" |

Within the axes, every file belongs to exactly one **layer**, which decides who maintains it and what verifies it:

| Layer | Files | Maintained by | Verified by |
|-------|-------|---------------|-------------|
| **Fixed standard** | UPPERCASE docs, and the shipped skills, agents and tool scripts | upstream aiDocs, via `/update-aidocs` | `check-docs.py` |
| **Curated** | filled templates and lowercase project files | the project, by hand | `check-docs.py` + `validation-docs` |
| **Generated** | code maps, dependency overviews | project tooling — never hand-edited | regeneration |
| **Wiki** | wiki pages | the project, by hand | `validation-docs` (wiki scope) |

**Derivable content is generated, non-derivable content is curated.** If tooling can produce it from code (structure overviews, dependency maps), don't hand-write it — the reader has the code, so it fails Q2 of the minimalism test, and it rots. Hand-curate only what code cannot reveal (rationale, feature→code mapping, failure modes).

**Feature map vs wiki:** `feature-map.md` (curated, in `/docs`) is a *routing table* — feature → entry point, gotchas, failure-mode hints — for triage by agents working in-repo. The wiki feature page owns behavior and rationale; the map links to it and never restates it, and the wiki never carries entry points.

How the pieces route and verify each other:

```mermaid
flowchart TB
    CODE["Code<br/>intent comments, docstrings"]
    subgraph DOCS["docs/ — operations/code axis"]
        FIXED["Fixed standard (UPPERCASE)<br/>AGENTS, INDEX, guidelines"]
        CURATED["Curated (lowercase)<br/>development, testing, ..."]
        GENERATED["Generated<br/>code maps"]
    end
    subgraph WIKI["Wiki — feature/behavior axis"]
        PAGES["features-*, architecture-*,<br/>domain pages"]
    end
    FIXED -->|"routes: INDEX,<br/>situational refs"| CURATED
    CURATED -->|"behavior?<br/>link, don't restate"| PAGES
    PAGES -->|"implementation?<br/>link back"| CURATED
    GENERATED -.->|"regenerated from"| CODE
    CHECK["check-docs.py (CI)"] -.->|verifies| DOCS
    VDOCS["validation-docs"] -.->|verifies| DOCS
    VDOCS -.->|verifies| WIKI
    VLLM["validation-llm"] -.->|"tests entry path"| FIXED
```

### Repo vs. Agent Memory

The axes and layers place content inside the project. One question comes first: does a fact belong to the project at all, or only to one agent? An agent keeps stores that the project never sees:

| Store | Who sees it | Lasts | Reviewed in a PR |
|-------|-------------|-------|------------------|
| Session transcript, scratch files | one session | until a restart or cleanup | no |
| Agent memory | one user on one machine | across that user's sessions | no |
| Code, `/docs`, wiki, issues, PRs | everyone on the project | as long as the project | yes |

**Test:** would an agent of a teammate, on another machine with empty memory, need this fact? Then it belongs to the project, in its single home:

| Fact | Home |
|------|------|
| Decision, finding, test result of a task | its issue or PR |
| Evidence, such as before-and-after images or logs | a PR comment |
| Rule for agents working on this project, including a correction the user gave once | the project's root `AGENTS.md`, or the skill it belongs to |
| How the software behaves, how-tos | wiki |
| Build, test, release steps | `/docs` |

Agent memory keeps only what is personal to one user or machine (preferences, accounts, local paths) and pointers to the project home of a fact. When a session ends, nothing the project needs is left only in the transcript, the scratch files, or memory. Never commit session transcripts: they are large, cannot be reviewed, and carry private data.

### Code Documentation

Apply Information Minimalism. Document only what isn't obvious from reading the code.

**Technical Debt:**

```kotlin
// TODO: Brief description of what's needed
// TODO(#123): With issue reference if tracked
```

### /docs Folder

Documents platform-specific setup, development, and testing.

**File Naming:**

- **UPPERCASE** — Fixed standard files, kept as-is in every project (e.g. `AGENTS.md`, `DOCUMENTATION_GUIDELINES.md`)
- **lowercase** — Project-specific content files (e.g. `development.md`, `issue-tracker.md`)
- **`*.template.md`** — Templates to copy and fill per project (e.g. `development.template.md`); the filled copy drops the `.template` suffix
- **Skills and agents** live in `.claude/` with lowercase hyphenated names, registered in `skills-and-agents.md`

The casing doubles as the update contract: `/update-aidocs` may overwrite UPPERCASE and `*.template.md` files (upstream-owned) but never lowercase project files. Outside `docs/` casing says nothing: the `fixed` list in `tools/standard-set.json` names the upstream-owned skills, agents and scripts.

**Before writing:** Check `INDEX.md` to avoid duplication
**After writing:** Update the index

### Wiki

Documents how software **functions** (user perspective), not how code **works** (implementation).

**File Naming:** Section prefix + descriptive name

```
architecture-overview.md
features-heart_rate_zones.md
devices-ble-polar.md
```

**Before writing:** Check wiki index to avoid duplication
**After writing:** Update the sidebar

#### Structure: Behavior, Rationale, Components

A wiki page describes the feature for **any** platform. Per-platform sections (`## Android Implementation`, `## iOS Implementation`), class names and OS API names do not belong on it: they are obvious from the code, go stale with every refactor, and tie the page to one port. A platform quirk that changes the behaviour goes inline, marked `PLATFORM:`; file and class maps are the code index's job.

Sections in this order; drop a section when it would be empty:

| Section | Holds |
|---------|-------|
| `## What It Does` | The behaviour from the user's perspective: what starts it, what the user sees, what ends it |
| `## Why It Matters` | The decisions and their rationale with the decisive numbers; the alternatives that were rejected and why |
| `## How It Works` | The mechanism: phases, rules, limits, each limit with the reason for its value. Diagram the parts that are hard to hold in the head (see [Diagrams](#diagrams)) |
| `## On Screen`, `## After the Session` | What the user sees live and afterwards (feature pages) |
| `## Caveats` | Known limits, linking to the evidence instead of restating it |
| `## Open Questions` | One line per open issue that can still change the design, linked |
| `## Implementation` | The components as **roles**, not classes: a flow diagram of roles and data, and a table *role → what only it knows*. Tuning constants by meaning ("stage bounds 160–240 s"), not by identifier. Link the test lane and the page's [acceptance scenarios](#acceptance-scenarios) |
| `## Related Documentation` | Links |

A page states **current** behaviour. How the feature used to work belongs in the changelog and the issues; keep one sentence on why a decision changed, with a link.

**Rejected alternatives: one line each.** A rebuild that does not know what was rejected tries it again. Under `## Why It Matters`, write one line per rejected alternative: the alternative, the deciding reason with its number if it has one, and the link to the issue or PR. The full reasoning stays there (see [a link takes the place of a question](INFORMATION_MINIMALISM.md#underlying-principle)).

- List only an alternative that a rebuilder could try again: it was built and removed, or it was proposed and turned down. At most three per page.
- Without an issue or PR to link, the line has no link, and the reason must be complete in the line.

```markdown
# Device Connection

## What It Does
Users pair a heart rate device once. The app reconnects on launch; a manual
disconnect holds until the user reconnects.

Disconnected → Connecting → Connected → Disconnected

## Why It Matters
- Auto-reconnect saves time for daily workouts
- Respecting a manual disconnect prevents battery drain
- Rejected: reconnect after a manual disconnect. The strap stayed awake and lost about 30% charge overnight (#12).

## How It Works
The reconnect rules, with a state diagram once the lifecycle has more than
three states.

## Implementation
| Role | What only it knows |
|------|--------------------|
| Device manager | Which source is active and the reconnect policy |
| Device source, one per protocol | PLATFORM: BLE scanning needs the location permission on Android; some straps need a post-connect delay before notifications |
```

Whoever reads the page can implement the feature on any platform; nothing on it has to be translated first.

#### Acceptance Scenarios

A rebuild is equivalent when it passes the same acceptance scenarios. A scenario states one behaviour in terms of what the user does and sees, so it holds on every platform. A unit test cannot do this: it is tied to one platform's code.

- **Platform-neutral.** No class names, no OS API names. The suggested format is Given / When / Then.
- **One source.** A scenario is written once, in the repository. The tests of each platform implement it. A wiki page links its scenarios and never copies them.
- **Location per project.** Whoever writes the first scenario adds the location and the format to `testing.md`, as a link. `check-docs.py` then fails if the location is gone.

A project without code has no scenarios.

## Diagrams

Use [Mermaid](https://mermaid.js.org/) fenced code blocks — GitHub renders these natively in repo markdown and wiki pages. Apply Information Minimalism: only add diagrams that pass the 3-question test.

**Colour: strokes, never fills.** Readers render markdown in both light and dark themes. A
`classDef ... fill:#c8e6c9,color:#1b5e20` is a light-mode assumption — the fill is applied, but
the renderer's dark theme supplies its own label colour and wins on specificity, so the text
washes out to near-invisible. Set `stroke`, `stroke-width` and `stroke-dasharray` and leave
`fill` and `color` alone; the theme then always supplies a contrasting label.

**Good fit:** state machines, multi-component interactions, data flow across layers, DB schema.

| Mermaid type | Use for |
|---|---|
| `stateDiagram-v2` | Lifecycle, connection states |
| `sequenceDiagram` | Component interactions over time |
| `flowchart` | Decision logic, branching workflows |
| `erDiagram` | Database schema |
| `classDiagram` | Architecture overview (simplified) |

**Conventions:**

- Place inline in the markdown file where relevant
- Add a brief caption sentence before each diagram
- Keep under ~15 nodes — split or simplify if larger
- **Fallback to SVG** in `docs/images/` for visuals Mermaid can't express

## Examples

**Good** — rationale, platform quirk, domain knowledge:

```kotlin
// 500ms debounce — faster causes UI jank on mid-range devices (Pixel 4a, Galaxy A52)
// PLATFORM: Coospo H808S requires 500ms post-connect delay; Polar H10/Garmin work immediately
// RMSSD typically 20-200ms for healthy adults; outside range → likely sensor noise
```

**Bad** — obvious or mechanics-only:

```kotlin
// Get the heart rate        → obvious from name
// Delays for 500ms          → says what, not why
// @param userId The user ID → obvious parameter
```

## Periodic Validation

Invoke the `validation-docs` agent (`.claude/agents/validation-docs.md`) at the project's cycle-end event; `/maintain full` dispatches it (see `tools/jobs.md`).
Run the Knowledge Test after major restructuring or new project setup. Your session starts the fresh reader, and the `validation-llm` agent writes and scores the questions (see [Running the Knowledge Test](../.claude/agents/validation-llm.md#running-the-knowledge-test)).
The Rebuild check tests the purpose itself, whether a reader with only the wiki can rebuild a feature; `/maintain full` runs it for the feature areas that changed (see [Rebuild check](tools/STANDARD_JOBS.md#rebuild-check)).
Applies to both docs/ and wiki/.

---

**Last Updated:** 2026-12-26
