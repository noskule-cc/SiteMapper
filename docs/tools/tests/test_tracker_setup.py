import io
import json
import os
import re
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from loader import TOOLS, load

setup = load("tracker-setup.py")
REPO = "acme/app"
ALL_TYPES = ["Epic", "Feature", "Story", "Task", "Bug", "Spike", "Refactor", "Documentation", "Idea"]
STATUS_OPTIONS = "Status options"


class FakeGitHub:
    def __init__(self, types=(), labels=(), board=None, variable=None, secrets=("PROJECT_TOKEN",)):
        self.types, self.labels, self.secrets = list(types), list(labels), list(secrets)
        self.board, self.variable = board, variable
        self.writes, self.queries, self.serial = [], [], 0

    def new_id(self):
        self.serial += 1
        return f"id{self.serial}"

    def options(self, options):
        return [{**option, "id": option.get("id") or self.new_id()} for option in options]

    def run(self, cmd, input=None, **kwargs):
        def answer(out="", code=0, err=""):
            return subprocess.CompletedProcess(cmd, code, stdout=out, stderr=err)

        if cmd[:4] == ["gh", "api", "graphql", "--input"]:
            body = json.loads(input)
            name = re.search(r"\{ (\w+)\(input", body["query"])[1]
            self.writes.append(name)
            return answer(json.dumps({"data": {name: getattr(self, name)(**body["variables"]["input"])}}))
        if cmd[:3] == ["gh", "api", "graphql"]:
            self.queries.append(cmd[4])
            return answer(json.dumps({"data": self.query(cmd[4])}))
        if cmd[:3] == ["gh", "label", "create"]:
            self.writes.append("label")
            self.labels.append(cmd[3])
            return answer()
        if cmd[:3] == ["gh", "variable", "set"]:
            self.writes.append("variable")
            self.variable = cmd[cmd.index("--body") + 1]
            return answer()
        if cmd[:2] == ["gh", "api"]:
            path = next(part for part in cmd[2:] if not part.startswith("-"))
            if path.endswith("/views"):
                if path != "orgs/acme/projectsV2/1/views":
                    return answer(code=1, err="gh: Not Found (HTTP 404)")
                self.writes.append("view")
                self.board["views"]["nodes"].append(self.rest_view(**json.loads(input)))
                return answer()
            if path.startswith("users/"):
                return answer("Organization")
            if path.endswith("variables/TRACKER_PROJECT") and self.variable:
                return answer(self.variable)
            if path.endswith("/actions/secrets"):
                return answer("\n".join(self.secrets))
            return answer(code=1, err="gh: Not Found (HTTP 404)")
        return answer(code=1, err="unexpected command")

    def query(self, query):
        if "projectV2(number" in query:
            return {"organization": {"projectV2": self.board}}
        boards = []
        if self.board:
            boards = [{"number": 1, "title": self.board["title"], "closed": False, "owner": {"login": "acme"}}]
        return {"repository": {
            "id": "R", "owner": {"id": "O", "login": "acme"},
            "issueTypes": {"nodes": [{"name": name} for name in self.types]},
            "projectsV2": {"nodes": boards},
            "labels": {"pageInfo": {"hasNextPage": False, "endCursor": None},
                       "nodes": [{"name": name} for name in self.labels]}}}

    def createProjectV2(self, ownerId, title, repositoryId):
        self.board = fresh_board(title)
        return {}

    def linkProjectV2ToRepository(self, projectId, repositoryId):
        self.board["repositories"]["nodes"].append({"nameWithOwner": REPO})
        return {}

    def createProjectV2Field(self, projectId, name, dataType, singleSelectOptions):
        self.board["fields"]["nodes"].append(
            {"id": self.new_id(), "databaseId": self.new_id(), "name": name, "dataType": dataType,
             "options": self.options(singleSelectOptions)})
        return {}

    def updateProjectV2Field(self, fieldId, singleSelectOptions):
        field = next(f for f in self.board["fields"]["nodes"] if f["id"] == fieldId)
        field["options"] = self.options(singleSelectOptions)
        return {}

    def rest_view(self, name, layout, filter, group_by=(), sort_by=()):
        names = {f["databaseId"]: f["name"] for f in self.board["fields"]["nodes"]}
        made = view(self.new_id(), name, layout.upper() + "_LAYOUT", filter)
        made["groupByFields"]["nodes"] = [{"name": names[i]} for i in group_by]
        made["sortByFields"]["nodes"] = [{"field": {"name": names[i]}} for i, _ in sort_by]
        return made

    def updateProjectV2View(self, viewId, **changes):
        next(v for v in self.board["views"]["nodes"] if v["id"] == viewId).update(changes)
        return {}


