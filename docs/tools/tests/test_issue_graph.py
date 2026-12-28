import io
import itertools
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from loader import load

ig = load("issue-graph.py")


def graph(text):
    return f"```mermaid\n{text}\n```"


def node(number, state="OPEN", blocked_by=(), children=None, title=None, repo="acme/app", more_blockers=False,
         more_children=False):
    """blocked_by: (number, state) or (number, state, repo)."""
    blockers = [{"number": b[0], "title": f"Outer {b[0]}", "state": b[1],
                 "repository": {"nameWithOwner": b[2] if len(b) > 2 else "acme/app"}} for b in blocked_by]
    result = {"number": number, "title": title or f"Issue {number}", "state": state,
              "repository": {"nameWithOwner": repo},
              "blockedBy": {"pageInfo": {"hasNextPage": more_blockers}, "nodes": blockers}}
    if children is not None:
        result["subIssues"] = {"pageInfo": {"hasNextPage": more_children}, "nodes": children}
    return result


def epic(*children, body="Intro", more_children=False):
    return {**node(1, children=list(children), more_children=more_children), "body": body}


class Render(unittest.TestCase):
    def block(self, *children):
        return ig.render(ig.tree(epic(*children)))

    def test_features_group_their_tasks_and_blocked_by_draws_an_arrow(self):
        text = self.block(node(2, children=[node(3), node(4, blocked_by=[(3, "OPEN")])]),
                          node(5, blocked_by=[(2, "OPEN")]))
        self.assertIn('subgraph i2["#2 Issue 2"]', text)
        self.assertIn('i3["#3 Issue 3"]', text)
        self.assertIn("i3 --> i4", text)
        self.assertIn("i2 --> i5", text)

    def test_blocker_outside_the_epic_is_shown_dashed_and_closed_ones_green(self):
        text = self.block(node(2, state="CLOSED", blocked_by=[(90, "OPEN")]))
        self.assertIn('i90["#90 Outer 90<br>outside this epic"]', text)
        self.assertIn("class i90 outside", text)
        self.assertIn("class i2 closed", text)

    def test_quotes_and_long_titles_are_made_safe(self):
        text = self.block(node(2, title='Say "hi" ' + "x" * 80))
        self.assertIn("Say 'hi'", text)
        self.assertIn("…", text)


class CrossRepository(unittest.TestCase):
    def block(self, *children):
        return ig.render(ig.tree(epic(*children)))

    def test_blocker_from_another_repo_is_not_the_local_issue_of_the_same_number(self):
        text = self.block(node(5, title="local five"), node(7, blocked_by=[(5, "CLOSED", "acme/other")]))
        self.assertIn('i5["#5 local five"]', text)
        self.assertIn('i5_acme_other["acme/other#5 Outer 5<br>outside this epic"]', text)
        self.assertIn("i5_acme_other --> i7", text)
        self.assertNotIn("i5 --> i7", text)
        self.assertIn("class i5_acme_other outside", text)
        self.assertIn("class i5_acme_other closed", text)

    def test_sub_issue_from_another_repo_keeps_its_own_node(self):
        text = self.block(node(5, title="local five"), node(5, repo="acme/other", title="their five"),
                          node(7, blocked_by=[(5, "OPEN", "acme/other")]))
        self.assertIn('i5_acme_other["acme/other#5 their five"]', text)
        self.assertIn("i5_acme_other --> i7", text)
        self.assertNotIn("outside this epic", text)


REAL = f"{ig.START}\n```mermaid\nold\n```\n{ig.END}"
SECTION = f"{ig.START}\n{graph('G')}\n{ig.END}"


