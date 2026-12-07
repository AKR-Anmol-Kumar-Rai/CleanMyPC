"""Safe filesystem scanner that discovers cleanable files without modifying disk."""

from __future__ import annotations

import fnmatch
import os
import stat
import time
from pathlib import Path
from typing import Iterable

from .models import CategoryReport, CleanCategory, CleanSummary, ScanItem, TargetSpec


def is_reparse_or_symlink(path: Path) -> bool:
    """Return True if path is a symlink or Windows junction/reparse point."""
    try:
        st = os.lstat(path)
    except OSError:
        return True

    if stat.S_ISLNK(st.st_mode):
        return True

    file_attrs = getattr(st, "st_file_attributes", 0)
    reparse_flag = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)
    if reparse_flag and (file_attrs & reparse_flag):
        return True

    return False


def is_dangerous_path(path: Path) -> bool:
    """Block filesystem roots, OS system directories, and the user's home root."""
    try:
        resolved = path.resolve()
    except OSError:
        return True

    if resolved == resolved.parent:
        return True

    try:
        home_resolved = Path.home().resolve()
        if resolved == home_resolved:
            return True
    except OSError:
        pass

    blocked_exact = {
        "/",
        "/bin",
        "/boot",
        "/dev",
        "/etc",
        "/home",
        "/lib",
        "/lib64",
        "/opt",
        "/private/etc",
        "/private/var",
        "/proc",
        "/root",
        "/sbin",
        "/sys",
        "/usr",
        "/var",
        "/applications",
        "/library",
        "/system",
        "/users",
        r"c:\windows",
        r"c:\windows\system32",
        r"c:\windows\syswow64",
        r"c:\program files",
        r"c:\program files (x86)",
        r"c:\users",
    }
    candidates = {
        os.path.normpath(str(path)).rstrip("\\/").lower() or "/",
        str(resolved).rstrip("\\/").lower() or "/",
    }
    return any(candidate in blocked_exact for candidate in candidates)


def _matches_any_exclude(path: Path, root: Path, patterns: tuple[str, ...]) -> bool:
    if not patterns:
        return False
    name = path.name
    try:
        rel = str(path.relative_to(root)).replace("\\", "/")
    except ValueError:
        rel = str(path)

    for pattern in patterns:
        if fnmatch.fnmatch(name, pattern) or fnmatch.fnmatch(rel, pattern):
            return True
    return False


def _is_owned_by_current_user(st: os.stat_result) -> bool:
    getuid = getattr(os, "getuid", None)
    if getuid is None:
        return True
    return st.st_uid == getuid()


def scan_targets(
    targets: Iterable[TargetSpec],
    *,
    min_age_days: float = 0.0,
    exclude_patterns: Iterable[str] = (),
    dry_run: bool = True,
) -> CleanSummary:
    """Scan all given targets and return a CleanSummary with items and empty dirs."""
    summary = CleanSummary(dry_run=dry_run)
    excludes = tuple(exclude_patterns)
    cutoff_ts = time.time() - max(0.0, min_age_days) * 86400.0
    seen_files: set[Path] = set()

    for target in targets:
        report = summary.categories.setdefault(
            target.category, CategoryReport(category=target.category)
        )

        root = target.path
        try:
            root_ready = root.exists() and root.is_dir() and not is_reparse_or_symlink(root)
        except PermissionError:
            report.skipped_locked += 1
            continue
        except OSError:
            continue

        if not root_ready:
            continue

        if is_dangerous_path(root):
            report.errors.append(f"Refused unsafe target path: {root}")
            continue

        _scan_directory(
            current_dir=root,
            root=root,
            target=target,
            report=report,
            summary=summary,
            excludes=excludes,
            cutoff_ts=cutoff_ts,
            min_age_days=min_age_days,
            seen_files=seen_files,
        )

    return summary


def _scan_directory(
    *,
    current_dir: Path,
    root: Path,
    target: TargetSpec,
    report: CategoryReport,
    summary: CleanSummary,
    excludes: tuple[str, ...],
    cutoff_ts: float,
    min_age_days: float,
    seen_files: set[Path],
) -> None:
    try:
        with os.scandir(current_dir) as entries:
            entry_list = list(entries)
    except PermissionError:
        report.skipped_locked += 1
        return
    except OSError as exc:
        report.errors.append(f"{current_dir}: {exc}")
        return

    for entry in entry_list:
        entry_path = Path(entry.path)
        if is_reparse_or_symlink(entry_path):
            continue

        if _matches_any_exclude(entry_path, root, excludes):
            continue

        try:
            st = os.lstat(entry_path)
        except PermissionError:
            report.skipped_locked += 1
            continue
        except OSError:
            continue

        if target.require_owner and not _is_owned_by_current_user(st):
            continue

        if stat.S_ISDIR(st.st_mode):
            if not target.recursive:
                continue
            _scan_directory(
                current_dir=entry_path,
                root=root,
                target=target,
                report=report,
                summary=summary,
                excludes=excludes,
                cutoff_ts=cutoff_ts,
                min_age_days=min_age_days,
                seen_files=seen_files,
            )
            if target.delete_empty_dirs and (min_age_days <= 0.0 or st.st_mtime <= cutoff_ts):
                summary.empty_dirs.append((entry_path, root, target.category))
        elif stat.S_ISREG(st.st_mode):
            if target.glob_pattern != "*" and not fnmatch.fnmatch(entry_path.name, target.glob_pattern):
                continue
            if min_age_days > 0.0 and st.st_mtime > cutoff_ts:
                continue

            if entry_path in seen_files:
                continue
            seen_files.add(entry_path)

            size = max(0, st.st_size)
            summary.items.append(
                ScanItem(
                    path=entry_path,
                    size_bytes=size,
                    target_name=target.name,
                    category=target.category,
                    root_path=root,
                )
            )
            report.files_found += 1
            report.bytes_found += size