def view(id, name, layout, filter):
    return {"id": id, "name": name, "layout": layout, "filter": filter,
            "groupByFields": {"nodes": []}, "sortByFields": {"nodes": []}}


def field(name, *options):
    return {"id": f"f-{name}", "databaseId": f"d-{name}", "name": name, "dataType": "SINGLE_SELECT",
            "options": [{"id": f"o-{o}", "name": o, "color": "GRAY", "description": ""} for o in options]}


def fresh_board(title="Board", fields=None, views=None, repositories=(REPO,)):
    """What GitHub gives a new board: three Status options, one view, six enabled workflows."""
    return {
        "id": "P", "title": title, "url": "https://github.com/orgs/acme/projects/1",
        "repositories": {"nodes": [{"nameWithOwner": r} for r in repositories]},
        "fields": {"nodes": (fields if fields is not None else [field("Status", "Todo", "In Progress", "Done")])
                   + [{"id": "f-parent", "databaseId": "d-parent", "name": "Parent issue", "dataType": "PARENT_ISSUE"}]},
        "views": {"nodes": views if views is not None else [view("v1", "View 1", "TABLE_LAYOUT", "")]},
        "workflows": {"nodes": [{"name": name, "enabled": True} for name in setup.WORKFLOWS]},
    }


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "docs").mkdir()
        self.tools = self.root / "docs/tools"
        self.tools.mkdir()
        (self.tools / "tracker-in-progress.yml").write_text("name: tracker-in-progress\n", encoding="utf-8")
        (self.root / "docs/issue-tracker.md").write_text(
            "## Labels\n\n| Label | Wiki pages |\n|---|---|\n| `ui` | `ui-*.md` |\n| `<feature>` | x |\n",
            encoding="utf-8")

    def run_setup(self, github, *args):
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": REPO}, clear=True), \
                mock.patch.object(setup, "ROOT", self.root), \
                mock.patch.object(setup, "TOOLS", self.tools), \
                mock.patch.object(setup.subprocess, "run", github.run), \
                redirect_stdout(out), redirect_stderr(err):
            code = setup.main(list(args))
        return code, out.getvalue() + err.getvalue()

    def states(self, output):
        rows = re.findall(r"(?m)^(ok|missing|differs|manual) +(.*?)(?:  .*)?$", output)
        return {item: state for state, item in rows}

    def options(self, github, name):
        found = next(f for f in github.board["fields"]["nodes"] if f["name"] == name)
        return [(o["id"], o["name"]) for o in found["options"]]


