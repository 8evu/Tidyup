import os
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path

from tidyup import organizer
from tidyup.categories import category_for


def make(root: Path, *names: str, mtime=None) -> None:
    for name in names:
        path = root / name
        path.write_text(f"content of {name}", encoding="utf-8")
        if mtime is not None:
            os.utime(path, (mtime, mtime))


class CategoryTests(unittest.TestCase):
    def test_known_and_case_insensitive(self):
        self.assertEqual(category_for(Path("a.JPG")), "Images")
        self.assertEqual(category_for(Path("a.pdf")), "Documents")
        self.assertEqual(category_for(Path("a.tar.gz")), "Archives")

    def test_unknown_and_no_extension(self):
        self.assertEqual(category_for(Path("a.xyz")), "Other")
        self.assertEqual(category_for(Path("README")), "Other")


class PlanTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_plan_by_type_changes_nothing(self):
        make(self.root, "a.jpg", "b.pdf", "c.xyz")
        moves = organizer.plan(self.root)
        got = {m.src.name: m.dst.parent.name for m in moves}
        self.assertEqual(got, {"a.jpg": "Images", "b.pdf": "Documents", "c.xyz": "Other"})
        self.assertTrue((self.root / "a.jpg").exists())  # nothing moved

    def test_skips_hidden_dirs_symlinks_incomplete_and_ignored(self):
        make(self.root, ".hidden", "movie.crdownload", "keep.iso", "a.jpg")
        (self.root / "subdir").mkdir()
        os.symlink(self.root / "a.jpg", self.root / "link.jpg")
        moves = organizer.plan(self.root, ignore=["*.iso"])
        self.assertEqual([m.src.name for m in moves], ["a.jpg"])

    def test_date_modes(self):
        stamp = datetime(2026, 3, 15, 12, 0).timestamp()
        make(self.root, "a.jpg", mtime=stamp)
        self.assertEqual(organizer.plan(self.root, "date")[0].dst.parent.name, "2026-03")
        dst = organizer.plan(self.root, "type-date")[0].dst
        self.assertEqual((dst.parent.parent.name, dst.parent.name), ("Images", "2026-03"))

    def test_unknown_mode(self):
        with self.assertRaises(ValueError):
            organizer.plan(self.root, "bogus")

    def test_never_overwrites_existing_files(self):
        (self.root / "Images").mkdir()
        make(self.root / "Images", "a.jpg")
        make(self.root, "a.jpg")
        move = organizer.plan(self.root)[0]
        self.assertEqual(move.dst.name, "a (1).jpg")

    def test_unique_destination_counts_up(self):
        (self.root / "x.txt").write_text("1")
        (self.root / "x (1).txt").write_text("2")
        self.assertEqual(organizer.unique_destination(self.root / "x.txt", set()).name, "x (2).txt")


class ApplyTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()

    def tearDown(self):
        self._tmp.cleanup()

    def test_apply_moves_files_and_records_history(self):
        make(self.root, "a.jpg", "b.pdf")
        result = organizer.apply(self.root, organizer.plan(self.root))
        self.assertEqual(len(result.done), 2)
        self.assertTrue((self.root / "Images" / "a.jpg").exists())
        self.assertTrue((self.root / "Documents" / "b.pdf").exists())
        self.assertFalse((self.root / "a.jpg").exists())
        self.assertTrue((self.root / ".tidyup" / "history" / f"{result.run_id}.json").exists())

    def test_content_survives_the_move(self):
        make(self.root, "a.jpg")
        organizer.apply(self.root, organizer.plan(self.root))
        self.assertEqual((self.root / "Images" / "a.jpg").read_text(), "content of a.jpg")

    def test_second_run_is_a_no_op(self):
        make(self.root, "a.jpg")
        organizer.apply(self.root, organizer.plan(self.root))
        self.assertEqual(organizer.plan(self.root), [])

    def test_failed_move_does_not_stop_the_rest(self):
        make(self.root, "a.jpg", "b.pdf")
        moves = organizer.plan(self.root)
        (self.root / "Images").write_text("I am a file, not a folder")  # blocks Images/ after planning
        result = organizer.apply(self.root, moves)
        self.assertEqual([m.src.name for m in result.done], ["b.pdf"])
        self.assertEqual(len(result.errors), 1)
        self.assertTrue((self.root / "a.jpg").exists())


class UndoTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name).resolve()

    def tearDown(self):
        self._tmp.cleanup()

    def _run(self, by="type"):
        return organizer.apply(self.root, organizer.plan(self.root, by), by)

    def test_undo_restores_everything_and_removes_empty_folders(self):
        make(self.root, "a.jpg", "b.pdf")
        self._run("type-date")
        result = organizer.undo(self.root)
        self.assertEqual(len(result.restored), 2)
        self.assertTrue((self.root / "a.jpg").exists())
        self.assertTrue((self.root / "b.pdf").exists())
        self.assertFalse((self.root / "Images").exists())
        self.assertFalse((self.root / "Documents").exists())

    def test_undo_keeps_folders_that_still_hold_other_files(self):
        make(self.root, "a.jpg")
        self._run()
        make(self.root / "Images", "mine.jpg")  # added after the run
        organizer.undo(self.root)
        self.assertTrue((self.root / "Images" / "mine.jpg").exists())

    def test_undo_dry_run_changes_nothing(self):
        make(self.root, "a.jpg")
        self._run()
        result = organizer.undo(self.root, dry_run=True)
        self.assertEqual(len(result.restored), 1)
        self.assertTrue((self.root / "Images" / "a.jpg").exists())
        self.assertFalse((self.root / "a.jpg").exists())

    def test_undo_skips_file_that_was_deleted(self):
        make(self.root, "a.jpg", "b.pdf")
        self._run()
        (self.root / "Images" / "a.jpg").unlink()
        result = organizer.undo(self.root)
        self.assertEqual(len(result.skipped), 1)
        self.assertTrue((self.root / "b.pdf").exists())

    def test_undo_does_not_overwrite_a_new_file_at_the_old_spot(self):
        make(self.root, "a.jpg")
        self._run()
        (self.root / "a.jpg").write_text("brand new file")
        organizer.undo(self.root)
        self.assertEqual((self.root / "a.jpg").read_text(), "brand new file")
        self.assertEqual((self.root / "a (1).jpg").read_text(), "content of a.jpg")

    def test_undo_only_once_then_nothing_left(self):
        make(self.root, "a.jpg")
        self._run()
        organizer.undo(self.root)
        self.assertIsNone(organizer.undo(self.root).run_id)

    def test_undo_specific_run_and_latest_order(self):
        make(self.root, "a.jpg")
        first = self._run()
        make(self.root, "b.pdf")
        second = self._run()
        self.assertEqual(organizer.undo(self.root).run_id, second.run_id)
        self.assertEqual(organizer.undo(self.root, first.run_id).run_id, first.run_id)

    def test_tampered_manifest_cannot_escape_the_folder(self):
        import json
        make(self.root, "a.jpg")
        run = self._run()
        path = self.root / ".tidyup" / "history" / f"{run.run_id}.json"
        data = json.loads(path.read_text())
        data["moves"].append({"src": "../escaped.txt", "dst": "../../etc/hostname"})
        path.write_text(json.dumps(data))
        result = organizer.undo(self.root)
        self.assertEqual(len(result.restored), 1)
        self.assertTrue(any("outside" in reason for _, reason in result.skipped))


if __name__ == "__main__":
    unittest.main()
