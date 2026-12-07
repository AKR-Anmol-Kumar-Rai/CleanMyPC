"""Safe cleanup execution engine with dry-run support and locked-file tolerance."""

from __future__ import annotations

import ctypes
import os
import sys
from pathlib import Path

from .models import CategoryReport, CleanCategory, CleanSummary
from .scanner import is_dangerous_path, is_reparse_or_symlink


def _is_within_root(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return path.resolve() != root.resolve()
    except (OSError, ValueError):
        return False


def _empty_os_trash() -> tuple[bool, str]:
    """Empty the OS Recycle Bin / Trash when explicitly requested."""
    if sys.platform.startswith("win"):
        try:
            # SHERB_NOCONFIRMATION (0x1) | SHERB_NOPROGRESSUI (0x2) | SHERB_NOSOUND (0x4)
            flags = 0x1 | 0x2 | 0x4
            hr = ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, flags)
            # S_OK = 0, E_UNEXPECTED = -2147418113 (0x8000FFFF, returned when Recycle Bin is already empty)
            if hr == 0:
                return True, "Windows Recycle Bin emptied."
            if hr == -2147418113 or hr == 0x8000FFFF:
                return True, "Windows Recycle Bin is already empty."
            return False, f"Windows Recycle Bin returned status code {hr}."
        except Exception as exc:
            return False, f"Failed to empty Windows Recycle Bin: {exc}"

    trash_dirs: list[Path] = []
    if sys.platform == "darwin":
        trash_dirs.append(Path.home() / ".Trash")
    else:
        xdg_data = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
        trash_dirs.extend([xdg_data / "Trash" / "files", xdg_data / "Trash" / "info"])

    removed = 0
    for trash_dir in trash_dirs:
        try:
            if not trash_dir.is_dir() or is_reparse_or_symlink(trash_dir):
                continue
        except OSError:
            continue
        for root_str, dirnames, filenames in os.walk(trash_dir, topdown=False, followlinks=False):
            root_path = Path(root_str)
            for fname in filenames:
                fpath = root_path / fname
                try:
                    if not is_reparse_or_symlink(fpath):
                        fpath.unlink()
                        removed += 1
                except OSError:
                    pass
            for dname in dirnames:
                dpath = root_path / dname
                try:
                    if not is_reparse_or_symlink(dpath):
                        dpath.rmdir()
                except OSError:
                    pass

    return True, f"Removed {removed} item(s) from Trash."


def execute_clean(
    summary: CleanSummary,
    *,
    include_trash: bool = False,
) -> CleanSummary:
    """Delete files and empty directories recorded in summary (unless dry_run=True)."""
    if summary.dry_run:
        if include_trash:
            summary.trash_message = "Dry run: OS Trash / Recycle Bin would be emptied."
        return summary

    for item in summary.items:
        report = summary.categories.setdefault(
            item.category, CategoryReport(category=item.category)
        )

        if is_dangerous_path(item.root_path) or not _is_within_root(item.path, item.root_path):
            report.errors.append(f"Refused unsafe deletion path: {item.path}")
            continue

        if is_reparse_or_symlink(item.path):
            continue

        try:
            item.path.unlink()
            report.files_deleted += 1
            report.bytes_freed += item.size_bytes
        except FileNotFoundError:
            continue
        except PermissionError:
            report.skipped_locked += 1
        except OSError as exc:
            # Windows sharing violations (WinError 32 / 33) mean file is in active use.
            if getattr(exc, "winerror", None) in (5, 32, 33):
                report.skipped_locked += 1
            else:
                report.errors.append(f"{item.path}: {exc}")

    # Remove empty subdirectories deepest-first so nested empty trees collapse cleanly.
    sorted_dirs = sorted(
        summary.empty_dirs,
        key=lambda entry: len(entry[0].parts),
        reverse=True,
    )
    seen_dirs: set[Path] = set()
    for dir_path, root_path, category in sorted_dirs:
        if dir_path in seen_dirs:
            continue
        seen_dirs.add(dir_path)

        if is_dangerous_path(root_path) or not _is_within_root(dir_path, root_path):
            continue
        if is_reparse_or_symlink(dir_path):
            continue

        report = summary.categories.setdefault(category, CategoryReport(category=category))
        try:
            # rmdir() only succeeds when the directory is completely empty.
            dir_path.rmdir()
            report.dirs_deleted += 1
        except OSError:
            pass

    if include_trash:
        ok, msg = _empty_os_trash()
        summary.trash_emptied = ok
        summary.trash_message = msg
        summary.categories.setdefault(
            CleanCategory.TRASH, CategoryReport(category=CleanCategory.TRASH)
        )

    return summary