class Board(Case):
    def test_the_plan_changes_nothing(self):
        github = FakeGitHub(board=fresh_board(repositories=()))
        code, out = self.run_setup(github, "--project", "acme/1", "--test-kind", "Device check")
        self.assertEqual((code, github.writes), (1, []))
        self.assertFalse((self.root / setup.WORKFLOW_FILE).exists())
        self.assertEqual(self.states(out)[STATUS_OPTIONS], "missing")

    def test_a_board_created_from_nothing_converges(self):
        github = FakeGitHub(types=ALL_TYPES)
        code, out = self.run_setup(github, "--create-board", "App", "--test-kind", "Device check", "--apply")
        left = {item: state for item, state in self.states(out).items() if state != "ok"}
        self.assertEqual((left, code), ({}, 0))
        self.assertEqual([name for _, name in self.options(github, "Status")], setup.tracker.STATUSES)
        self.assertEqual([name for _, name in self.options(github, "Human action")], ["Decide", "Device check"])
        self.assertEqual({v["name"]: v["filter"] for v in github.board["views"]["nodes"]},
                         {v.name: v.filter for v in setup.VIEWS})
        self.assertEqual(github.variable, "acme/1")
        self.assertEqual((self.root / setup.WORKFLOW_FILE).read_bytes(),
                         (self.tools / "tracker-in-progress.yml").read_bytes())
        self.assertIn("Pull request linked to issue → Review", out)

    def test_a_second_apply_writes_nothing(self):
        github = FakeGitHub()
        self.run_setup(github, "--create-board", "App", "--test-kind", "Device check", "--apply")
        github.writes.clear()
        self.run_setup(github, "--create-board", "App", "--apply")
        self.assertEqual(github.writes, [])

    def test_a_created_board_is_found_again_when_the_variable_was_never_set(self):
        github = FakeGitHub(board=fresh_board("App"))
        self.run_setup(github, "--create-board", "App", "--apply")
        self.assertNotIn("createProjectV2", github.writes)
        self.assertEqual(github.variable, "acme/1")

    def test_todo_becomes_backlog_and_every_option_keeps_its_id(self):
        github = FakeGitHub(board=fresh_board(), variable="acme/1")
        github.board["fields"]["nodes"][0] = field("Status", "Todo", "Blocked", "In Progress", "Done")
        _, out = self.run_setup(github, "--apply")
        options = self.options(github, "Status")
        self.assertEqual([name for _, name in options], ["Backlog", "Blocked", *setup.tracker.STATUSES[1:]])
        ids = dict((name, id) for id, name in options)
        self.assertEqual((ids["Backlog"], ids["In Progress"], ids["Done"], ids["Blocked"]),
                         ("o-Todo", "o-In Progress", "o-Done", "o-Blocked"))
        self.assertEqual(self.states(out)[STATUS_OPTIONS], "ok")

    def test_only_the_missing_parts_are_added_and_user_parts_survive(self):
        board = fresh_board(
            fields=[field("Status", *setup.tracker.STATUSES), field("Priority", "High", "Urgent"),
                    field("Human action", "Decide", "Field test")],
            views=[view("v1", "View 1", "TABLE_LAYOUT", "label:ui"),
                   view("v2", "Bugs", "TABLE_LAYOUT", "label:mine")])
        github = FakeGitHub(board=board, variable="acme/1", labels=["UI"])
        code, out = self.run_setup(github, "--apply")
        states = self.states(out)
        self.assertEqual(states["view Bugs"], "differs")
        self.assertEqual(github.writes.count("updateProjectV2Field"), 1)
        self.assertEqual(self.options(github, "Priority"),
                         [("o-High", "High"), ("o-Urgent", "Urgent"), (mock.ANY, "Medium"), (mock.ANY, "Low")])
        self.assertEqual(self.options(github, "Human action"),
                         [("o-Decide", "Decide"), ("o-Field test", "Field test")])
        filters = {v["name"]: v["filter"] for v in github.board["views"]["nodes"]}
        self.assertEqual((filters["View 1"], filters["Bugs"], filters["Backlog"]),
                         ("label:ui", "label:mine", "-status:Done"))
        self.assertNotIn("ui", github.labels)  # "UI" is the same label to GitHub
        self.assertEqual(code, 1)

    def test_reset_views_rewrites_a_differing_view(self):
        board = fresh_board(views=[view("v2", "Bugs", "BOARD_LAYOUT", "label:mine")])
        github = FakeGitHub(types=ALL_TYPES, board=board, variable="acme/1")
        self.run_setup(github, "--apply", "--reset-views")
        bugs = github.board["views"]["nodes"][0]
        self.assertEqual((bugs["layout"], bugs["filter"]), ("TABLE_LAYOUT", "type:Bug -status:Done"))

    def test_without_native_types_the_views_filter_on_type_labels(self):
        github = FakeGitHub(types=["Task", "Bug"], board=fresh_board(), variable="acme/1")
        self.run_setup(github, "--apply")
        filters = {v["name"]: v["filter"] for v in github.board["views"]["nodes"]}
        self.assertEqual((filters["Epics"], filters["Bugs"]),
                         ("label:type:epic -status:Done", "type:Bug -status:Done"))

    def test_a_missing_human_action_field_is_not_guessed(self):
        github = FakeGitHub(board=fresh_board(), variable="acme/1")
        _, out = self.run_setup(github, "--apply")
        self.assertEqual(self.states(out)["Human action field"], "manual")
        self.assertNotIn("Human action", [f["name"] for f in github.board["fields"]["nodes"]])

    def test_a_disabled_workflow_and_an_absent_secret_are_left_to_the_user(self):
        github = FakeGitHub(board=fresh_board(), variable="acme/1", secrets=())
        github.board["workflows"]["nodes"][0]["enabled"] = False
        _, out = self.run_setup(github, "--apply")
        states = self.states(out)
        self.assertEqual((states["workflow Item closed"], states["secret PROJECT_TOKEN"]), ("manual", "manual"))
        self.assertIn("https://github.com/orgs/acme/projects/1/workflows", out)


    def test_a_refused_change_is_reported_and_the_others_still_run(self):
        github = FakeGitHub(board=fresh_board(), variable="acme/1")

        def run(cmd, **kwargs):
            if "updateProjectV2Field" in (kwargs.get("input") or ""):
                return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="no permission")
            return FakeGitHub.run(github, cmd, **kwargs)

        github.run = run
        code, out = self.run_setup(github, "--apply")
        self.assertEqual(code, 1)
        self.assertIn(f"FAILED   {STATUS_OPTIONS}: no permission", out)
        self.assertIn("view", github.writes)


