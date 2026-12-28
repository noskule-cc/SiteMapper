#!/usr/bin/env python3
"""Mechanical half of /update-aidocs (issue #63): classify, apply, stamp.

Run the copy inside the upstream clone, so the newest logic always runs:

    python <clone>/docs/tools/update-aidocs.py plan  --root <project> --clone <clone> [--new <ref>] [--json]
    python <clone>/docs/tools/update-aidocs.py apply --root <project> --clone <clone> [--new <ref>] [--stamp-anyway]

`plan` changes nothing. `apply` performs only add, update and delete, then
writes the stamp. Exit codes: plan 0; apply 0 when the stamp was written,
2 when conflicts or unknown bases remain for the agent. Stdlib plus git.
"""

import argparse
import difflib
import importlib.util
import json
import os
import subprocess
import sys
from datetime import date
from enum import Enum
from pathlib import Path

MANIFEST = "docs/tools/standard-set.json"
STAMP = "docs/.aidocs-version"
SOURCE = "https://github.com/noskule-cc/aiDocs"
ROOTS = ("docs/", ".claude/")
WRAPPERS = ("AGENTS.md.template", "CLAUDE.md.template", ".cursorrules.template",
            ".github/copilot-instructions.md.template")
SKIP_DIRS = {"__pycache__", "node_modules"}


class Action(str, Enum):
    SAME = "same"
    ADD = "add"
    UPDATE = "update"
    DELETE = "delete"
    CONFLICT = "conflict"
    DECLINED = "declined"
    DRIFT = "drift"
    UNKNOWN_BASE = "unknown-base"


BLOCKING = {Action.CONFLICT, Action.UNKNOWN_BASE}
APPLIED = {Action.ADD, Action.UPDATE, Action.DELETE}


def git(clone, *args):
    """stdout bytes, or None when git fails (e.g. the path is absent at the ref)."""
    done = subprocess.run(["git", "-C", str(clone), *args], capture_output=True)
    return done.stdout if done.returncode == 0 else None


def show(clone, ref, path):
    return git(clone, "show", f"{ref}:{path}")


