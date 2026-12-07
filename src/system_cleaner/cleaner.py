"""Safe cleanup execution engine with dry-run support and locked-file tolerance."""

from __future__ import annotations

from pathlib import Path

from .models import CategoryReport, CleanSummary
from .scanner import is_dangerous_path, is_reparse_or_symlink


def _is_within_root(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return path.resolve() != root.resolve()
    except (OSError, ValueError):
        return False


def execute_clean(summary: CleanSummary) -> CleanSummary:
    """Delete files and empty directories recorded in summary (unless dry_run=True)."""
    if summary.dry_run:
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

    return summary