class ReviewFindings(Case):
    def test_an_unfiltered_view_of_the_users_is_not_refiltered(self):
        github = FakeGitHub(board=fresh_board(views=[view("v9", "Ready", "TABLE_LAYOUT", "")]), variable="acme/1")
        _, out = self.run_setup(github, "--test-kind", "Device check", "--apply")
        self.assertEqual(self.states(out)["view Ready"], "differs")
        self.assertEqual(github.board["views"]["nodes"][0]["filter"], "")

    def test_an_added_option_leaves_the_users_order(self):
        board = fresh_board(fields=[field("Status", *setup.tracker.STATUSES), field("Priority", "Urgent", "High", "Medium")])
        github = FakeGitHub(board=board, variable="acme/1")
        self.run_setup(github, "--apply")
        self.assertEqual([name for _, name in self.options(github, "Priority")], ["Urgent", "High", "Medium", "Low"])

    def test_a_field_in_another_case_differs(self):
        board = fresh_board(fields=[field("Status", *setup.tracker.STATUSES), field("priority", "High", "Medium", "Low")])
        _, out = self.run_setup(FakeGitHub(board=board, variable="acme/1"))
        self.assertEqual(self.states(out)["Priority field"], "differs")

    def test_create_board_does_not_change_another_named_board(self):
        github = FakeGitHub(board=fresh_board("Old"), variable="acme/1")
        _, out = self.run_setup(github, "--create-board", "New", "--apply")
        self.assertEqual((self.states(out)["board"], set(github.writes)), ("differs", {"label"}))

    def test_a_board_of_another_owner_is_not_linked(self):
        github = FakeGitHub(board=fresh_board(repositories=()))
        _, out = self.run_setup(github, "--project", "someone/1", "--apply")
        self.assertEqual(self.states(out)["repository link"], "ok")
        self.assertNotIn("linkProjectV2ToRepository", github.writes)

    def test_an_organization_issue_field_is_not_updated(self):
        priority = {**field("Priority"), "isIssueField": True}
        github = FakeGitHub(board=fresh_board(fields=[field("Status", *setup.tracker.STATUSES), priority]),
                            variable="acme/1")
        _, out = self.run_setup(github, "--apply")
        self.assertEqual(self.states(out)["Priority field"], "differs")
        self.assertNotIn("updateProjectV2Field", github.writes)

    def test_options_that_differ_only_in_case_all_survive(self):
        board = fresh_board(fields=[field("Status", *setup.tracker.STATUSES),
                                    field("Priority", "high", "Urgent", "High", "Medium")])
        github = FakeGitHub(board=board, variable="acme/1")
        self.run_setup(github, "--apply")
        self.assertEqual(self.options(github, "Priority"), [("o-high", "high"), ("o-Urgent", "Urgent"),
                         ("o-High", "High"), ("o-Medium", "Medium"), (mock.ANY, "Low")])

    def test_a_human_action_field_in_another_case_differs(self):
        board = fresh_board(fields=[field("Status", *setup.tracker.STATUSES), field("human action", "Decide", "X")])
        states = self.states(self.run_setup(FakeGitHub(board=board, variable="acme/1"))[1])
        self.assertEqual((states["Human action field"], states["view Human"]), ("differs", "manual"))

    def test_a_view_that_needs_a_field_nobody_creates_is_manual(self):
        github = FakeGitHub(board=fresh_board(), variable="acme/1")
        _, out = self.run_setup(github, "--apply")
        self.assertEqual(self.states(out)["view Human"], "manual")
        self.assertNotIn("FAILED", out)

    def test_a_repository_that_is_not_owner_name_exits_2(self):
        err = io.StringIO()
        with redirect_stderr(err):
            code, _ = self.run_setup(FakeGitHub(), "--repo", "app")
        self.assertEqual(code, 2)