def rev(clone, ref):
    out = git(clone, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    return out.decode().strip() if out else None


def norm(raw):
    """Content with line endings and trailing whitespace ignored; None stays None."""
    if raw is None:
        return None
    lines = raw.decode("utf-8", "replace").splitlines()
    return "\n".join(line.rstrip() for line in lines).rstrip("\n")


def classify(local, old, new):
    """The one decision, on normalized contents (each may be None).
    Local is compared with new first: a file an aborted run already applied
    equals new, so a rerun reports it as same instead of a conflict."""
    if local == new:
        return Action.SAME
    if new is None:
        return Action.DELETE if local == old else Action.CONFLICT
    if local is None:
        return Action.ADD
    if old is None:
        return Action.UNKNOWN_BASE
    return Action.UPDATE if local == old else Action.CONFLICT


def changed_lines(a, b):
    diff = difflib.unified_diff(a.splitlines(), b.splitlines(), lineterm="", n=0)
    return sum(1 for d in diff if d[0] in "+-" and d[:3] not in ("+++", "---"))


def find_base(clone, ref, path, local, new):
    """Legacy adopter, no stamp: the upstream version of this path that local
    came from. An exact match is proof. The nearest ancestor (smallest diff)
    is evidence only, and local differs from it, so it never classifies as
    update. The version at the target ref is no ancestor and is skipped. Returns (old content or None, note)."""
    log = git(clone, "log", "--format=%H", ref, "--", path) or b""
    best = None
    for sha in log.decode().split():
        content = norm(show(clone, sha, path))
        if content is None or content == new:
            continue
        if content == local:
            return content, f"matches upstream {sha[:7]}"
        size = changed_lines(content, local)
        if best is None or size < best[0]:
            best = (size, sha, content)
    if best is None:
        return None, "no upstream history for this path"
    return best[2], f"nearest ancestor {best[1][:7]}, {best[0]} changed lines"


def read_stamp(root):
    try:
        text = (Path(root) / STAMP).read_text(encoding="utf-8")
    except OSError:
        return {}
    pairs = (line.partition(":") for line in text.splitlines())
    return {k: v.strip() for k, _, v in pairs if k in ("commit", "source", "updated")}


def load_check_docs():
    path = Path(__file__).with_name("check-docs.py")
    spec = importlib.util.spec_from_file_location("check_docs", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def local_files(root):
    for top in ("docs", ".claude"):
        for dirpath, dirs, files in os.walk(Path(root) / top):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for name in files:
                yield (Path(dirpath) / name).relative_to(root).as_posix()


def listed(manifest):
    return set(manifest["fixed"]) | set(manifest["templates"])


def removed_paths(root, clone, old_ref, new_sha, manifest, known):
    """Paths upstream stopped shipping. The old manifest names them. Older
    baselines have none: fall back to the deletions in the git diff. With no
    baseline, any local file whose path only exists in upstream history."""
    if old_ref:
        raw = show(clone, old_ref, MANIFEST)
        if raw:
            return sorted(listed(json.loads(raw)) - listed(manifest) - known)
        out = git(clone, "diff", "--name-status", "--no-renames", old_ref, new_sha) or b""
        rows = (line.split("\t", 1) for line in out.decode().splitlines())
        return sorted(p for s, p in rows if s == "D" and p not in known
                      and (p.startswith(ROOTS) or p in WRAPPERS))
    return sorted(p for p in local_files(root) if p not in known
                  and show(clone, new_sha, p) is None
                  and git(clone, "log", "-1", "--format=%H", new_sha, "--", p))


def build_plan(root, clone, new_ref, cd):
    """Entries {path, action, detail}. The path is the upstream path, except
    for a declined entry, which names the filled path the stamp declines."""
    new_sha = rev(clone, new_ref)
    raw = new_sha and show(clone, new_sha, MANIFEST)
    if not raw:
        sys.exit(f"update-aidocs: {new_ref} in {clone} has no {MANIFEST}")
    manifest = json.loads(raw)
    for path in listed(manifest) | set(manifest["templates"].values()):
        if Path(path).is_absolute() or ".." in Path(path).parts:
            sys.exit(f"update-aidocs: {MANIFEST} names a path outside the project: {path}")
    stamp = read_stamp(root)
    old_ref = rev(clone, stamp["commit"]) if stamp.get("commit") else None
    if not old_ref:
        print("update-aidocs: no usable stamp commit; classifying file by file "
              "against upstream history", file=sys.stderr)
    declines = cd.load_declines(Path(root), manifest)
    for message in cd.errors:
        print(f"update-aidocs: {message}", file=sys.stderr)
    cd.errors.clear()

    def read(path):
        p = Path(root) / path
        return norm(p.read_bytes()) if p.is_file() else None

    def entry(path, action, detail=""):
        return {"path": path, "action": action.value, "detail": detail}

    def decide(path, filled, new):
        local = read(path)
        note = ""
        if old_ref:
            old = norm(show(clone, old_ref, path))
        elif local is not None and local != new:
            old, note = find_base(clone, new_sha, path, local, new)
        else:
            old = None
        action = classify(local, old, new)
        if action is Action.ADD and filled in declines:
            return entry(filled, Action.DECLINED, declines[filled])
        if action is Action.ADD and filled != path:
            note = f"to decline it: 'declined: {filled} | <reason>'"
        if action is Action.CONFLICT and new is None:
            note = "removed upstream, changed locally. " + note
        return entry(path, action, note)

    plan = []
    for path in manifest["fixed"]:
        plan.append(decide(path, path, norm(show(clone, new_sha, path))))
    for path, filled in manifest["templates"].items():
        new = norm(show(clone, new_sha, path))
        if read(filled) is None:
            plan.append(decide(path, filled, new))
            continue
        old = norm(show(clone, old_ref, path)) if old_ref else None
        if not old_ref:
            plan.append(entry(path, Action.DRIFT, "no baseline: diff the template against the filled copy by hand"))
        elif old is not None and old != new:
            diff = difflib.unified_diff(old.splitlines(), new.splitlines(), "old", "new", lineterm="", n=2)
            plan.append(entry(path, Action.DRIFT, "template changed upstream\n" + "\n".join(diff)))
    known = listed(manifest) | set(manifest["templates"].values()) | set(manifest["per_project"])
    for path in removed_paths(root, clone, old_ref, new_sha, manifest, known):
        if read(path) is not None:
            plan.append(decide(path, path, None))
    return sorted(plan, key=lambda e: e["path"]), new_sha


def render(plan):
    counts = {a.value: sum(e["action"] == a.value for e in plan) for a in Action}
    lines = [f"{a}: {n}" for a, n in counts.items() if n]
    rows = [e for e in plan if e["action"] != Action.SAME.value]
    width = max([len(e["action"]) for e in rows] + [1])
    out = ["  ".join(lines) or "nothing to do", ""]
    for e in rows:
        first = e["detail"].splitlines()[0] if e["detail"] else ""
        out.append(f"{e['action']:<{width}}  {e['path']}  {first}".rstrip())
    for e in rows:
        if len(e["detail"].splitlines()) > 1:
            out += ["", f"--- {e['path']}", e["detail"]]
    return "\n".join(out)


def write_stamp(root, sha):
    path = Path(root) / STAMP
    kept = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    kept = [ln for ln in kept if not ln.startswith(("commit:", "updated:"))]
    if not any(ln.startswith("source:") for ln in kept):
        kept.insert(0, f"source: {SOURCE}")
    kept[:0] = [f"commit: {sha}"]
    kept.insert(2, f"updated: {date.today().isoformat()}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(kept) + "\n", encoding="utf-8")


def apply_plan(root, clone, plan, new_sha):
    for e in plan:
        action, target = Action(e["action"]), Path(root) / e["path"]
        if action is Action.DELETE:
            target.unlink()
        elif action in (Action.ADD, Action.UPDATE):
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(show(clone, new_sha, e["path"]))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("command", choices=["plan", "apply"])
    parser.add_argument("--root", default=".", help="the project (default: cwd)")
    parser.add_argument("--clone", default=str(Path(__file__).resolve().parents[2]),
                        help="upstream clone (default: the clone this script is in)")
    parser.add_argument("--new", default="HEAD", help="target ref (default: HEAD)")
    parser.add_argument("--json", action="store_true", help="plan as JSON")
    parser.add_argument("--stamp-anyway", action="store_true",
                        help="apply: write the stamp although conflicts remain")
    args = parser.parse_args(argv)
    plan, new_sha = build_plan(args.root, args.clone, args.new, load_check_docs())
    if args.command == "plan":
        print(json.dumps(plan, indent=2) if args.json else render(plan))
        return 0
    print(render(plan))
    apply_plan(args.root, args.clone, plan, new_sha)
    blocking = [e["path"] for e in plan if Action(e["action"]) in BLOCKING]
    if blocking and not args.stamp_anyway:
        print(f"\nstamp not written: {len(blocking)} path(s) need the agent")
        return 2
    write_stamp(args.root, new_sha)
    print(f"\nstamp written: {new_sha}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
