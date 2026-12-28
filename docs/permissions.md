# Permissions

The machine-readable authorization model: **action classes × allow/ask/deny,
checked up front.** Host-independent — every executor (an LLM host, the
headless runner, anything else) enforces the same policy; only the `ask`
channel differs.

## Action classes

| Class | Covers | Default |
|-------|--------|---------|
| `read` | navigate, read, assert — changes nothing on the site | `allow` |
| `write` | creating/editing data; form submission included | `ask` |
| `auth` | logging in without a human (persona `automated`) | `ask` |
| `destructive` | deleting/overwriting data the run did not create | `deny` |

A workflow declares what it does via `effect:` (`schema/workflow.yaml`):
`read-only → read`, `mutating → write`, `destructive → destructive`. Declared,
not inferred — a runner cannot judge whether a click mutates.

## Policy

`settings.policy.permissions` in the layered settings model
(`config.yaml` → `site.yaml` → page — see `schema/settings.yaml`), typically
keyed by environment at the site scope:

```yaml
# a staging site's site.yaml
settings:
  policy:
    environment: staging
    permissions: { auth: allow, destructive: ask }
# production stays at the global defaults: write ask, auth ask, destructive deny
```

`write` stays `ask` on every tier, dev and staging included, on purpose: the
question is a breakpoint where a person checks the data before a form is
submitted. Skip it for one run only (`--yes-write`, or confirming in TeamOS).
The retired key `safe_to_submit_forms` fails `check.py`.

## Enforcement rules

- **Up front, fail fast.** The gate runs before the browser opens; a denied
  run names the class, the policy source and the environment. Never mid-flow.
- **Strictest wins, per step.** A run is gated against every site a step runs
  on — a literal `site:`, or a `$role` the chosen tier's fixtures resolve — plus
  the sites listed under `sites:`. A workflow with `tiers` resolves its tier
  first (`environment` → the app's site), so the tier's policy is what applies;
  listing a site only to reach a script is no longer needed and no longer
  widens or narrows anything.
- **`ask` needs a human.** LLM host: ask in the conversation. Headless runner:
  TTY prompt, or an explicit `--yes-write` / `--yes-destructive` flag; an
  automated login only with `--yes-auth`, never a prompt.
  Non-interactive (CI): **`ask` degrades to `deny`.**
- **In the live dashboard, the button is the ask channel.** `scripts/serve.py`
  keeps the gate server-side (the browser is untrusted UI): a `read-only` run
  just runs; where policy says `ask`, the server returns the question and the
  page's confirmation click sends consent **for that one run only** — a
  browser click can never widen policy, and `deny` is refused server-side no
  matter what the page sends.
- **Over MCP, the host's consent is the ask channel.** `scripts/mcp_server.py`
  answers an unconsented `ask` with `needs-consent` and starts nothing, and
  passes `--yes-<class>` for one run only where the preflight said `ask`.
  `deny` is refused whatever the host sends.
- **One preflight for every caller.** `preflight` in `scripts/run.py` decides
  a run without starting it: each action class the run needs, its verdict and
  the file whose rule decided it, the classes that still need consent, the
  outcome after one-run consent, and the lock key (the sites in scope, sorted,
  then the persona: `sitemapper-demo/demo-automated`).
  It opens no browser and writes nothing. `auth` is listed only when the run
  logs in by itself, and is decided by the run's lead site. The runner's gate,
  `serve.py`, `mcp_server.py` and `run.py <workflow> --preflight [--json]` all read it; the
  CLI form prints it and exits 0 whatever the outcome.
- **One recorded run per lock key on an instance.** `run.py` holds the key for
  as long as a recorded run runs, whoever started it, and refuses a second one
  (class `refused`, exit 2, no record). `--trigger schedule` first waits up to a
  minute. The operating system frees the lock when the process ends. A run
  without a record takes no lock, so a script step can start a child run on its
  parent's key.
- **`trust: verified` grants nothing.** Verified means proven to run, never
  allowed to write. The two axes stay independent.

This is the structural fix for the 2026-07-03 incident class: a destructive
teardown can no longer run blind in an environment whose policy says
`ask`/`deny`.

## Dashboard deploy (#34)

Publishing the dashboard page is gated by whose content it carries:

- **Framework page** — public content. Deploys freely to the standing artifact
  URL registered in `docs/tools/jobs.md` (automatic on push; the page's deploy
  button is the manual fallback).
- **A map repository's page** — **local by default.** The deploy button is the
  `ask` channel, same as a mutating run: the server states the question, the
  confirmation click consents to that one build. The publish target is the map
  repository's **own private Claude artifact** — registered in its
  `config.yaml` as `dashboard: artifact_url:`, created by the first publish —
  never the framework's standing URL. A Claude artifact is private to the
  owner's account until deliberately shared: **a map repository's dashboard
  artifact is never shared.** Redeploying does not scrub the artifact's
  version history — a wrong deploy stays in the history, so look at the build
  before publishing.

Either way the button only builds; publishing needs an interactive agent
session running `/deploy-dashboard` (artifact publishing is off in headless
contexts by design).

---

**Last Updated:** 2026-10-20