class Splice(unittest.TestCase):
    def assertRefused(self, body):
        with self.assertRaisesRegex(ValueError, r"without the comment brackets \(work-graph:start\)", msg=repr(body)):
            ig.splice(body, graph("G"))

    def test_appends_then_replaces_in_place_and_a_rerun_changes_nothing(self):
        first = ig.splice("Intro\n", graph("1"))
        self.assertEqual(first, f"Intro\n\n{ig.START}\n{graph('1')}\n{ig.END}\n")
        second = ig.splice(first + "\nTail\n", graph("2"))
        self.assertEqual(second, f"Intro\n\n{ig.START}\n{graph('2')}\n{ig.END}\n\nTail\n")
        self.assertEqual(ig.splice(second, graph("2")), second)

    def test_an_empty_body_gets_only_the_section(self):
        for body in ("", "\n\n"):
            self.assertEqual(ig.splice(body, graph("G")), SECTION + "\n")

    def test_markers_named_without_brackets_are_text(self):
        body = "Write work-graph:start and `work-graph:end` around the graph.\n"
        self.assertEqual(ig.splice(body, graph("G")), body + "\n" + SECTION + "\n")
        self.assertEqual(ig.splice(body + REAL + "\n", graph("G")), body + SECTION + "\n")

    def test_broken_marker_counts_are_refused_so_notes_after_them_survive(self):
        for body in (f"Intro\n{ig.START}\nold graph\n\nMy notes\n", f"a\n{ig.END}\n", f"{REAL}\nMy notes\n{REAL}\n"):
            self.assertRefused(body)

    def test_reversed_markers_and_a_section_without_a_graph_are_refused(self):
        for body in (f"a\n{ig.END}\nmiddle\n{ig.START}\n", f"{ig.START}\nmy own notes\n{ig.END}\n"):
            self.assertRefused(body)

    def test_markers_quoted_with_brackets_are_refused_wherever_they_are(self):
        # The bodies the reviews of this PR found, each a different code shape.
        quoted_pairs = [
            f"Write `{ig.START}` and ``{ig.END}`` around the graph.\n",
            f"Example:\n\n    {ig.START}\n    {ig.END}\n",
            f"> {ig.START}\n> {ig.END}\n",
            f"~~~\n{ig.START}\n{ig.END}\n~~~\n",
            f"```\n~~~\n{ig.START}\n{ig.END}\n```\n",
            f"````\n```\n{ig.START}\n{ig.END}\n````\n",
        ]
        for quoted in quoted_pairs:
            self.assertRefused(quoted)
            self.assertRefused(f"Intro\n{REAL}\n\nHow it works:\n{quoted}")
            self.assertRefused(f"{quoted}\n{REAL}\n")
        self.assertRefused(f"Use ``{ig.START}`` as the start.\n{REAL}\nTail\n")
        self.assertRefused(f"Write ``{ig.START}`` first.\n```\nnotes\n{REAL}\nTail\n")
        self.assertRefused(f"```\nstray\n````\nexample\n````\n{REAL}\n````\n{ig.START}\n{ig.END}\n````\n")
        self.assertRefused(f"notes\n```\n```\n{ig.START}\n{ig.END}\n```\n```\n")

    def test_a_fence_in_a_list_item_does_not_expose_a_quoted_example(self):
        # Re-review of 07ed1d5, finding 1: the item's indented closer shifted every later fence.
        body = (f"- step one:\n  ```\n  code\n  ```\n{REAL}\n\n````\n{ig.START}\n```mermaid\nexample\n```\n"
                f"{ig.END}\n````\n")
        self.assertRefused(body)

    def test_unicode_line_breaks_do_not_make_a_marker_line(self):
        # Re-review of 07ed1d5, finding 2: splitlines() broke lines where GitHub does not.
        for brk in ("\u0085", " ", " ", "\f", "\v", "\x1c", "\r"):
            self.assertRefused(f"Intro{brk}{REAL}\n")
            self.assertRefused(f"{REAL}\n````{brk}{ig.START}{brk}{ig.END}{brk}````\n")
            body = f"a{brk}b\n{REAL}\nc{brk}d\n"
            self.assertEqual(ig.splice(body, graph("G")), f"a{brk}b\n{SECTION}\nc{brk}d\n")

    def test_fences_around_the_section_are_left_alone(self):
        # Fence shapes the earlier rounds refused or misread: no fence is parsed now.
        for before, after in (("Intro\n~~~\nnotes\n", "Tail\n"), ("Intro\n", "Tail\n```\n"),
                              ("Intro\n    ```\n", "    ```\n"), ("- item\n  ```\n", "")):
            body = f"{before}{REAL}\n{after}"
            self.assertEqual(ig.splice(body, graph("G")), f"{before}{SECTION}\n{after}")

    def test_a_marker_line_ending_in_a_carriage_return_is_a_marker(self):
        body = f"Intro\r\n{ig.START}\r\n```mermaid\r\nold\r\n```\r\n{ig.END}\r\nTail\r\n"
        self.assertEqual(ig.splice(body, graph("G")), f"Intro\r\n{SECTION}\r\nTail\r\n")

    def test_any_body_is_refused_or_changed_only_between_the_real_markers(self):
        plain = ["notes", "```", "~~~", "````", "- ```", "  ```", "- item\n  ```\n  code\n  ```", "Use `` ` ``.",
                 "a b", "c\u0085d\fe", "Name work-graph:start and work-graph:end."]
        quoted = [f"Write ``{ig.START}`` and `{ig.END}`.", f"    {ig.START}\n    {ig.END}",
                  f"- ```\n  ```\n````\n{ig.START}\n{ig.END}\n````", f"x {ig.START}", f"~~~\n{ig.END}\n~~~",
                  ig.START, ig.END]
        written = 0
        for before in itertools.product(plain + quoted, repeat=2):
            for after in itertools.product(plain + quoted, repeat=2):
                for parts in ((*before, *after), (*before, REAL, *after)):
                    body = "\n".join(parts) + "\n"
                    if any(piece in quoted for piece in parts):
                        self.assertRefused(body)
                        continue
                    if REAL in parts:
                        expected = "\n".join((*before, SECTION, *after)) + "\n"
                    else:
                        expected = body + "\n" + SECTION + "\n"
                    self.assertEqual(ig.splice(body, graph("G")), expected, repr(body))
                    written += 1
        self.assertGreater(written, 20000)


