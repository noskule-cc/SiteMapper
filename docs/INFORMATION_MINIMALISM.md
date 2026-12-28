# The Information Minimalism Test

A 3-question framework to decide what to document. Inspired by "no part is the best part" - the best documentation is often no documentation.


## The Test

Before adding any documentation, ask these 3 questions in order:

### 1. Would a skilled developer or AI agent need this?

- **NO** → Don't document it
- **YES** → Continue to question 2

### 2. Would the reader get it wrong without this text?

The answer depends on what the reader has:

- **Behaviour** (wiki pages): the reader rebuilds or ports the project and does **not** have the code. Ask: would a rebuild without the code get this wrong? A rule that is obvious in the code, such as "thresholds round down", is lost with the code.
- **The code and its operations** (code comments, `/docs`): the reader has the code. What is obvious from structure, code or naming is not needed.

- **NO** → Don't document it
- **YES** → Continue to question 3

### 3. Does it duplicate existing content?

- **YES** → Reference instead, don't duplicate
- **NO** → Document it ✅


## Examples

| Documentation Candidate                  | Q1: Need? | Q2: Wrong without it? | Q3: Duplicate? | Decision           |
|------------------------------------------|-----------|--------------|----------------|--------------------|
| Quick Reference section linking to files | NO        | -            | -              | ❌ Don't document  |
| Why JWT over sessions                    | YES       | YES          | NO             | ✅ Document        |
| How to run `pytest`                      | NO        | -            | -              | ❌ Don't document  |
| Custom timing model rationale            | YES       | YES          | NO             | ✅ Document        |
| Installation prerequisites               | YES       | YES          | NO             | ✅ Document        |
| Git commit command syntax                | NO        | -            | -              | ❌ Don't document  |
| Architecture decision (Arc42)            | YES       | YES          | NO             | ✅ Document        |
| File naming pattern already in README    | YES       | -            | YES            | 🔗 Reference       |
| Component roles + data-flow diagram      | YES       | YES          | NO             | ✅ Document        |
| Class table on a wiki feature page       | YES       | NO (a rebuild picks its own names) | - | ❌ Roles instead   |
| Rounding rule of a formula, on the wiki  | YES       | YES (lost with the code) | NO | ✅ Document        |
| Per-OS sections on a wiki page           | NO        | -            | -              | ❌ PLATFORM: inline |
| How a feature used to work               | NO        | -            | YES (changelog)| 🔗 Reference       |
| Throwaway explanation page (HTML)        | NO        | -            | -              | ❌ Don't commit; capture the lesson on the wiki |


## When to Document

**Document:**

- Project-specific decisions and rationale
- Non-obvious architectural choices
- Configuration that affects behavior
- Design patterns unique to your project
- Trade-offs and alternatives considered
- Tribal knowledge a skilled developer or AI agent would need
- Diagrams for lifecycles, decision loops and data flows that prose makes hard to hold

**Don't document:**

- Obvious things (standard commands, basic syntax)
- Information already in structure/naming
- Details any experienced engineer would know
- Duplicate content (reference instead)
- Platform class and API names on wiki pages (describe roles; mark a quirk `PLATFORM:` inline)
- How a feature used to work (the changelog and the issues hold history)


## Underlying Principle

> "Document what a seasoned developer or AI agent would need to reconstruct the project - skip what they already know."

This test operationalizes **Information Minimalism**: each piece of documentation must earn its place by adding unique, non-obvious value.

- **Leaving something out means "use the default".** A skilled LLM reader fills every gap with the most likely default. So state every difference from the default, and leave out everything that matches it. If the field has two or more common defaults, state which one the project uses.
- **A link takes the place of a question.** In live dialog, the reader can ask for more. A subagent brief or a document has no way back to the writer. There, the link to the source is how the reader asks. So every rule points to where its reason or evidence lives.

> Noisy: The app uses Bluetooth Low Energy to connect to heart rate sensors. After connecting, it's important to wait a moment before subscribing to notifications, as some devices may need time. We use a delay of 500ms which seems to work well.
>
> Minimal: Coospo H808S: wait 500 ms after connect before subscribing to notifications. Earlier subscriptions fail silently (#123). Polar H10 and Garmin need no delay.


## Benefits

✅ **Prevents bloat** - Stops redundant content at the source
✅ **Saves time** - Less documentation to write and maintain
✅ **Improves clarity** - Signal-to-noise ratio stays high
✅ **LLM-friendly** - Simple yes/no decision tree
✅ **Actionable** - Clear framework, not vague "be minimal"


## Integration

**For projects:**

- Add this test to your CONTRIBUTING guide
- Use during code reviews: "Does this pass the 3-question test?"
- Apply to existing docs during refactoring

**For AI assistants:**

- Reference this test when writing documentation
- Apply during validation passes
- Use as decision framework for what to generate


**License:** Public Domain (CC0) - use freely
**Last Updated:** 2026-12-26
