#!/usr/bin/env python3
"""Create, complete or repair the issue-tracker setup of a repository (issue-tracker.md).

Reads what GitHub has now, compares it with the standard, and prints one line per item:

  ok       as the standard wants it
  missing  --apply adds it
  differs  there, but not as the standard wants it; change it by hand
           (a view's filter or layout: --apply --reset-views rewrites it)
  manual   no API can do it, or the script cannot know the value

Without --apply nothing changes. --apply never deletes or renames what a user made,
except: the Status option "Todo" becomes "Backlog" and an unfiltered "View 1" becomes
the Backlog view, both keeping their IDs. Rerun it at any time.

A board is set up when one is named (--project, $TRACKER_PROJECT, the repository
variable TRACKER_PROJECT) or --create-board is given; otherwise only the labels of a
plain-issues setup. Tracker setup supports GitHub only.

Stdlib only; talks to GitHub through the `gh` CLI (must be logged in; a board needs
the `project` scope: gh auth refresh -s project).

Exit 0: every item ok. Exit 1: something is left, manual items included.
Exit 2: GitHub could not be read, or the repository is not on GitHub.

Usage:
  python docs/tools/tracker-setup.py [--apply] [--repo <owner>/<name>]
      [--project <owner>/<number> | --create-board "<title>"]
      [--test-kind <name> ...] [--reset-views]
"""

import argparse
import json
import os
import re
import subprocess
import sys
from importlib import util
from pathlib import Path
from typing import Callable, Literal, NamedTuple, Optional

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent.parent
sys.path.insert(0, str(TOOLS))
import tracker  # noqa: E402

_spec = util.spec_from_file_location("check_issues", TOOLS / "check-issues.py")
check_issues = util.module_from_spec(_spec)
_spec.loader.exec_module(check_issues)


PRIORITIES = list(tracker.PRIORITY_ORDER)

OPTION_STYLES = {
    "Backlog": ("GRAY", "Ideas, future work, unprioritized"),
    "Refine": ("PURPLE", "Needs refinement or a precondition before it is actionable"),
    "Ready": ("BLUE", "Refined; actionable once nothing blocks it"),
    "In Progress": ("YELLOW", "Being worked on"),
    "Needs decision": ("RED", "Stopped on a decision only a human can make"),
    "Review": ("ORANGE", "PR open"),
    "Test": ("PINK", "Merged; a manual test is still owed"),
    "Done": ("GREEN", "Nothing owed"),
    "High": ("RED", ""),
    "Medium": ("YELLOW", ""),
    "Low": ("GRAY", ""),
    tracker.DECIDE: ("RED", "Answer the questions in the issue"),
}
TEST_KIND_STYLE = ("BLUE", "")

WORKFLOWS = [
    "Item closed",
    "Pull request merged",
    "Pull request linked to issue",
    "Item added to project",
    "Auto-close issue",
    "Auto-add sub-issues to project",
]


class View(NamedTuple):
    name: str
    layout: str
    filter: str
    group: Optional[str] = None
    sort: Optional[str] = None


VIEWS = [
    View("Backlog", "TABLE_LAYOUT", "-status:Done"),
    View("Refine", "TABLE_LAYOUT", "status:Refine", group="Parent issue"),
    View("Epics", "TABLE_LAYOUT", "type:Epic -status:Done"),
    View("Bugs", "TABLE_LAYOUT", "type:Bug -status:Done", sort="Priority"),
    View("Ready", "TABLE_LAYOUT", "status:Ready no:milestone", sort="Priority"),
    View("Focus", "BOARD_LAYOUT", "has:milestone -status:Done"),
    View("Human", "TABLE_LAYOUT", "has:human-action", group=tracker.HUMAN_FIELD),
]

VARIABLE = "TRACKER_PROJECT"
SECRET_NAME = "PROJECT_TOKEN"
WORKFLOW_FILE = ".github/workflows/tracker-in-progress.yml"



class ReadError(Exception):
    pass


class WriteError(Exception):
    pass


