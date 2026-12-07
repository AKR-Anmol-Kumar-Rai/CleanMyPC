"""Unit tests for System Cleaner scanner, cleaner, targets, and CLI."""

from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from system_cleaner.cleaner import execute_clean  # noqa: E402
from system_cleaner.cli import format_bytes, main  # noqa: E402
from system_cleaner.models import CleanCategory, TargetSpec  # noqa: E402
from system_cleaner.scanner import is_dangerous_path, scan_targets  # noqa: E402
from system_cleaner.targets import discover_targets  # noqa: E402


class SystemCleanerTests(unittest.TestCase):
    def test_format_bytes(self) -> None:
        self.assertEqual(format_bytes(0), "0 B")
        self.assertEqual(format_bytes(512), "512 B")
        self.assertEqual(format_bytes(1024), "1.00 KB")
        self.assertEqual(format_bytes(1024 * 1024), "1.00 MB")

    def test_dangerous_paths_blocked(self) -> None:
        self.assertTrue(is_dangerous_path(Path.home()))
        if sys.platform.startswith("win"):
            self.assertTrue(is_dangerous_path(Path("C:\\")))
            self.assertTrue(is_dangerous_path(Path("C:\\Windows")))
        else:
            self.assertTrue(is_dangerous_path(Path("/")))
            self.assertTrue(is_dangerous_path(Path("/etc")))
            self.assertTrue(is_dangerous_path(Path("/private/etc")))
            self.assertTrue(is_dangerous_path(Path("/private/var")))

    def test_dangerous_paths_blocked_macos_symlink_resolution(self) -> None:
        fake_etc = mock.MagicMock(spec=Path)
        fake_etc.__str__ = mock.Mock(return_value="/etc")
        fake_resolved = mock.MagicMock(spec=Path)
        fake_resolved.parent = Path("/private")
        fake_resolved.__str__ = mock.Mock(return_value="/private/etc")
        fake_etc.resolve.return_value = fake_resolved
        self.assertTrue(is_dangerous_path(fake_etc))

    def test_dry_run_preserves_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "fake_temp"
            sub = root / "nested"
            sub.mkdir(parents=True)
            f1 = root / "a.tmp"
            f2 = sub / "b.log"
            f1.write_bytes(b"hello")
            f2.write_bytes(b"world!!")

            target = TargetSpec(
                name="Test Temp",
                category=CleanCategory.TEMP,
                path=root,
                description="Test target",
            )
            summary = scan_targets([target], dry_run=True)
            execute_clean(summary)

            self.assertEqual(summary.total_files_found, 2)
            self.assertEqual(summary.total_bytes_found, 12)
            self.assertEqual(summary.total_files_deleted, 0)
            self.assertTrue(f1.exists())
            self.assertTrue(f2.exists())

    def test_clean_deletes_files_and_empty_dirs_but_keeps_root(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "fake_temp"
            sub = root / "level1" / "level2"
            sub.mkdir(parents=True)
            f1 = root / "one.tmp"
            f2 = sub / "two.tmp"
            f1.write_bytes(b"12345")
            f2.write_bytes(b"67890")

            target = TargetSpec(
                name="Test Temp",
                category=CleanCategory.TEMP,
                path=root,
                description="Test target",
            )
            summary = scan_targets([target], dry_run=False)
            execute_clean(summary)

            self.assertEqual(summary.total_files_deleted, 2)
            self.assertEqual(summary.total_bytes_freed, 10)
            self.assertEqual(summary.total_dirs_deleted, 2)
            self.assertTrue(root.exists(), "Target root directory must never be deleted")
            self.assertFalse(f1.exists())
            self.assertFalse(f2.exists())
            self.assertFalse((root / "level1").exists())

    def test_min_age_and_exclude_patterns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "temp_logs"
            root.mkdir()
            old_file = root / "old.log"
            new_file = root / "new.log"
            keep_file = root / "keep_me.lock"

            old_file.write_bytes(b"old")
            new_file.write_bytes(b"new")
            keep_file.write_bytes(b"keep")

            ten_days_ago = time.time() - 10 * 86400
            os.utime(old_file, (ten_days_ago, ten_days_ago))
            os.utime(keep_file, (ten_days_ago, ten_days_ago))

            target = TargetSpec(
                name="Test Logs",
                category=CleanCategory.LOGS,
                path=root,
                description="Test target",
            )
            summary = scan_targets(
                [target],
                min_age_days=2.0,
                exclude_patterns=("*.lock",),
                dry_run=False,
            )
            execute_clean(summary)

            self.assertEqual(summary.total_files_deleted, 1)
            self.assertFalse(old_file.exists())
            self.assertTrue(new_file.exists())
            self.assertTrue(keep_file.exists())

    def test_glob_non_recursive_target(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            log_dir = Path(tmp) / "xorg"
            nested = log_dir / "sub"
            nested.mkdir(parents=True)
            old_log = log_dir / "Xorg.0.log.old"
            active_log = log_dir / "Xorg.0.log"
            nested_old = nested / "nested.old"

            old_log.write_bytes(b"old")
            active_log.write_bytes(b"active")
            nested_old.write_bytes(b"nested")

            target = TargetSpec(
                name="Old Logs",
                category=CleanCategory.LOGS,
                path=log_dir,
                description="Rotated old logs",
                glob_pattern="*.old",
                recursive=False,
                delete_empty_dirs=False,
            )
            summary = scan_targets([target], dry_run=False)
            execute_clean(summary)

            self.assertEqual(summary.total_files_deleted, 1)
            self.assertFalse(old_log.exists())
            self.assertTrue(active_log.exists())
            self.assertTrue(nested_old.exists())

    def test_symlink_is_not_followed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            outside = Path(tmp) / "outside_important"
            outside.mkdir()
            secret = outside / "important.txt"
            secret.write_text("do not delete", encoding="utf-8")

            root = Path(tmp) / "temp_dir"
            root.mkdir()
            link_path = root / "linked_dir"
            try:
                os.symlink(outside, link_path, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Symlink creation requires elevated privileges on this host")

            target = TargetSpec(
                name="Temp With Symlink",
                category=CleanCategory.TEMP,
                path=root,
                description="Test symlink safety",
            )
            summary = scan_targets([target], dry_run=False)
            execute_clean(summary)

            self.assertTrue(secret.exists(), "Symlink target contents must never be touched")

    def test_reparse_point_attribute_is_detected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "temp_dir"
            root.mkdir()
            junction = root / "junction_dir"
            junction.mkdir()
            inside = junction / "inside.txt"
            inside.write_text("protected", encoding="utf-8")

            real_lstat = os.lstat

            def fake_lstat(path: Path | str):
                st = real_lstat(path)
                if Path(path) == junction:
                    fake = mock.MagicMock(wraps=st)
                    fake.st_mode = st.st_mode
                    fake.st_file_attributes = 0x400  # FILE_ATTRIBUTE_REPARSE_POINT
                    return fake
                return st

            target = TargetSpec(
                name="Temp With Junction",
                category=CleanCategory.TEMP,
                path=root,
                description="Test reparse point safety",
            )
            with mock.patch("system_cleaner.scanner.os.lstat", side_effect=fake_lstat):
                summary = scan_targets([target], dry_run=False)
                execute_clean(summary)

            self.assertEqual(summary.total_files_found, 0)
            self.assertTrue(inside.exists())

    def test_locked_file_permission_error_handled_gracefully(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "temp"
            root.mkdir()
            f1 = root / "locked.tmp"
            f2 = root / "free.tmp"
            f1.write_bytes(b"locked")
            f2.write_bytes(b"free")

            target = TargetSpec(
                name="Temp",
                category=CleanCategory.TEMP,
                path=root,
                description="Test locked file",
            )
            summary = scan_targets([target], dry_run=False)

            real_unlink = Path.unlink

            def fake_unlink(self_path: Path, missing_ok: bool = False) -> None:
                if self_path.name == "locked.tmp":
                    raise PermissionError("File in use")
                real_unlink(self_path, missing_ok=missing_ok)

            with mock.patch.object(Path, "unlink", autospec=True, side_effect=fake_unlink):
                execute_clean(summary)

            self.assertEqual(summary.total_files_deleted, 1)
            self.assertEqual(summary.total_skipped_locked, 1)
            self.assertTrue(f1.exists())
            self.assertFalse(f2.exists())

    def test_permission_denied_target_root_is_skipped_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            denied_root = Path(tmp) / "denied"
            denied_root.mkdir()
            target = TargetSpec(
                name="Denied Root",
                category=CleanCategory.TEMP,
                path=denied_root,
                description="Test permission error on target root",
            )
            with mock.patch.object(Path, "exists", side_effect=PermissionError("Access denied")):
                summary = scan_targets([target], dry_run=True)
            self.assertEqual(summary.total_files_found, 0)
            self.assertEqual(summary.total_skipped_locked, 1)

    def test_discover_targets_only_temp_and_logs(self) -> None:
        for plat in ("win32", "darwin", "linux"):
            targets = discover_targets(platform_name=plat)
            self.assertGreater(len(targets), 0)
            categories = {t.category for t in targets}
            self.assertEqual(categories, {CleanCategory.TEMP, CleanCategory.LOGS})

    def test_cli_dry_run_json_and_list_targets(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["--list-targets", "--json"])
        self.assertEqual(code, 0)
        parsed = json.loads(buf.getvalue())
        self.assertIsInstance(parsed, list)
        self.assertGreater(len(parsed), 0)
        self.assertTrue(all(item["category"] in ("temp", "logs") for item in parsed))

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "cli_temp"
            root.mkdir()
            (root / "sample.tmp").write_bytes(b"abcde")
            fake_target = TargetSpec(
                name="CLI Temp",
                category=CleanCategory.TEMP,
                path=root,
                description="CLI test",
            )

            out = io.StringIO()
            with (
                mock.patch("system_cleaner.cli.discover_targets", return_value=[fake_target]),
                redirect_stdout(out),
            ):
                rc = main(["--dry-run", "--json"])
            self.assertEqual(rc, 0)
            report = json.loads(out.getvalue())
            self.assertTrue(report["dry_run"])
            self.assertEqual(report["total_files_found"], 1)
            self.assertEqual(report["total_files_deleted"], 0)
            self.assertTrue((root / "sample.tmp").exists())


if __name__ == "__main__":
    unittest.main()
