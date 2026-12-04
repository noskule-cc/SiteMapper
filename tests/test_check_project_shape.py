"""check.py on project.yaml in the shape of the instance's contracts/project.yaml (connectOS#94)."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parent.parent / "scripts" / "check.py"

GOOD = """project:
  name: Demo
  description: a producer
  kind: producer
  trigger: {every: 1d, at: "09:30", instance: PC-1}
  reads: {sites: [demo], datasets: [other]}
  produces: {datasets: [demo-data], targets: ["ado-wiki:2599"]}
  workflows:
    - {file: daily.yaml, runner: SiteMapper}
"""


def check(project: str, only: str = "listings") -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        site = root / "sites" / "demo"
        site.mkdir(parents=True)
        (site / "site.yaml").write_text(
            "site:\n  name: demo\n  base_url: https://demo.invalid\n  mapped_at: 2026-12-04\n",
            encoding="utf-8")
        proj = root / "projects" / "demo"
        (proj / "workflows").mkdir(parents=True)
        (proj / "project.yaml").write_text(project, encoding="utf-8")
        (proj / "workflows" / "daily.yaml").write_text(
            "workflow:\n  name: daily\n  mode: deterministic\n  effect: read-only\n  steps: []\n",
            encoding="utf-8")
        return subprocess.run([sys.executable, str(CHECK), "--root", tmp, "--only", only],
                              capture_output=True, text=True)


class ProjectShapeTest(unittest.TestCase):
    def test_the_contract_shape_passes(self):
        for only in ("schema", "listings"):
            out = check(GOOD, only)
            self.assertNotIn("projects/demo/project.yaml", out.stdout, only)

    def test_an_old_key_fails_and_names_the_new_one(self):
        out = check(GOOD.replace("  kind: producer\n", "  kind: producer\n  schedule: {every: 1d}\n"))
        self.assertIn("`schedule` is retired - use `trigger`", out.stdout)

    def test_a_workflow_without_runner_fails(self):
        out = check(GOOD.replace("{file: daily.yaml, runner: SiteMapper}", "daily.yaml"))
        self.assertIn("needs `file` and `runner`", out.stdout)

    def test_an_unquoted_time_fails(self):
        # 09:30 happens to stay text in YAML 1.1; 10:30 becomes the number 630
        out = check(GOOD.replace('at: "09:30"', "at: 10:30"))
        self.assertIn("trigger.at is 630", out.stdout)

    def test_a_producer_without_datasets_fails(self):
        out = check(GOOD.replace("datasets: [demo-data], ", ""))
        self.assertIn("no `produces.datasets`", out.stdout)

    def test_a_target_without_provider_fails(self):
        out = check(GOOD.replace('"ado-wiki:2599"', "page-2599"))
        self.assertIn("is not <provider>:<where>", out.stdout)


if __name__ == "__main__":
    unittest.main()