def run_gh(*args, stdin=None):
    return subprocess.run(["gh", *args], input=stdin, capture_output=True, text=True, encoding="utf-8")


def write(*args, stdin=None):
    result = run_gh(*args, stdin=stdin)
    if result.returncode != 0:
        raise WriteError(result.stderr.strip())
    return result.stdout


def mutate(name, fields, select="clientMutationId"):
    input_type = name[0].upper() + name[1:] + "Input"
    query = f"mutation($input: {input_type}!) {{ {name}(input: $input) {{ {select} }} }}"
    out = write("api", "graphql", "--input", "-",
                stdin=json.dumps({"query": query, "variables": {"input": fields}}))
    return json.loads(out)["data"][name]


def rest_value(path, jq):
    result = run_gh("api", path, "--jq", jq)
    if result.returncode == 0:
        return result.stdout.strip()
    if "HTTP 404" in result.stderr:
        return None
    raise ReadError(f"gh api {path} failed: {result.stderr.strip()}")


REPOSITORY_QUERY = """
query($owner: String!, $name: String!, $cursor: String) {
  repository(owner: $owner, name: $name) {
    id
    owner { id login }
    issueTypes(first: 50) { nodes { name } }
    labels(first: 100, after: $cursor) { pageInfo { hasNextPage endCursor } nodes { name } }
  }
}
"""

LINKED_BOARDS_QUERY = """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    projectsV2(first: 100) {
      nodes { number title closed owner { ... on Organization { login } ... on User { login } } }
    }
  }
}
"""

BOARD_QUERY = """
query($owner: String!, $number: Int!) {
  %s(login: $owner) {
    projectV2(number: $number) {
      id title url
      repositories(first: 100) { nodes { nameWithOwner } }
      fields(first: 50) { nodes {
        ... on ProjectV2FieldCommon { id databaseId name dataType }
        ... on ProjectV2SingleSelectField { isIssueField options { id name color description } } } }
      views(first: 50) { nodes {
        id name layout filter
        groupByFields(first: 5) { nodes { ... on ProjectV2FieldCommon { name } } }
        sortByFields(first: 5) { nodes { field { ... on ProjectV2FieldCommon { name } } } } } }
      workflows(first: 30) { nodes { name enabled } }
    }
  }
}
"""


def read_repository(repo):
    owner, name = repo.split("/")
    labels, cursor = [], None
    while True:
        data = tracker.gh_graphql(REPOSITORY_QUERY, owner=owner, name=name, cursor=cursor)["repository"]
        labels += [label["name"] for label in data["labels"]["nodes"]]
        if not data["labels"]["pageInfo"]["hasNextPage"]:
            break
        cursor = data["labels"]["pageInfo"]["endCursor"]
    return {
        "name": repo,
        "id": data["id"],
        "owner": data["owner"],
        "labels": {label.casefold() for label in labels},
        "types": {t["name"].lower() for t in (data["issueTypes"] or {}).get("nodes", [])},
    }


def linked_board(repo, title):
    owner, name = repo.split("/")
    boards = tracker.gh_graphql(LINKED_BOARDS_QUERY, owner=owner, name=name)["repository"]["projectsV2"]["nodes"]
    return [f"{b['owner']['login']}/{b['number']}" for b in boards
            if b and not b["closed"] and b["title"] == title]


def read_board(project):
    owner, number = project.split("/")
    kind = tracker.owner_kind(owner)
    data = tracker.gh_graphql(BOARD_QUERY % kind, tolerate="Could not resolve to a ProjectV2",
                              owner=owner, number=int(number))
    return data and data[kind]["projectV2"]




class Finding(NamedTuple):
    item: str
    state: Literal["ok", "missing", "differs", "manual"]
    detail: str = ""
    fix: Optional[Callable[[], object]] = None


