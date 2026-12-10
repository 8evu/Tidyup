import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from tidyup.cli import main


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "a.jpg").write_text("x")
        (self.root / "b.pdf").write_text("y")

    def tearDown(self):
        self._tmp.cleanup()

    def test_dry_run_changes_nothing(self):
        code, out, _ = run("organize", str(self.root), "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("Dry run: 2 file(s)", out)
        self.assertTrue((self.root / "a.jpg").exists())
        self.assertFalse((self.root / ".tidyup").exists())

    def test_organize_then_history_then_undo(self):
        code, out, _ = run("organize", str(self.root))
        self.assertEqual(code, 0)
        self.assertIn("Moved 2 file(s)", out)
        self.assertTrue((self.root / "Images" / "a.jpg").exists())

        code, out, _ = run("history", str(self.root))
        self.assertIn("active", out)

        code, out, _ = run("undo", str(self.root))
        self.assertEqual(code, 0)
        self.assertIn("Restored 2 file(s)", out)
        self.assertTrue((self.root / "a.jpg").exists())

        code, out, _ = run("history", str(self.root))
        self.assertIn("undone", out)

    def test_ignore_option(self):
        run("organize", str(self.root), "--ignore", "*.pdf")
        self.assertTrue((self.root / "b.pdf").exists())
        self.assertTrue((self.root / "Images" / "a.jpg").exists())

    def test_by_date(self):
        run("organize", str(self.root), "--by", "date")
        self.assertFalse((self.root / "Images").exists())
        self.assertEqual(len([p for p in self.root.iterdir() if p.is_dir() and not p.name.startswith(".")]), 1)

    def test_not_a_folder(self):
        code, _, err = run("organize", str(self.root / "nope"))
        self.assertEqual(code, 1)
        self.assertIn("not a folder", err)

    def test_nothing_to_organize_and_nothing_to_undo(self):
        empty = self.root / "empty"
        empty.mkdir()
        self.assertIn("Nothing to organize", run("organize", str(empty))[1])
        code, _, err = run("undo", str(empty))
        self.assertEqual(code, 0)
        self.assertIn("Nothing to undo", err)

    def test_unknown_run_id(self):
        run("organize", str(self.root))
        code, _, err = run("undo", str(self.root), "--run", "nope")
        self.assertEqual(code, 1)
        self.assertIn("no run with id", err)


if __name__ == "__main__":
    unittest.main()
