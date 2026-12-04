"""lib-tree.json types each flow step by its action (TeamOS#75)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import libtree  # noqa: E402
import tree  # noqa: E402


class StepKindTest(unittest.TestCase):
    def test_every_action_has_a_kind_the_host_knows(self):
        known = {"browser", "script", "check", "download", "person"}
        for action in tree.ACTIONS:
            self.assertIn(libtree.step_kind({"action": action}), known, action)

    def test_the_kinds(self):
        kinds = {a: libtree.step_kind({"action": a})
                 for a in ("click", "navigate", "script", "assert", "verify", "download", "human")}
        self.assertEqual(kinds, {"click": "browser", "navigate": "browser", "script": "script",
                                 "assert": "check", "verify": "check", "download": "download",
                                 "human": "person"})


    def test_an_agent_step_without_action_stays_untyped(self):
        self.assertEqual(libtree.step_kind({"description": "Run compare_articles.py"}), "step")


if __name__ == "__main__":
    unittest.main()
