import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from loader import TOOLS, load

MANIFEST_PATH = "docs/tools/standard-set.json"
REAL_MANIFEST = json.loads((TOOLS / "standard-set.json").read_text(encoding="utf-8"))
KNOWN_PER_PROJECT = {
    "installation.md", "development.md", "testing.md", "release.md",
    "changelog.md", "architecture-rules.md", "issue-tracker.md", "wiki.md",
    "project-index.md", "skills-and-agents.md", "tools/jobs.md",
    "feature-map.md", "tools/evals.md",
}
MANIFEST = {"fixed": ["docs/AGENTS.md", MANIFEST_PATH],
            "templates": {"docs/wiki.template.md": "docs/wiki.md"},
            "per_project": ["docs/testing.md"]}


def build(root, extra=()):
    """Write the manifest and every file it lists, plus extra files."""
    for path in [*MANIFEST["fixed"], *MANIFEST["templates"], *extra]:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text("x\n", encoding="utf-8")
    (root / MANIFEST_PATH).write_text(json.dumps(MANIFEST), encoding="utf-8")


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def run_rule(root):
    """Errors the standard-set rule reports for root, from a fresh module."""
    cd = load("check-docs.py")
    manifest = cd.load_manifest(root)
    cd.check_standard_set(root, manifest, cd.load_declines(root, manifest))
    return cd.errors


def run_main(root):
    cd = load("check-docs.py")
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cd.main(["--root", str(root)])
    return cd, code, out.getvalue()


class StandardSetTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_per_project_set_from_real_manifest(self):
        cd = load("check-docs.py")
        self.assertEqual(cd.per_project_names(REAL_MANIFEST), KNOWN_PER_PROJECT)

    def test_manifest_path_missing_from_tree_is_an_error(self):
        build(self.root)
        (self.root / "docs/AGENTS.md").unlink()
        errors = run_rule(self.root)
        self.assertEqual(len(errors), 1)
        self.assertIn("docs/AGENTS.md", errors[0])
        self.assertIn("missing from the tree", errors[0])

    def test_template_key_missing_from_tree_is_an_error(self):
        build(self.root)
        (self.root / "docs/wiki.template.md").unlink()
        self.assertIn("docs/wiki.template.md", run_rule(self.root)[0])

    def test_unlisted_shipped_file_is_an_error_without_git(self):
        extra = ["docs/NEW_DOC.md", ".claude/skills/x/SKILL.md", "ROOT.md.template",
                 ".github/x.md.template"]
        build(self.root, extra=extra)
        errors = run_rule(self.root)
        for path in extra:
            self.assertTrue(any(path in e for e in errors), path)

    def test_repo_only_files_are_not_shipped(self):
        build(self.root, extra=["README.md", "MANUAL.md", ".github/workflows/ci.yml", "notes.txt"])
        self.assertEqual(run_rule(self.root), [])

    def test_no_git_walk_skips_cache_dirs(self):
        build(self.root, extra=["docs/tools/__pycache__/x.pyc"])
        self.assertEqual(run_rule(self.root), [])

    def test_unlisted_shipped_file_is_an_error_with_git(self):
        build(self.root, extra=["docs/NEW_DOC.md"])
        git(self.root, "init", "-q")
        git(self.root, "add", "-A")
        errors = run_rule(self.root)
        self.assertEqual(len(errors), 1)
        self.assertIn("docs/NEW_DOC.md", errors[0])

    def test_untracked_file_in_git_repo_is_not_an_error(self):
        build(self.root)
        git(self.root, "init", "-q")
        git(self.root, "add", "-A")
        (self.root / "docs/local-notes.md").write_text("x\n", encoding="utf-8")
        (self.root / "docs/__pycache__").mkdir()
        (self.root / "docs/__pycache__/x.pyc").write_text("x", encoding="utf-8")
        self.assertEqual(run_rule(self.root), [])

    def test_stamp_file_turns_missing_files_into_warnings_not_errors(self):
        build(self.root, extra=["docs/NEW_DOC.md"])
        (self.root / "docs/AGENTS.md").unlink()
        (self.root / "docs/.aidocs-version").write_text("commit: abc\n", encoding="utf-8")
        self.assertEqual(run_rule(self.root), [])

    def test_missing_manifest_is_one_error_not_a_traceback(self):
        (self.root / "docs").mkdir()
        cd, code, out = run_main(self.root)
        self.assertEqual(code, 1)
        self.assertEqual(cd.errors, [e for e in cd.errors if "standard-set.json" in e])
        self.assertEqual(len(cd.errors), 1)
        self.assertIn("standard-set.json", out)

    def test_unparsable_manifest_is_one_error(self):
        (self.root / "docs/tools").mkdir(parents=True)
        (self.root / MANIFEST_PATH).write_text("{not json", encoding="utf-8")
        cd, code, _ = run_main(self.root)
        self.assertEqual(code, 1)
        self.assertEqual(len(cd.errors), 1)


