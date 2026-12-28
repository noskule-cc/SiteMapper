import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from loader import load

MANIFEST = "docs/tools/standard-set.json"
ENV = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]


def git(root, *args):
    done = subprocess.run(["git", "-C", str(root), *ENV, *args], check=True, capture_output=True, text=True)
    return done.stdout.strip()


def commit(repo, files, manifest=None):
    """Write files (None deletes), the manifest if given, commit, return the sha."""
    if manifest is not None:
        files = {**files, MANIFEST: json.dumps(manifest)}
    for path, text in files.items():
        target = repo / path
        if text is None:
            target.unlink()
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8", newline="")
    git(repo, "add", "-A")
    git(repo, "commit", "-m", "c")
    return git(repo, "rev-parse", "HEAD")


def manifest(fixed, templates=None):
    return {"fixed": sorted(fixed), "templates": templates or {}, "per_project": ["docs/testing.md"]}


V1 = {
    "docs/AGENTS.md": "agents 1\n", "docs/INDEX.md": "index\n", "docs/MOVING.md": "moving 1\n",
    "docs/GONE.md": "gone\n", ".claude/skills/x/SKILL.md": "skill 1\n",
    "docs/wiki.template.md": "wiki 1\n",
}
FIXED1 = ["docs/AGENTS.md", "docs/INDEX.md", "docs/MOVING.md", "docs/GONE.md", ".claude/skills/x/SKILL.md"]
V2 = {
    "docs/AGENTS.md": "agents 2\n", "docs/MOVING.md": "moving 2\n", "docs/GONE.md": None,
    "docs/NEW.md": "new\n", ".claude/skills/x/SKILL.md": "skill 2\n", "docs/wiki.template.md": "wiki 2\nmore\n",
    "docs/feature-map.template.md": "map\n", "docs/changelog.template.md": "changelog\n",
}
FIXED2 = ["docs/AGENTS.md", "docs/INDEX.md", "docs/MOVING.md", ".claude/skills/x/SKILL.md", "docs/NEW.md"]
TEMPLATES2 = {"docs/wiki.template.md": "docs/wiki.md", "docs/feature-map.template.md": "docs/feature-map.md",
              "docs/changelog.template.md": "docs/changelog.md"}


