"""Builds a consumer install of this repository from the manifest and checks it.

This is how the rules that only apply to a consuming project (template copies,
the stamp) run against the real product in this repository's CI.
"""
import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from loader import TOOLS, load

REPO = TOOLS.parent.parent
MANIFEST = json.loads((TOOLS / "standard-set.json").read_text(encoding="utf-8"))


def install(root: Path):
    """Copy the standard as /setup leaves it: fixed paths, renamed templates, stamp.

    The root README.md is the project's own; /setup ensures it exists and
    docs/README.md links to it.
    """
    copies = [(p, p) for p in MANIFEST["fixed"]] + list(MANIFEST["templates"].items())
    for src, dst in copies:
        (root / dst).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / src, root / dst)
    (root / "README.md").write_text("# Project\n", encoding="utf-8")
    (root / "docs/.aidocs-version").write_text(
        "source: https://github.com/noskule-cc/aiDocs\ncommit: 0000000\n", encoding="utf-8")


@unittest.skipIf((REPO / "docs/.aidocs-version").is_file(),
                 "a consuming project has no templates to install from; upstream runs this")
class InstalledProduct(unittest.TestCase):
    def test_installed_standard_passes_check_docs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            install(root)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = load("check-docs.py").main(["--root", str(root)])
            self.assertEqual(code, 0, out.getvalue())
            self.assertIn("0 error(s)", out.getvalue())


if __name__ == "__main__":
    unittest.main()
