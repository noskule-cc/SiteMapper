import io
import os
import subprocess
import unittest
from contextlib import redirect_stdout
from unittest import mock

from loader import load

tracker = load("tracker.py")
REPO = "acme/app"


def item(number, *, type=None, labels=(), parent=None):
    return {
        "status": {"name": "Backlog"}, "humanAction": None, "priority": None,
        "content": {
            "number": number, "title": f"Issue {number}", "state": "OPEN", "url": f"https://x/{number}", "body": "",
            "repository": {"nameWithOwner": REPO}, "milestone": None,
            "issueType": {"name": type} if type else None,
            "labels": {"nodes": [{"name": name} for name in labels]},
            "parent": {"number": parent} if parent else None,
            "blockedBy": {"nodes": []}, "comments": {"nodes": []},
        },
    }


def check_messages(*items):
    pages = iter([
        {"user": {"projectV2": {"fields": {"nodes": [{"name": "Status"}, {"name": "Priority"},
                                                    {"name": "Human action"}]},
                                "items": {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": list(items)}}}},
        {"repository": {"milestones": {"nodes": []},
                        "issues": {"pageInfo": {"hasNextPage": False, "endCursor": None},
                                   "nodes": [{"number": i["content"]["number"],
                                              "projectItems": {"nodes": [{"project": {"number": 1,
                                                                                      "owner": {"login": "acme"}}}]}}
                                             for i in items]}}},
    ])
    out = io.StringIO()
    with mock.patch.object(tracker, "gh_graphql", side_effect=lambda *a, **k: next(pages)), \
            mock.patch.object(tracker, "owner_kind", return_value="user"), redirect_stdout(out):
        tracker.cmd_check(*tracker.load_board("acme/1", REPO))
    return out.getvalue()


class TypeLabels(unittest.TestCase):
    def test_native_and_label_types_are_read_alike(self):
        self.assertEqual(tracker.single_type("Epic", []), "epic")
        self.assertEqual(tracker.single_type(None, ["ui", "type:Bug"]), "bug")
        self.assertEqual(tracker.single_type("Bug", ["type:bug"]), "bug")
        self.assertIsNone(tracker.single_type("Bug", ["type:task"]))
        self.assertIsNone(tracker.single_type(None, ["ui"]))

    def test_a_label_typed_bug_may_stay_parentless_and_a_label_typed_task_may_not(self):
        text = check_messages(item(1, labels=["type:bug"]), item(2, labels=["type:task"]))
        self.assertNotIn("#1 (Backlog) has no parent epic", text)
        self.assertIn("#2 (Backlog) has no parent epic", text)

    def test_a_label_typed_epic_is_not_warned_about(self):
        text = check_messages(item(1, labels=["type:epic"]))
        self.assertNotIn("no parent epic", text)


def fake_gh(answers):
    """A subprocess.run that answers by command prefix; any other command fails."""
    calls = []

    def run(cmd, **kwargs):
        calls.append(cmd)
        for prefix, out in answers.items():
            if cmd[:len(prefix)] == list(prefix):
                return subprocess.CompletedProcess(cmd, 0, stdout=out + "\n", stderr="")
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="no")
    run.calls = calls
    return run


REPO_VIEW = ("gh", "repo", "view")
VARIABLE = ("gh", "variable", "get", "TRACKER_PROJECT")
ORIGIN = ("git", "config", "--get", "remote.origin.url")


class Resolution(unittest.TestCase):
    """--repo and --project are optional: flag, then environment, then GitHub."""

    def resolve(self, fn, *args, env=None, answers=None):
        run = fake_gh(answers or {})
        with mock.patch.dict(os.environ, env or {}, clear=True), \
                mock.patch.object(tracker.subprocess, "run", run):
            return fn(*args), run.calls

    def test_the_repo_flag_wins_over_environment_and_gh(self):
        repo, calls = self.resolve(tracker.resolve_repo, "a/flag", env={"GITHUB_REPOSITORY": "a/env"},
                                   answers={REPO_VIEW: "a/gh"})
        self.assertEqual((repo, calls), ("a/flag", []))

    def test_the_environment_wins_over_gh(self):
        repo, calls = self.resolve(tracker.resolve_repo, env={"GITHUB_REPOSITORY": "a/env"},
                                   answers={REPO_VIEW: "a/gh"})
        self.assertEqual((repo, calls), ("a/env", []))

    def test_an_empty_variable_counts_as_unset(self):
        repo, _ = self.resolve(tracker.resolve_repo, "", env={"GITHUB_REPOSITORY": ""},
                               answers={REPO_VIEW: "a/gh"})
        self.assertEqual(repo, "a/gh")

    def test_gh_is_asked_last_and_the_origin_remote_after_it(self):
        repo, _ = self.resolve(tracker.resolve_repo, answers={REPO_VIEW: "a/gh", ORIGIN: "git@github.com:a/remote.git"})
        self.assertEqual(repo, "a/gh")
        for url in ("git@github.com:a/remote.git", "https://github.com/a/remote.git", "https://github.com/a/remote"):
            repo, _ = self.resolve(tracker.resolve_repo, answers={ORIGIN: url})
            self.assertEqual(repo, "a/remote", url)

    def test_no_repository_exits_naming_every_way(self):
        with self.assertRaises(SystemExit) as raised:
            self.resolve(tracker.resolve_repo)
        for way in ("--repo", "GITHUB_REPOSITORY", "gh repo view", "origin"):
            self.assertIn(way, raised.exception.code)

    def test_the_project_flag_wins_over_environment_and_variable(self):
        project, calls = self.resolve(tracker.resolve_project, "a/1", "a/app", env={"TRACKER_PROJECT": "a/2"},
                                      answers={VARIABLE: "a/3"})
        self.assertEqual((project, calls), ("a/1", []))

    def test_the_environment_wins_over_the_repository_variable(self):
        project, calls = self.resolve(tracker.resolve_project, None, "a/app", env={"TRACKER_PROJECT": "a/2"},
                                      answers={VARIABLE: "a/3"})
        self.assertEqual((project, calls), ("a/2", []))

    def test_the_repository_variable_is_read_from_the_resolved_repository(self):
        project, calls = self.resolve(tracker.resolve_project, None, "a/app", answers={VARIABLE: "a/3"})
        self.assertEqual(project, "a/3")
        self.assertEqual(calls, [["gh", "variable", "get", "TRACKER_PROJECT", "--repo", "a/app"]])

    def test_no_board_exits_naming_every_way(self):
        with self.assertRaises(SystemExit) as raised:
            self.resolve(tracker.resolve_project, None, "a/app")
        for way in ("--project", "TRACKER_PROJECT", "gh variable set"):
            self.assertIn(way, raised.exception.code)

    def test_a_board_that_is_not_owner_slash_number_exits(self):
        for value in ("a", "a/b", "a/1/2"):
            with self.assertRaises(SystemExit, msg=value) as raised:
                self.resolve(tracker.resolve_project, value, "a/app")
            self.assertIn(value, raised.exception.code)

    def test_main_runs_without_either_flag(self):
        seen = []
        with mock.patch.dict(os.environ, {"GITHUB_REPOSITORY": "a/app", "TRACKER_PROJECT": "a/7"}, clear=True), \
                mock.patch("sys.argv", ["tracker.py", "check"]), \
                mock.patch.object(tracker, "load_board", side_effect=lambda *a: seen.append(a) or a), \
                mock.patch.object(tracker, "cmd_check", return_value=0):
            self.assertEqual(tracker.main(), 0)
        self.assertEqual(seen, [("a/7", "a/app")])


if __name__ == "__main__":
    unittest.main()