class UpdateTest(unittest.TestCase):
    """Upstream is a real git repo with two commits; the project starts as commit one."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.up, self.root = Path(tmp.name) / "up", Path(tmp.name) / "project"
        self.up.mkdir()
        git(self.up, "init", "-q")
        self.c1 = commit(self.up, V1, manifest(FIXED1, {"docs/wiki.template.md": "docs/wiki.md"}))
        self.c2 = commit(self.up, V2, manifest(FIXED2, TEMPLATES2))
        self.us = load("update-aidocs.py")
        self.cd = self.us.load_check_docs()
        for path in FIXED1:
            self.put(path, V1[path])
        self.put("docs/wiki.md", "my wiki\n")
        self.stamp(self.c1, "declined: docs/feature-map.md | not needed\n")

    def put(self, path, text, newline=None):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline=newline)

    def stamp(self, sha, extra=""):
        self.put("docs/.aidocs-version", f"commit: {sha}\nsource: https://example.test/aiDocs\nupdated: 2026-01-01\n{extra}")

    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = self.us.main([*args, "--root", str(self.root), "--clone", str(self.up), "--new", self.c2, *self.extra])
        return code, out.getvalue()

    extra = ()

    def plan(self):
        self.extra = ("--json",)
        _, out = self.run_cli("plan")
        self.extra = ()
        return {e["path"]: e for e in json.loads(out)}

    def action(self, path):
        return self.plan()[path]["action"]

    def test_same_when_local_equals_new(self):
        self.assertEqual(self.action("docs/INDEX.md"), "same")

    def test_add_when_absent_locally(self):
        self.assertEqual(self.action("docs/NEW.md"), "add")

    def test_add_for_template_with_no_filled_copy_and_no_decline(self):
        self.assertEqual(self.action("docs/changelog.template.md"), "add")

    def test_the_add_row_of_a_template_names_the_path_to_decline(self):
        self.assertIn("declined: docs/changelog.md |", self.plan()["docs/changelog.template.md"]["detail"])
        self.assertEqual(self.plan()["docs/NEW.md"]["detail"], "")

    def test_update_when_local_equals_old(self):
        self.assertEqual(self.action("docs/AGENTS.md"), "update")

    def test_delete_when_upstream_removed_and_local_equals_old(self):
        self.assertEqual(self.action("docs/GONE.md"), "delete")

    def test_conflict_when_local_differs_from_old_and_new(self):
        self.put("docs/MOVING.md", "mine\n")
        self.assertEqual(self.action("docs/MOVING.md"), "conflict")

    def test_removed_upstream_but_changed_locally_is_conflict(self):
        self.put("docs/GONE.md", "gone, edited\n")
        entry = self.plan()["docs/GONE.md"]
        self.assertEqual(entry["action"], "conflict")
        self.assertIn("removed upstream", entry["detail"])

    def test_declined_when_absent_and_the_stamp_declines_it(self):
        plan = self.plan()
        self.assertEqual(plan["docs/feature-map.md"]["action"], "declined")
        self.assertEqual(plan["docs/feature-map.md"]["detail"], "not needed")
        self.assertNotIn("docs/feature-map.template.md", plan)

    def test_drift_carries_the_upstream_template_diff(self):
        entry = self.plan()["docs/wiki.template.md"]
        self.assertEqual(entry["action"], "drift")
        self.assertIn("-wiki 1", entry["detail"])
        self.assertIn("+more", entry["detail"])
        self.assertEqual((self.root / "docs/wiki.md").read_text(), "my wiki\n")

    def test_unknown_base_when_the_file_is_new_upstream_and_local_differs(self):
        self.put("docs/NEW.md", "mine\n")
        self.assertEqual(self.action("docs/NEW.md"), "unknown-base")

    def test_claude_file_that_differs_is_conflict_never_update(self):
        self.put(".claude/skills/x/SKILL.md", "customized\n")
        self.assertEqual(self.action(".claude/skills/x/SKILL.md"), "conflict")

    def test_crlf_and_trailing_whitespace_copy_of_unchanged_file_is_update(self):
        self.put("docs/AGENTS.md", "agents 1  \n", newline="\r\n")
        self.assertEqual(self.action("docs/AGENTS.md"), "update")

    def test_apply_performs_add_update_delete_and_writes_the_stamp(self):
        code, _ = self.run_cli("apply")
        self.assertEqual(code, 0)
        self.assertEqual((self.root / "docs/AGENTS.md").read_text(), "agents 2\n")
        self.assertEqual((self.root / "docs/NEW.md").read_text(), "new\n")
        self.assertTrue((self.root / "docs/changelog.template.md").is_file())
        self.assertFalse((self.root / "docs/GONE.md").exists())
        self.assertFalse((self.root / "docs/feature-map.md").exists())
        self.assertEqual((self.root / "docs/wiki.md").read_text(), "my wiki\n")

    def test_apply_leaves_a_conflict_byte_identical_and_keeps_the_stamp(self):
        self.put("docs/MOVING.md", "mine\r\n", newline="")
        before = (self.root / "docs/MOVING.md").read_bytes()
        stamp = (self.root / "docs/.aidocs-version").read_bytes()
        code, _ = self.run_cli("apply")
        self.assertEqual(code, 2)
        self.assertEqual((self.root / "docs/MOVING.md").read_bytes(), before)
        self.assertEqual((self.root / "docs/.aidocs-version").read_bytes(), stamp)
        self.assertEqual((self.root / "docs/AGENTS.md").read_text(), "agents 2\n")

    def test_stamp_anyway_writes_the_stamp_but_still_skips_the_conflict(self):
        self.put("docs/MOVING.md", "mine\n")
        self.extra = ("--stamp-anyway",)
        code, _ = self.run_cli("apply")
        self.assertEqual(code, 0)
        self.assertEqual((self.root / "docs/MOVING.md").read_text(), "mine\n")
        self.assertIn(f"commit: {self.c2}", (self.root / "docs/.aidocs-version").read_text())

    def test_stamp_sets_commit_and_date_and_keeps_source_and_declined_lines(self):
        self.run_cli("apply")
        lines = (self.root / "docs/.aidocs-version").read_text().splitlines()
        self.assertEqual(lines[0], f"commit: {self.c2}")
        self.assertIn("source: https://example.test/aiDocs", lines)
        self.assertIn("declined: docs/feature-map.md | not needed", lines)
        self.assertNotIn("updated: 2026-01-01", lines)
        self.assertEqual(sum(ln.startswith("updated: ") for ln in lines), 1)

    def test_rerun_after_an_aborted_apply_reports_applied_files_as_same_and_finishes(self):
        (self.root / "docs/AGENTS.md").write_text("agents 2\n")  # applied, then the run died
        (self.root / "docs/GONE.md").unlink()
        plan = self.plan()
        self.assertEqual(plan["docs/AGENTS.md"]["action"], "same")
        self.assertNotIn("docs/GONE.md", plan)
        self.assertEqual(plan["docs/MOVING.md"]["action"], "update")
        code, _ = self.run_cli("apply")
        self.assertEqual(code, 0)
        self.assertEqual((self.root / "docs/MOVING.md").read_text(), "moving 2\n")
        self.assertEqual(self.action("docs/MOVING.md"), "same")

    def test_legacy_exact_match_is_the_baseline_for_an_unmodified_file(self):
        (self.root / "docs/.aidocs-version").unlink()
        entry = self.plan()["docs/AGENTS.md"]
        self.assertEqual(entry["action"], "update")
        self.assertIn(f"matches upstream {self.c1[:7]}", entry["detail"])

    def test_legacy_modified_file_gets_a_nearest_ancestor_and_is_never_update(self):
        (self.root / "docs/.aidocs-version").unlink()
        self.put("docs/AGENTS.md", "agents 1\nplus mine\n")
        entry = self.plan()["docs/AGENTS.md"]
        self.assertEqual(entry["action"], "conflict")
        self.assertIn(f"nearest ancestor {self.c1[:7]}, 1 changed lines", entry["detail"])
        code, _ = self.run_cli("apply")
        self.assertEqual(code, 2)
        self.assertEqual((self.root / "docs/AGENTS.md").read_text(), "agents 1\nplus mine\n")

    def test_legacy_project_own_file_at_a_shipped_path_is_unknown_base(self):
        (self.root / "docs/.aidocs-version").unlink()
        self.put("docs/NEW.md", "mine\n")
        entry = self.plan()["docs/NEW.md"]
        self.assertEqual(entry["action"], "unknown-base")

    def test_legacy_apply_creates_the_stamp(self):
        (self.root / "docs/.aidocs-version").unlink()
        self.put("docs/MOVING.md", "moving 1\n")
        self.assertEqual(self.action("docs/NEW.md"), "add")
        code, _ = self.run_cli("apply")
        self.assertEqual(code, 0)
        text = (self.root / "docs/.aidocs-version").read_text()
        self.assertIn(f"commit: {self.c2}", text)
        self.assertIn("source: https://github.com/noskule-cc/aiDocs", text)

    def test_legacy_finds_an_upstream_removed_file_in_history(self):
        (self.root / "docs/.aidocs-version").unlink()
        self.put("docs/own.md", "never upstream\n")
        plan = self.plan()
        self.assertEqual(plan["docs/GONE.md"]["action"], "delete")
        self.assertNotIn("docs/own.md", plan)

    def test_manifest_path_outside_the_project_stops_the_run(self):
        bad = commit(self.up, {}, manifest([*FIXED2, "../escape.md"], TEMPLATES2))
        with self.assertRaises(SystemExit) as stop:
            self.us.main(["apply", "--root", str(self.root), "--clone", str(self.up), "--new", bad])
        self.assertIn("outside the project", str(stop.exception))
        self.assertFalse((self.root.parent / "escape.md").exists())


class NoOldManifestTest(unittest.TestCase):
    def test_baseline_without_a_manifest_still_finds_the_removed_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            up, root = Path(tmp) / "up", Path(tmp) / "project"
            up.mkdir()
            git(up, "init", "-q")
            c0 = commit(up, {"docs/AGENTS.md": "a\n", "docs/OLD.md": "old\n", "docs/subagents/x.md": "x\n"})
            c1 = commit(up, {"docs/OLD.md": None, "docs/subagents/x.md": None}, manifest(["docs/AGENTS.md"]))
            for path, text in {"docs/AGENTS.md": "a\n", "docs/OLD.md": "old\n", "docs/subagents/x.md": "x\n",
                               "docs/.aidocs-version": f"commit: {c0}\n"}.items():
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text(text)
            us = load("update-aidocs.py")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                us.main(["plan", "--json", "--root", str(root), "--clone", str(up), "--new", c1])
            plan = {e["path"]: e["action"] for e in json.loads(out.getvalue())}
            self.assertEqual(plan["docs/OLD.md"], "delete")
            self.assertEqual(plan["docs/subagents/x.md"], "delete")
            self.assertEqual(plan["docs/AGENTS.md"], "same")


if __name__ == "__main__":
    unittest.main()