SETUP_SKILL = ".claude/skills/setup/SKILL.md"
REGISTRY = "docs/skills-and-agents.template.md"
INDEX = "docs/INDEX.md"
AGENTS_DOC = "docs/AGENTS.md"
LISTS_STANDARD = "\n## Skills and Sub-Agents\n\n| `helper` | `/setup` |\n"


class Repo:
    """A minimal valid standard repo in a temp directory. Each test adds its
    one defect and states only that."""

    def __init__(self, root):
        self.root = root
        self.manifest = {
            "fixed": [MANIFEST_PATH], "per_project": ["docs/testing.md"],
            "templates": {"docs/wiki.template.md": "docs/wiki.md",
                          REGISTRY: "docs/skills-and-agents.md",
                          "AGENTS.md.template": "AGENTS.md"}}
        self.write(MANIFEST_PATH, "")
        self.agents_text = ("# Agents\n\n## Situational References\n\n"
                            "| When | Read |\n|---|---|\n| Docs | `INDEX.md` |\n"
                            "| Tests | `testing.md` |\n\n"
                            "## Skills and Sub-Agents\n\n| Agent | Skill |\n|---|---|\n"
                            "| `helper` | `/setup` |\n")
        self.write(AGENTS_DOC, self.agents_text)
        self.write(INDEX, "# Index\n\n- [Guide](GUIDE.md)\n- wiki.md\n"
                   "- skills-and-agents.md\n")
        self.write("docs/GUIDE.md", "# Guide\n\n## Part\n")
        self.write(SETUP_SKILL, "# Setup\n\nwiki, skills-and-agents.\n")
        self.write(".claude/agents/helper.md", "# Helper\n")
        self.write("docs/wiki.template.md", "# Wiki\n")
        self.write(REGISTRY, "# Registry\n\nhelper.md, setup\n")
        self.write("AGENTS.md.template", "# Agents\n")

    def write(self, path, text, listed=True):
        """Write a file. A shipped file is also added to the manifest."""
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        shipped = path.startswith(("docs/", ".claude/"))
        if (listed and shipped and path != MANIFEST_PATH
                and path not in self.manifest["templates"]
                and not path.endswith(".template.md")):
            self.manifest["fixed"].append(path)

    def check(self):
        """Run the checker. Returns (exit code, errors, warnings)."""
        (self.root / MANIFEST_PATH).write_text(
            json.dumps(self.manifest), encoding="utf-8")
        cd, code, _ = run_main(self.root)
        return code, cd.errors, cd.warnings


class SeededDefectTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Repo(Path(tmp.name))

    def assertReported(self, messages, *parts):
        self.assertTrue(any(all(p in m for p in parts) for m in messages),
                        f"{parts} not in {messages}")

    def test_minimal_valid_repo_has_no_findings(self):
        self.assertEqual(self.repo.check(), (0, [], []))

    def test_broken_link_inside_docs_is_an_error(self):
        self.repo.write("docs/GUIDE.md", "# Guide\n\n[x](GONE.md)\n")
        code, errors, _ = self.repo.check()
        self.assertEqual(code, 1)
        self.assertReported(errors, "docs/GUIDE.md:3", "broken link 'GONE.md'")

    def test_link_to_missing_per_project_file_is_only_a_warning(self):
        self.repo.write("docs/GUIDE.md", "# Guide\n\n[x](testing.md)\n")
        code, errors, warnings = self.repo.check()
        self.assertEqual((code, errors), (0, []))
        self.assertReported(warnings, "docs/GUIDE.md:3", "not created yet")

    def test_template_missing_from_index_is_an_error(self):
        self.repo.write(INDEX, "# Index\n\n- [Guide](GUIDE.md)\n"
                        "- skills-and-agents.md\n")
        _, errors, _ = self.repo.check()
        self.assertReported(errors, "docs/wiki.template.md", "docs/INDEX.md")

    def test_template_missing_from_setup_skill_is_an_error(self):
        self.repo.write(SETUP_SKILL, "# Setup\n\nskills-and-agents.\n")
        _, errors, _ = self.repo.check()
        self.assertReported(errors, "docs/wiki.template.md", "setup skill")

    def test_standard_agent_missing_from_agents_md_is_an_error(self):
        self.repo.write(".claude/agents/stray.md", "# Stray\n")  # in the manifest: standard
        self.repo.write(REGISTRY, "# Registry\n\nstray\n")  # named only in the project registry
        _, errors, _ = self.repo.check()
        self.assertReported(errors, ".claude/agents/stray.md", "not listed in docs/AGENTS.md")

    def test_project_agent_missing_from_the_project_registry_is_an_error(self):
        self.repo.write(".claude/agents/stray.md", "# Stray\n", listed=False)
        _, errors, _ = self.repo.check()
        self.assertReported(errors, ".claude/agents/stray.md", f"not listed in {REGISTRY}")

    def test_project_agent_named_in_the_project_registry_is_registered(self):
        self.repo.write(".claude/agents/stray.md", "# Stray\n", listed=False)
        self.repo.write(REGISTRY, "# Registry\n\nstray\n")
        _, errors, _ = self.repo.check()
        self.assertEqual([e for e in errors if "stray" in e and "in docs/skills-and-agents" in e or "in docs/AGENTS" in e], [])

    def test_template_next_to_its_filled_copy_is_an_error(self):
        self.repo.write("docs/wiki.md", "# Wiki\n", listed=False)
        _, errors, _ = self.repo.check()
        self.assertReported(errors, "docs/wiki.template.md",
                            "coexists with its filled copy")

    def test_deleted_fixed_doc_is_an_error(self):
        (self.repo.root / "docs/GUIDE.md").unlink()
        _, errors, _ = self.repo.check()
        self.assertReported(errors, "docs/GUIDE.md", "missing from the tree")

    def test_stale_feature_map_identifier_is_an_error(self):
        self.repo.write("docs/feature-map.md", "# Map\n\n| Feature | Entry point |\n"
                        "|---|---|\n| Login | `GhostHandler` |\n")
        self.repo.write("src/app.py", "def real(): pass\n")
        _, errors, _ = self.repo.check()
        self.assertReported(errors, "feature-map.md:5", "'GhostHandler'")

    def test_orphan_doc_is_a_warning(self):
        self.repo.write("docs/LOST.md", "# Lost\n")
        code, errors, warnings = self.repo.check()
        self.assertEqual((code, errors), (0, []))
        self.assertReported(warnings, "docs/LOST.md", "orphan")

    def test_new_unreferenced_standard_doc_is_an_error(self):
        self.repo.write("docs/NEW_DOC.md", "# New\n", listed=False)
        _, errors, warnings = self.repo.check()
        self.assertReported(errors, "docs/NEW_DOC.md", "not listed in")
        self.assertReported(warnings, "docs/NEW_DOC.md", "orphan")

    def test_miscased_link_to_an_existing_file_is_a_casing_error(self):
        self.repo.write("docs/GUIDE.md", "# Guide\n\n[x](guide.md)\n")
        _, errors, _ = self.repo.check()
        self.assertReported(errors, "docs/GUIDE.md:3", "'guide.md'",
                            "differs in casing")
        self.assertFalse(any("broken link" in e for e in errors))

    def test_miscased_directory_in_a_link_is_a_casing_error(self):
        self.repo.write("docs/GUIDE.md", "# Guide\n\n[x](../DOCS/INDEX.md)\n")
        _, errors, _ = self.repo.check()
        self.assertReported(errors, "differs in casing")

    def test_link_outside_the_repo_is_skipped(self):
        self.repo.write("docs/GUIDE.md", "# Guide\n\n[x](../../wiki/Page)\n")
        self.assertEqual(self.repo.check(), (0, [], []))

    def test_broken_link_in_a_skill_is_an_error(self):
        self.repo.write(SETUP_SKILL, "# Setup\n\nwiki, skills-and-agents.\n"
                        "[x](../../../docs/GONE.md)\n")
        _, errors, _ = self.repo.check()
        self.assertReported(errors, f"{SETUP_SKILL}:4", "broken link")

    def test_broken_link_in_an_agent_is_an_error(self):
        self.repo.write(".claude/agents/helper.md", "# Helper\n[x](nope.md)\n")
        _, errors, _ = self.repo.check()
        self.assertReported(errors, ".claude/agents/helper.md:2", "broken link")

    def test_broken_link_in_a_root_file_is_an_error(self):
        for name in ("README.md", "MANUAL.md", "AGENTS.md"):
            with self.subTest(name):
                self.repo.write(name, "# Root\n\n[x](docs/GONE.md)\n")
                _, errors, _ = self.repo.check()
                self.assertReported(errors, f"{name}:3", "broken link")
                (self.repo.root / name).unlink()

    def test_good_link_in_a_root_file_is_not_an_error(self):
        self.repo.write("README.md", "# Root\n\n[x](docs/GUIDE.md)\n")
        self.assertEqual(self.repo.check(), (0, [], []))

    def test_link_in_a_wrapper_template_resolves_from_its_setup_location(self):
        self.repo.manifest["templates"]["x.md.template"] = ".github/x.md"
        self.repo.write("x.md.template", "[ok](../docs/GUIDE.md)\n"
                        "[bad](docs/GUIDE.md)\n")
        _, errors, _ = self.repo.check()
        self.assertEqual(len(errors), 1, errors)
        self.assertReported(errors, "x.md.template:2", "'docs/GUIDE.md'")

    def test_broken_link_in_an_instantiated_wrapper_is_an_error(self):
        self.repo.manifest["templates"]["x.md.template"] = ".github/x.md"
        self.repo.write(".github/x.md", "[bad](docs/GUIDE.md)\n", listed=False)
        _, errors, _ = self.repo.check()
        self.assertReported(errors, ".github/x.md:1", "'docs/GUIDE.md'")

    def test_missing_per_project_file_linked_from_outside_docs_is_a_warning(self):
        self.repo.write("README.md", "# Root\n\n[x](docs/testing.md)\n")
        code, errors, warnings = self.repo.check()
        self.assertEqual((code, errors), (0, []))
        self.assertReported(warnings, "README.md:3", "not created yet")

    def test_skill_link_to_a_missing_instantiated_wrapper_is_a_warning(self):
        self.repo.write(".claude/agents/helper.md", "# H\n[x](../../docs/wiki.md)\n")
        code, errors, warnings = self.repo.check()
        self.assertEqual((code, errors), (0, []))
        self.assertReported(warnings, "helper.md:2", "not created yet")

    def test_agent_worktrees_and_cache_dirs_are_not_checked(self):
        (self.repo.root / MANIFEST_PATH).write_text(
            json.dumps(self.repo.manifest), encoding="utf-8")
        git(self.repo.root, "init", "-q")
        git(self.repo.root, "add", "-A")
        for path in (".claude/worktrees/a/docs/X.md", ".claude/skills/venv/x.md"):
            self.repo.write(path, "[x](GONE.md)\n", listed=False)
        self.assertEqual(self.repo.check(), (0, [], []))

    def test_anchor_matching_no_heading_in_the_target_is_an_error(self):
        self.repo.write("docs/GUIDE.md", "# Guide\n\n[x](INDEX.md#nowhere)\n")
        _, errors, _ = self.repo.check()
        self.assertEqual(len(errors), 1, errors)
        self.assertReported(errors, "docs/GUIDE.md:3", "'#nowhere'",
                            "docs/INDEX.md")

    def test_anchor_matching_no_heading_in_the_same_file_is_an_error(self):
        self.repo.write("docs/GUIDE.md", "# Guide\n\n[x](#nowhere)\n")
        _, errors, _ = self.repo.check()
        self.assertReported(errors, "docs/GUIDE.md:3", "'#nowhere'")

    def test_anchors_follow_the_github_slug_rule(self):
        self.repo.write("docs/GUIDE.md", "# Guide\n\n"
                        "## Why `a_b` & [more](GUIDE.md)?\n\n## Same\n\n## Same\n\n"
                        "```\n# Fenced\n```\n\n"
                        "[a](#why-a_b--more)\n[b](#same)\n[c](#same-1)\n"
                        "[d](INDEX.md#index)\n[e](#WHY-a_b--more)\n"
                        "[f](#fenced)\n[g](#same-2)\n")
        _, errors, _ = self.repo.check()
        self.assertEqual(len(errors), 2, errors)
        self.assertReported(errors, "'#fenced'")
        self.assertReported(errors, "'#same-2'")

    def test_anchor_on_a_non_markdown_target_is_not_checked(self):
        self.repo.write("src/app.py", "x = 1\n")
        self.repo.write("README.md", "[x](src/app.py#L10)\n")
        self.assertEqual(self.repo.check(), (0, [], []))

    def test_standard_skill_missing_from_agents_md_is_an_error(self):
        self.repo.write(".claude/skills/stray/SKILL.md", "# Stray\n")
        self.repo.write(REGISTRY, "# Registry\n\nstray\n")  # named only in the project registry
        code, errors, _ = self.repo.check()
        self.assertEqual(code, 1)
        self.assertReported(errors, ".claude/skills/stray", "active skill",
                            "not listed in docs/AGENTS.md")

    def test_project_skill_missing_from_the_project_registry_is_an_error(self):
        self.repo.write(".claude/skills/stray/SKILL.md", "# Stray\n", listed=False)
        self.repo.write(AGENTS_DOC, self.repo.agents_text + "\nstray\n")  # AGENTS.md does not count
        code, errors, _ = self.repo.check()
        self.assertEqual(code, 1)
        self.assertReported(errors, ".claude/skills/stray", "active skill",
                            f"not listed in {REGISTRY}")

    def test_unregistered_template_skill_is_an_error(self):
        self.repo.write(".claude/skills/stray/SKILL.md.template", "# Stray\n", listed=False)
        _, errors, _ = self.repo.check()
        self.assertReported(errors, ".claude/skills/stray", "template skill",
                            "not listed")

    def test_missing_index_is_an_error_in_the_standard_repo(self):
        (self.repo.root / INDEX).unlink()
        self.repo.manifest["fixed"].remove(INDEX)
        _, errors, _ = self.repo.check()
        self.assertReported(errors, "docs/INDEX.md", "missing")

    def test_missing_setup_skill_is_an_error_in_the_standard_repo(self):
        (self.repo.root / SETUP_SKILL).unlink()
        self.repo.manifest["fixed"].remove(SETUP_SKILL)
        _, errors, _ = self.repo.check()
        self.assertReported(errors, SETUP_SKILL, "missing")

    def test_missing_index_is_not_an_error_in_a_consuming_project(self):
        self.repo.write("docs/.aidocs-version", "commit: abc\n", listed=False)
        (self.repo.root / INDEX).unlink()
        _, errors, _ = self.repo.check()
        self.assertFalse(any("INDEX" in e and "missing" in e for e in errors))

    def test_template_references_come_from_the_manifest_not_the_tree(self):
        (self.repo.root / "docs/wiki.template.md").unlink()
        self.repo.write(INDEX, "# Index\n\n- [Guide](GUIDE.md)\n"
                        "- skills-and-agents.md\n")
        _, errors, _ = self.repo.check()
        self.assertReported(errors, "docs/wiki.template.md", "docs/INDEX.md")

    def test_ghost_path_in_the_situational_table_is_an_error(self):
        self.repo.write(AGENTS_DOC, "# Agents\n\n## Situational References\n\n"
                        "| When | Read |\n|---|---|\n| Docs | `GHOST.md` |\n" + LISTS_STANDARD)
        _, errors, _ = self.repo.check()
        self.assertEqual(len(errors), 1, errors)
        self.assertReported(errors, "docs/AGENTS.md:7", "'GHOST.md'")

    def test_situational_table_accepts_existing_and_per_project_paths(self):
        self.repo.write(AGENTS_DOC, "# Agents\n\n## Situational References\n\n"
                        "| When | Read |\n|---|---|\n"
                        "| A | `GUIDE.md`, `testing.md`, `wiki.md` |\n"
                        "| B | `.claude/agents/helper.md` |\n" + LISTS_STANDARD)
        self.assertEqual(self.repo.check(), (0, [], []))

    def test_ghost_path_outside_the_situational_table_is_not_checked(self):
        self.repo.write(AGENTS_DOC, "# Agents\n\nSee `GHOST.md`.\n\n"
                        "## Situational References\n\n| When | Read |\n"
                        "|---|---|\n| Docs | `INDEX.md` |\n\n"
                        "## Other\n\n| A | `OTHER_GHOST.md` |\n" + LISTS_STANDARD)
        self.assertEqual(self.repo.check(), (0, [], []))