class Run(unittest.TestCase):
    def run_main(self, argv, issue, out=None):
        out = out or io.StringIO()
        with mock.patch.object(ig.tracker, "gh_graphql", return_value={"repository": {"issue": issue}}) as graphql, \
                mock.patch.object(ig.subprocess, "run") as run, \
                mock.patch("sys.argv", ["issue-graph.py", *argv]), redirect_stdout(out), \
                redirect_stderr(io.StringIO()) as err:
            run.return_value.returncode = 0
            try:
                code = ig.main()
            finally:
                self.run, self.graphql, self.err = run, graphql, err.getvalue()
        return code, getattr(out, "getvalue", str)(), run

    def test_default_prints_and_does_not_edit_the_issue(self):
        code, out, run = self.run_main(["1", "--repo", "acme/app"], epic(node(2)))
        self.assertEqual(code, 0)
        self.assertIn("flowchart LR", out)
        run.assert_not_called()

    def test_write_edits_the_body_once_and_skips_when_current(self):
        _, out, run = self.run_main(["1", "--repo", "acme/app", "--write"], epic(node(2)))
        self.assertIn("written", out)
        body = run.call_args.kwargs["input"]
        self.assertTrue(body.startswith("Intro\n\n" + ig.START))
        _, out, run = self.run_main(["1", "--repo", "acme/app", "--write"], epic(node(2), body=body))
        self.assertIn("already current", out)
        run.assert_not_called()

    def test_write_refuses_broken_markers_and_edits_nothing(self):
        body = f"Intro\n{ig.START}\nold\n\nMy notes\n"
        code, _, run = self.run_main(["1", "--repo", "acme/app", "--write"], epic(node(2), body=body))
        self.assertEqual(code, 2)
        self.assertIn("1 start and 0 end", self.err)
        run.assert_not_called()

    def test_a_body_with_crlf_from_a_web_edit_is_not_edited_again(self):
        _, _, run = self.run_main(["1", "--repo", "acme/app", "--write"], epic(node(2)))
        crlf = run.call_args.kwargs["input"].replace("\n", "\r\n")
        _, out, run = self.run_main(["1", "--repo", "acme/app", "--write"], epic(node(2), body=crlf))
        self.assertIn("already current", out)
        run.assert_not_called()

    def test_a_read_failure_exits_2(self):
        with mock.patch.object(ig.tracker, "gh_graphql", side_effect=SystemExit("gh api graphql failed: HTTP 502")), \
                mock.patch("sys.argv", ["issue-graph.py", "1", "--repo", "acme/app"]), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
            code = ig.main()
        self.assertEqual(code, 2)
        self.assertIn("HTTP 502", err.getvalue())

    def test_an_epic_that_does_not_exist_exits_2(self):
        code, _, _ = self.run_main(["9", "--repo", "acme/app"], None)
        self.assertEqual(code, 2)
        self.assertIn("acme/app#9 not found", self.err)

    def test_a_repo_without_an_owner_exits_2_before_gh_is_called(self):
        code, out, run = self.run_main(["1", "--repo", "app"], epic())
        self.assertEqual(code, 2)
        self.assertEqual(self.err.strip(), "--repo 'app' is not <owner>/<name>")
        self.assertEqual(out, "")
        run.assert_not_called()
        self.graphql.assert_not_called()

    def test_without_repo_the_environment_names_the_repository(self):
        with mock.patch.dict("os.environ", {"GITHUB_REPOSITORY": "acme/app"}):
            code, out, _ = self.run_main(["1"], epic(node(2)))
        self.assertEqual(code, 0)
        self.assertIn("flowchart LR", out)

    def test_without_repo_and_nowhere_to_find_one_exits_2_naming_the_ways(self):
        with mock.patch.dict("os.environ", {}, clear=True), mock.patch.object(ig.tracker, "gh_value", return_value=None):
            code, _, _ = self.run_main(["1"], epic())
        self.assertEqual(code, 2)
        self.assertIn("GITHUB_REPOSITORY", self.err)

    def test_output_survives_a_cp1252_redirect(self):
        raw = io.BytesIO()
        out = io.TextIOWrapper(raw, encoding="cp1252", errors="strict")
        self.run_main(["1", "--repo", "acme/app"], epic(node(2)), out=out)
        out.flush()
        self.assertIn("blocker → blocked".encode("utf-8"), raw.getvalue())

    def test_a_full_page_warns_and_write_refuses(self):
        cut_blockers = epic(node(2, more_blockers=True))
        code, _, run = self.run_main(["1", "--repo", "acme/app"], cut_blockers)
        self.assertEqual(code, 0)
        self.assertIn("acme/app#2", self.err)
        for issue in (cut_blockers, epic(node(2), more_children=True)):
            code, _, run = self.run_main(["1", "--repo", "acme/app", "--write"], issue)
            self.assertEqual(code, 2)
            self.assertIn("incomplete", self.err)
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