class PlainIssues(Case):
    def test_only_labels_are_created_and_no_board_is_touched(self):
        github = FakeGitHub(types=["Task", "Bug", "Feature"])
        code, out = self.run_setup(github, "--apply")
        self.assertEqual(code, 0, out)
        self.assertEqual(set(github.writes), {"label"})
        self.assertFalse([q for q in github.queries if "projectsV2" in q], "plain mode needs no project scope")
        self.assertEqual(sorted(github.labels),
                         ["type:documentation", "type:epic", "type:idea", "type:refactor", "type:spike",
                          "type:story", "ui"])

    def test_the_label_column_is_found_by_its_header(self):
        (self.root / "docs/issue-tracker.md").write_text(
            "## Labels\n\n| Group | Label | Covers |\n|---|---|---|\n| app | `ui` | screens |\n", encoding="utf-8")
        code, out = self.run_setup(FakeGitHub(types=ALL_TYPES, labels=["ui"]))
        self.assertEqual(self.states(out).get("label ui"), "ok", out)

    def test_only_the_first_row_of_a_labels_table_is_its_header(self):
        tables = {
            "a data cell says Label": "| Label | Covers |\n|---|---|\n| `ui` | Label |\n| `api` | y |\n",
            "no closing pipes": "| Label\n|---\n| `ui`\n| `api`\n",
            "an escaped pipe before the column": "| Group | Label |\n|---|---|\n| a \\| b | `ui` |\n| c | `api` |\n",
            "a table without a Label header comes first": "| Group |\n|---|\n| x |\n\n| Label |\n|---|\n| `ui` |\n| `api` |\n",
        }
        for name, table in tables.items():
            with self.subTest(name):
                self.assertEqual(setup.labels_table("## Labels\n\n" + table), ["ui", "api"])

    def test_an_unfilled_labels_table_is_manual(self):
        (self.root / "docs/issue-tracker.md").write_text(
            "## Labels\n\n| Label | Wiki pages |\n|---|---|\n| `<feature>` | x |\n", encoding="utf-8")
        code, out = self.run_setup(FakeGitHub(types=ALL_TYPES))
        self.assertEqual((code, self.states(out)), (1, {"feature labels": "manual"}))


class NotGitHub(Case):
    def test_another_host_exits_2_and_says_github_only(self):
        def run(cmd, **kwargs):
            if cmd[0] == "git":
                return subprocess.CompletedProcess(cmd, 0, stdout="git@gitlab.com:acme/app.git\n", stderr="")
            return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="no GitHub host")

        err = io.StringIO()
        with mock.patch.dict(os.environ, {}, clear=True), \
                mock.patch.object(setup.subprocess, "run", run), redirect_stderr(err):
            self.assertEqual(setup.main([]), 2)
        self.assertIn("GitHub only", err.getvalue())


TEMPLATE = TOOLS.parent / "issue-tracker.template.md"


@unittest.skipUnless(TEMPLATE.is_file(), "setup renamed the template; upstream tests it")
class Template(unittest.TestCase):
    def setUp(self):
        self.text = TEMPLATE.read_text(encoding="utf-8")

    def rows(self, heading):
        section = re.search(rf"(?ms)^### {heading}\n(.*?)(?=^###? )", self.text)[1]
        table = re.search(r"(?m)(?:^\|.*\n)+", section)[0].splitlines()
        return [[cell.strip() for cell in line.strip("|").split("|")] for line in table[2:]]

    def test_the_views_table_is_the_scripts(self):
        layouts = {"Table": "TABLE_LAYOUT", "Board": "BOARD_LAYOUT"}
        declared = []
        for name, layout, filter, _ in self.rows("Views"):
            group = re.search(r"grouped by ([\w ]+)", filter)
            sort = re.search(r"sorted by ([\w ]+)", filter)
            declared.append(setup.View(name, layouts[layout], re.search(r"`([^`]+)`", filter)[1],
                                       group and group[1].strip(), sort and sort[1].strip()))
        self.assertEqual(declared, setup.VIEWS)

    def test_the_status_columns_are_the_scripts(self):
        self.assertEqual([row[0].strip("*") for row in self.rows("Status columns")], setup.tracker.STATUSES)


if __name__ == "__main__":
    unittest.main()