STAMP = "docs/.aidocs-version"


STANDARD_JOBS_DOC = ("# Standard Jobs\n\n| Job | Command |\n|---|---|\n"
                     "| [Check docs (mechanical)](#check-docs) | `x` |\n"
                     "| [Triage evals](#triage-evals) | `y` |\n")
PROJECT_JOBS = ("# Jobs\n\n| Job | Command |\n|---|---|\n"
                "| [Check docs (mechanical)](#check-docs) | `x` |\n"
                "| [Sync tool mirrors](#sync-tool-mirrors) | `z` |\n"
                "| Other | mentions Triage evals only in a later cell |\n")
PROJECT_REGISTRY = ("# Skills\n\n| Skill | Purpose |\n|---|---|\n"
                    "| [`/setup`](../.claude/skills/setup/SKILL.md) | standard |\n"
                    "| [`/verify`](../.claude/skills/verify/SKILL.md) | project |\n\n"
                    "| Agent | Purpose |\n|---|---|\n"
                    "| `helper` | standard agent |\n"
                    "| `db-expert` | project agent | `setup` is named in a later cell |\n")


class DuplicateRowTest(unittest.TestCase):
    """A standard job, skill or agent still listed in the project's own
    registry is a warning in a project with the stamp (issue #84)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Repo(Path(tmp.name))
        self.repo.write("docs/tools/STANDARD_JOBS.md", STANDARD_JOBS_DOC)
        self.repo.write("docs/tools/jobs.md", PROJECT_JOBS, listed=False)
        self.repo.write("docs/skills-and-agents.md", PROJECT_REGISTRY, listed=False)

    def warnings(self, stamp=True):
        if stamp:
            self.repo.write(STAMP, "commit: abc\n", listed=False)
        _, _, warnings = self.repo.check()
        return [w for w in warnings if "standard" in w and "can be removed" in w]

    def test_a_standard_job_in_the_project_jobs_is_a_warning_with_its_line(self):
        found = self.warnings()
        self.assertEqual(len([w for w in found if "job" in w]), 1, found)
        self.assertTrue(any(w.startswith("docs/tools/jobs.md:5:") and "check docs (mechanical)" in w
                            for w in found), found)

    def test_a_standard_skill_or_agent_in_the_project_registry_is_a_warning_with_its_line(self):
        found = self.warnings()
        self.assertTrue(any(w.startswith("docs/skills-and-agents.md:5:") and "'setup'" in w for w in found), found)
        self.assertTrue(any(w.startswith("docs/skills-and-agents.md:10:") and "'helper'" in w for w in found), found)

    def test_project_rows_and_names_in_later_cells_are_not_reported(self):
        found = "\n".join(self.warnings())
        for name in ("verify", "db-expert", "sync tool mirrors", "triage evals"):
            self.assertNotIn(name, found)
        self.assertNotIn("skills-and-agents.md:11:", found)  # `setup` in a later cell of a project row

    def test_without_the_stamp_nothing_is_reported(self):
        self.assertEqual(self.warnings(stamp=False), [])

    def test_without_standard_jobs_md_no_job_is_reported(self):
        (self.repo.root / "docs/tools/STANDARD_JOBS.md").unlink()
        self.repo.manifest["fixed"].remove("docs/tools/STANDARD_JOBS.md")
        self.assertEqual([w for w in self.warnings() if "job" in w], [])


class ConsumerTest(unittest.TestCase):
    """A project with the stamp file: it may decline files of the standard
    (issue #45)."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Repo(Path(tmp.name))

    def stamp(self, *declined):
        self.repo.write(STAMP, "commit: abc\nsource: x\nupdated: 2026-12-25\n"
                        + "".join(f"declined: {d}\n" for d in declined),
                        listed=False)

    def assertReported(self, messages, *parts):
        self.assertTrue(any(all(p in m for p in parts) for m in messages),
                        f"{parts} not in {messages}")

    def test_link_to_a_declined_missing_file_gives_no_finding(self):
        self.repo.write("docs/GUIDE.md", "# Guide\n\n[x](testing.md)\n")
        self.repo.write("README.md", "[x](docs/testing.md)\n")
        self.stamp("docs/testing.md | no test suite")
        self.assertEqual(self.repo.check(), (0, [], []))

    def test_same_link_without_the_decline_is_still_a_warning(self):
        self.repo.write("docs/GUIDE.md", "# Guide\n\n[x](testing.md)\n")
        self.stamp()
        code, errors, warnings = self.repo.check()
        self.assertEqual((code, errors), (0, []))
        self.assertReported(warnings, "docs/GUIDE.md:3", "not created yet")

    def test_declined_fixed_file_is_accepted_in_links_and_the_situational_table(self):
        self.repo.write(AGENTS_DOC, "# Agents\n\n## Situational References\n\n"
                        "| When | Read |\n|---|---|\n| A | `GUIDE.md` |\n" + LISTS_STANDARD)
        self.stamp("docs/GUIDE.md | not wanted")
        (self.repo.root / "docs/GUIDE.md").unlink()
        self.assertEqual(self.repo.check(), (0, [], []))

    def test_declined_link_target_is_an_error_without_the_stamp(self):
        (self.repo.root / "docs/GUIDE.md").unlink()
        code, errors, _ = self.repo.check()
        self.assertEqual(code, 1)
        self.assertReported(errors, "docs/INDEX.md:3", "broken link 'GUIDE.md'")

    def test_declined_line_without_a_stamp_has_no_effect(self):
        self.repo.write("docs/other.md", "declined: docs/GUIDE.md | x\n")
        (self.repo.root / "docs/GUIDE.md").unlink()
        _, errors, _ = self.repo.check()
        self.assertReported(errors, "docs/INDEX.md:3", "broken link 'GUIDE.md'")

    def test_declined_file_that_exists_is_a_stale_decline_error(self):
        self.repo.write("docs/testing.md", "# Testing\n")
        self.stamp("docs/testing.md | no test suite")
        code, errors, _ = self.repo.check()
        self.assertEqual(code, 1)
        self.assertReported(errors, STAMP, "docs/testing.md", "no test suite",
                            "exists")

    def test_declined_path_unknown_to_the_manifest_is_an_error(self):
        self.stamp("docs/nonsense.md | because", "docs/wiki.template.md | tpl")
        code, errors, _ = self.repo.check()
        self.assertEqual(code, 1)
        self.assertReported(errors, f"{STAMP}:4", "'docs/nonsense.md'",
                            "not in the standard set")
        self.assertReported(errors, f"{STAMP}:5", "'docs/wiki.template.md'",
                            "decline its filled path 'docs/wiki.md'")

    def tracker_scripts(self):
        paths = ("docs/tools/tracker.py", "docs/tools/check-issues.py",
                 "docs/tools/issue-graph.py", "docs/tools/tracker-setup.py")
        self.repo.manifest["fixed"] += paths
        return paths

    def test_declining_a_script_that_a_kept_script_imports_is_an_error(self):
        self.tracker_scripts()
        self.stamp("docs/tools/tracker.py | plain issues")
        _, errors, _ = self.repo.check()
        self.assertReported(errors, STAMP, "'docs/tools/tracker.py' is declined",
                            "docs/tools/check-issues.py")

    def test_declining_a_script_with_everything_that_imports_it_is_accepted(self):
        self.stamp(*(f"{path} | no GitHub issues" for path in self.tracker_scripts()))
        _, errors, _ = self.repo.check()
        self.assertFalse([e for e in errors if "import it" in e], errors)

    def test_malformed_declined_lines_are_errors_and_decline_nothing(self):
        self.repo.write("docs/GUIDE.md", "# Guide\n\n[x](testing.md)\n")
        self.stamp("docs/testing.md", "docs/testing.md |", "docs/testing.md |   ",
                   "| no path")
        code, errors, warnings = self.repo.check()
        self.assertEqual(code, 1)
        for lineno in (4, 5, 6, 7):
            self.assertReported(errors, f"{STAMP}:{lineno}", "path and a reason")
        self.assertReported(warnings, "docs/GUIDE.md:3", "not created yet")

    def test_reason_may_contain_a_pipe(self):
        self.stamp("docs/testing.md | no tests | none planned")
        self.assertEqual(self.repo.check(), (0, [], []))

    def test_missing_fixed_file_is_a_warning_naming_the_fix(self):
        self.repo.write("docs/EXTRA.md", "# Extra\n")
        self.stamp()
        (self.repo.root / "docs/EXTRA.md").unlink()
        code, errors, warnings = self.repo.check()
        self.assertEqual((code, errors), (0, []))
        self.assertReported(warnings, "docs/EXTRA.md", "/update-aidocs", "decline")

    def test_declined_fixed_file_gives_no_missing_warning(self):
        self.repo.write("docs/EXTRA.md", "# Extra\n")
        self.stamp("docs/EXTRA.md | not needed")
        (self.repo.root / "docs/EXTRA.md").unlink()
        self.assertEqual(self.repo.check(), (0, [], []))

    def test_template_neither_present_nor_instantiated_is_a_warning(self):
        self.stamp()
        (self.repo.root / "docs/wiki.template.md").unlink()
        code, errors, warnings = self.repo.check()
        self.assertEqual((code, errors), (0, []))
        self.assertReported(warnings, "docs/wiki.md", "/setup", "decline")

    def test_instantiated_or_declined_template_gives_no_warning(self):
        self.stamp()
        (self.repo.root / "docs/wiki.template.md").unlink()
        self.repo.write("docs/wiki.md", "# Wiki\n", listed=False)
        self.repo.write("docs/GUIDE.md", "# Guide\n\n[w](wiki.md)\n")
        self.assertEqual(self.repo.check(), (0, [], []))
        (self.repo.root / "docs/wiki.md").unlink()
        self.stamp("docs/wiki.md | no wiki")
        self.assertEqual(self.repo.check(), (0, [], []))

    def test_unlisted_file_in_a_consumer_is_not_reported(self):
        self.stamp()
        self.repo.write("docs/own-notes.md", "# Mine\n", listed=False)
        self.repo.write("docs/GUIDE.md", "# Guide\n\n[x](own-notes.md)\n")
        self.assertEqual(self.repo.check(), (0, [], []))


if __name__ == "__main__":
    unittest.main()