def labels_table(text):
    section = re.search(r"(?ms)^## Labels[ \t]*$(.*?)(?=^## |\Z)", text)
    labels, in_table, column = [], False, None
    for line in (section.group(1) if section else "").splitlines():
        if not line.startswith("|"):
            in_table = False
            continue
        cells = [cell.strip() for cell in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
        if not in_table:
            in_table, column = True, cells.index("Label") if "Label" in cells else None
            continue
        cell = cells[column] if column is not None and column < len(cells) else ""
        if cell.strip("-: "):
            labels += [name for name in re.findall(r"`([^`]+)`", cell) or [cell]
                       if not name.startswith("<")]
    return labels


def label_checks(repo):
    def label(name):
        item = f"label {name}"
        if name.casefold() in repo["labels"]:
            return Finding(item, "ok")
        return Finding(item, "missing", "create the label",
                       lambda: write("label", "create", name, "--repo", repo["name"]))

    types = [label(tracker.TYPE_LABEL_PREFIX + kind)
             for kind in check_issues.LEVELS if kind not in repo["types"]]
    path = ROOT / "docs" / "issue-tracker.md"
    names = labels_table(path.read_text(encoding="utf-8")) if path.is_file() else []
    if not names:
        return types + [Finding("feature labels", "manual",
                                "fill the Labels table in docs/issue-tracker.md, then rerun")]
    return types + [label(name) for name in names]


def new_option(name):
    color, description = OPTION_STYLES.get(name, TEST_KIND_STYLE)
    return {"name": name, "color": color, "description": description}


def merged_options(existing, wanted):
    """An existing option is sent with its id, so the API keeps it and the items that hold it."""
    matched = {}
    for name in wanted:
        match = (next((o for o in existing if o["name"] == name), None)
                 or next((o for o in existing if o["name"].casefold() == name.casefold()), None))
        if match and match["id"] not in {o["id"] for o in matched.values()}:
            matched[name] = match
    options = [matched.get(name) or new_option(name) for name in wanted]
    standard, before = {o["id"] for o in matched.values()}, None
    for option in existing:
        if option["id"] not in standard:
            # An option the standard does not use stays behind the one it followed.
            at = next(i for i, o in enumerate(options) if o is before) + 1 if before else 0
            options.insert(at, option)
        before = option
    return options, [name for name in wanted if name not in matched]


def field_checks(board, test_kinds):
    fields = {f["name"]: f for f in board["fields"]["nodes"] if f}
    miscased_fields = {name.casefold(): name for name in fields}

    def single_select(name, wanted, ordered=False, rename=None):
        item = "Status options" if name == "Status" else f"{name} field"
        field = fields.get(name)
        if field is None and name.casefold() in miscased_fields:
            return Finding(item, "differs", f"rename the field '{miscased_fields[name.casefold()]}' to '{name}' by hand")
        if field is None:
            return Finding(item, "missing", "create it with " + ", ".join(wanted), lambda: mutate(
                "createProjectV2Field", {"projectId": board["id"], "name": name, "dataType": "SINGLE_SELECT",
                                         "singleSelectOptions": [new_option(o) for o in wanted]}))
        if field.get("isIssueField"):
            return Finding(item, "differs", f"'{name}' is the organization's issue field, which tracker.py "
                           "does not read; remove it from the board, then rerun")
        if field["dataType"] != "SINGLE_SELECT":
            return Finding(item, "differs", f"'{field['name']}' is not a single-select field")
        existing, renamed = field["options"], ""
        if rename:
            old, new = rename
            names = [o["name"].casefold() for o in existing]
            if new.casefold() not in names and old.casefold() in names:
                existing = [{**new_option(new), "id": o["id"]} if o["name"].casefold() == old.casefold() else o
                            for o in existing]
                renamed = f"{old} becomes {new}"
        options, added = merged_options(existing, wanted)
        if added or renamed:
            detail = "; ".join(filter(None, [renamed, added and "add " + ", ".join(added)]))
            return Finding(item, "missing", detail, lambda: mutate(
                "updateProjectV2Field", {"fieldId": field["id"], "singleSelectOptions": options}))
        names = [o["name"] for o in existing]
        miscased = [f"'{o}' to '{w}'" for w in wanted for o in names
                    if o.casefold() == w.casefold() and w not in names]
        if miscased:
            return Finding(item, "differs", "rename by hand: " + ", ".join(miscased))
        if ordered and [o for o in names if o in wanted] != wanted:
            return Finding(item, "differs", "order by hand: " + ", ".join(wanted))
        extra = [o for o in names if o not in wanted]
        return Finding(item, "ok", extra and "also has " + ", ".join(extra) or "")

    findings = [single_select("Status", tracker.STATUSES, ordered=True, rename=("Todo", "Backlog")),
                single_select("Priority", PRIORITIES, ordered=True)]

    wanted = list(dict.fromkeys([tracker.DECIDE, *test_kinds]))
    human = fields.get(tracker.HUMAN_FIELD)
    others = [o for o in (human or {}).get("options", []) if o["name"].casefold() != tracker.DECIDE.casefold()]
    finding = single_select(tracker.HUMAN_FIELD, wanted)
    if finding.state == "differs":
        return findings + [finding]
    if not test_kinds and not others and (human is None or finding.state == "ok"):
        finding = Finding(finding.item, "manual", "name the manual test kinds: --test-kind <name>")
    elif not test_kinds and finding.state == "ok":
        finding = finding._replace(detail="")
    return findings + [finding]


def wanted_filter(view, types):
    return re.sub(r"^type:(\w+)",
                  lambda m: m[0] if m[1].lower() in types else f"label:type:{m[1].lower()}", view.filter)


def view_checks(project, board, types, reset, usable):
    views = {}
    for view in board["views"]["nodes"]:
        views.setdefault(view["name"].casefold(), view)

    def update(view_id, **changes):
        return lambda: mutate("updateProjectV2View", {"viewId": view_id, **changes})

    def create(view, wanted):
        """Only the REST call sets grouping and sorting, and only when it creates the view."""
        fields = {f["name"]: f["databaseId"] for f in read_board(project)["fields"]["nodes"] if f}
        absent = [name for name in (view.group, view.sort) if name and name not in fields]
        if absent:
            raise WriteError(f"the board has no field '{absent[0]}' yet; add it, then rerun")
        body = {"name": view.name, "layout": view.layout.split("_")[0].lower(), "filter": wanted}
        if view.group:
            body["group_by"] = [fields[view.group]]
        if view.sort:
            body["sort_by"] = [[fields[view.sort], "asc"]]
        owner, number = project.split("/")
        scope = "orgs" if tracker.owner_kind(owner) == "organization" else "users"
        write("api", f"{scope}/{owner}/projectsV2/{number}/views", "-X", "POST", "--input", "-",
              stdin=json.dumps(body))

    findings, adopted = [], None
    for view in VIEWS:
        item, wanted = f"view {view.name}", wanted_filter(view, types)
        needs = view.group or view.sort
        found = views.get(view.name.casefold())
        first = views.get("view 1")
        if (found is None and view.name == "Backlog" and first
                and first["layout"] == view.layout and not (first["filter"] or "").strip()):
            adopted = first["name"]
            findings.append(Finding(item, "missing", f"'{adopted}' becomes {view.name}, filter {wanted}",
                                    update(first["id"], name=view.name, filter=wanted)))
        elif found is None and needs and needs not in usable:
            findings.append(Finding(item, "manual", f"needs the field '{needs}' first"))
        elif found is None:
            findings.append(Finding(item, "missing", f"create it, filter {wanted}",
                                    lambda view=view, wanted=wanted: create(view, wanted)))
        else:
            current = " ".join((found["filter"] or "").split())
            if found["layout"] == view.layout and current == wanted:
                findings.append(Finding(item, "ok"))
            else:
                findings.append(Finding(
                    item, "differs", f"has {found['layout']} '{current}', wants {view.layout} '{wanted}'"
                    + ("" if reset else " (--reset-views rewrites it)"),
                    update(found["id"], layout=view.layout, filter=wanted) if reset else None))

        for kind, how, attribute in (("grouping", "group by", view.group), ("sorting", "sort by", view.sort)):
            if not attribute or found is None:
                continue
            nodes = found.get("groupByFields" if kind == "grouping" else "sortByFields", {}).get("nodes", [])
            names = [(node if kind == "grouping" else node["field"])["name"] for node in nodes]
            done = names[:1] == [attribute]
            findings.append(Finding(f"view {view.name} {kind}", "ok" if done else "manual",
                                    "" if done else f"{how} {attribute} in the view's menu, then save"))

    declared = {view.name.casefold() for view in VIEWS}
    extra = [v["name"] for v in board["views"]["nodes"]
             if v["name"].casefold() not in declared and v["name"] != adopted]
    if extra:
        findings.append(Finding("other views", "ok", "kept: " + ", ".join(extra)))
    return findings


def board_checks(repo, project, board, test_kinds, reset_views):
    linked = any(r["nameWithOwner"].casefold() == repo["name"].casefold()
                 for r in board["repositories"]["nodes"])
    if linked:
        link = Finding("repository link", "ok")
    elif project.split("/")[0].casefold() != repo["owner"]["login"].casefold():
        link = Finding("repository link", "ok", "none: GitHub links a board only to its owner's repositories")
    else:
        link = Finding("repository link", "missing", f"link {repo['name']} to the board", lambda: mutate(
            "linkProjectV2ToRepository", {"projectId": board["id"], "repositoryId": repo["id"]}))
    findings = [
        Finding("board", "ok", f"{project} '{board['title']}'"),
        link,
    ]
    fields = field_checks(board, test_kinds)
    usable = {f["name"] for f in board["fields"]["nodes"] if f} | {
        finding.item.removesuffix(" field") for finding in fields if finding.fix}
    findings += fields + view_checks(project, board, repo["types"], reset_views, usable)

    enabled = {w["name"]: w["enabled"] for w in board["workflows"]["nodes"]}
    findings += [Finding(f"workflow {name}", "ok") if enabled.get(name) else
                 Finding(f"workflow {name}", "manual", f"enable it at {board['url']}/workflows")
                 for name in WORKFLOWS]

    variable = rest_value(f"repos/{repo['name']}/actions/variables/{VARIABLE}", ".value")
    if variable is None:
        findings.append(Finding(
            f"variable {VARIABLE}", "missing", f"set it to {project}",
            lambda: write("variable", "set", VARIABLE, "--repo", repo["name"], "--body", project)))
    elif variable.casefold() == project.casefold():
        findings.append(Finding(f"variable {VARIABLE}", "ok"))
    else:
        findings.append(Finding(f"variable {VARIABLE}", "differs", f"is {variable}, not {project}"))

    return findings + [workflow_file_check(), secret_check(repo["name"])]


def workflow_file_check():
    source, target = TOOLS / "tracker-in-progress.yml", ROOT / WORKFLOW_FILE
    item = "workflow file"
    if not source.is_file():
        return Finding(item, "manual", "docs/tools/tracker-in-progress.yml is absent; take it from aiDocs")

    def copy():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())

    if not target.is_file():
        return Finding(item, "missing", f"copy it to {WORKFLOW_FILE}, then commit it", copy)
    if target.read_text(encoding="utf-8") != source.read_text(encoding="utf-8"):
        return Finding(item, "differs", f"{WORKFLOW_FILE} is not the docs/tools/ copy")
    return Finding(item, "ok")


def secret_check(repo):
    item = f"secret {SECRET_NAME}"
    for path in (f"repos/{repo}/actions/secrets", f"repos/{repo}/actions/organization-secrets"):
        result = run_gh("api", "--paginate", path, "--jq", ".secrets[].name")
        if result.returncode == 0 and SECRET_NAME in result.stdout.split():
            return Finding(item, "ok")
    return Finding(item, "manual", "store a token that can write the board (issue-tracker.md, Board script)")


def evaluate(args, name):
    repo = read_repository(name)
    findings = label_checks(repo)
    project = (args.project or os.environ.get(VARIABLE)
               or rest_value(f"repos/{name}/actions/variables/{VARIABLE}", ".value"))
    named = bool(project)
    if not project and args.create_board:
        titled = linked_board(name, args.create_board)
        if len(titled) > 1:
            return findings + [Finding("board", "manual", f"{' and '.join(titled)} are both titled "
                                       f"'{args.create_board}'; name one with --project")], None, True
        project = titled[0] if titled else None
    if not project:
        if not args.create_board:
            return findings, None, False
        title = args.create_board
        return findings + [Finding(
            "board", "missing", f"create '{title}' under {repo['owner']['login']}; its items follow",
            lambda: mutate("createProjectV2", {"ownerId": repo["owner"]["id"], "title": title,
                                               "repositoryId": repo["id"]}))], None, True
    if not tracker.BOARD.fullmatch(project):
        raise ReadError(f"the board {project!r} is not <owner>/<number>")
    board = read_board(project)
    if board is None:
        return findings + [Finding("board", "manual", f"{project} does not exist; name another board "
                                   f"or unset {VARIABLE} and pass --create-board")], None, True
    if named and args.create_board and board["title"] != args.create_board:
        return findings + [Finding("board", "differs", f"{VARIABLE} names {project} '{board['title']}', not "
                                   f"'{args.create_board}'; drop --create-board or unset {VARIABLE}")], None, True
    return findings + board_checks(repo, project, board, args.test_kind, args.reset_views), board, True




def apply_fixes(args, name):
    tried = set()
    while True:
        fixes = [f for f in evaluate(args, name)[0] if f.fix and f.item not in tried]
        if not fixes:
            return
        for finding in fixes:
            tried.add(finding.item)
            try:
                finding.fix()
                print(f"applied  {finding.item}")
            except (WriteError, OSError, SystemExit) as error:
                print(f"FAILED   {finding.item}: {error.code if isinstance(error, SystemExit) else error}")


def report(findings, board, board_mode, applying):
    print("Mode: board" if board_mode else
          "Mode: plain issues (no board named; --project or --create-board sets one up)")
    width = max((len(f.item) for f in findings), default=0)
    for f in findings:
        print(f"{f.state:8} {f.item:{width}}  {f.detail}".rstrip())
    counts = {state: sum(f.state == state for f in findings)
              for state in ("ok", "missing", "differs", "manual")}
    print("\n" + ", ".join(f"{count} {state}" for state, count in counts.items()))
    if not applying and any(f.fix for f in findings):
        print("Nothing changed. Run again with --apply.")
    if board:
        print(f"\nConfirm by hand at {board['url']}/workflows (no API shows a workflow's target):\n"
              "  Pull request linked to issue → Review\n"
              "  Item added to project → Backlog")
    return 0 if counts["ok"] == len(findings) else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--apply", action="store_true", help="add what is missing")
    parser.add_argument("--repo", help="<owner>/<name>; default: $GITHUB_REPOSITORY, then the current repository")
    which = parser.add_mutually_exclusive_group()
    which.add_argument("--project", help="the board as <owner>/<number>; default: $TRACKER_PROJECT, then the "
                       "repository variable TRACKER_PROJECT")
    which.add_argument("--create-board", metavar="TITLE",
                       help="create a board under the repository's owner when none is named")
    parser.add_argument("--test-kind", action="append", default=[], metavar="NAME",
                        help=f"a {tracker.HUMAN_FIELD} option for a kind of manual test; repeatable")
    parser.add_argument("--reset-views", action="store_true",
                        help="with --apply: rewrite a view whose filter or layout differs")
    args = parser.parse_args(argv)
    tracker.utf8_output()
    try:
        name = tracker.resolve_repo(args.repo)
        if not re.fullmatch(r"[^/\s]+/[^/\s]+", name):
            raise ReadError(f"the repository {name!r} is not <owner>/<name>")
        if args.apply:
            apply_fixes(args, name)
            print()
        return report(*evaluate(args, name), applying=args.apply)
    except (ReadError, OSError, SystemExit) as error:
        message = error.code if isinstance(error, SystemExit) else error
        print(f"could not read GitHub: {message}\nTracker setup supports GitHub only.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
