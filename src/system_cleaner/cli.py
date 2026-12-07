"""Command-line interface for System Cleaner."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Sequence

from . import __version__
from .cleaner import execute_clean
from .models import (
    ALL_SAFE_CATEGORIES,
    DEFAULT_CATEGORIES,
    CleanCategory,
    CleanSummary,
)
from .scanner import scan_targets
from .targets import discover_targets


def format_bytes(num_bytes: int) -> str:
    """Format a byte count into a human-readable unit."""
    size = float(max(0, num_bytes))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024.0 or unit == "TB":
            if unit == "B":
                return f"{int(size)} B"
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} TB"


def _supports_color() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()


def _color(text: str, code: str, enabled: bool) -> str:
    if not enabled:
        return text
    return f"\033[{code}m{text}\033[0m"


def _parse_categories(raw_values: Sequence[str] | None, use_all: bool) -> tuple[list[CleanCategory], bool]:
    if use_all:
        return list(ALL_SAFE_CATEGORIES), False

    if not raw_values:
        return list(DEFAULT_CATEGORIES), False

    selected: list[CleanCategory] = []
    include_trash = False
    valid_names = {c.value: c for c in CleanCategory}

    for raw in raw_values:
        for token in raw.split(","):
            name = token.strip().lower()
            if not name:
                continue
            if name == "all":
                for cat in ALL_SAFE_CATEGORIES:
                    if cat not in selected:
                        selected.append(cat)
                continue
            if name not in valid_names:
                choices = ", ".join(sorted(valid_names))
                raise argparse.ArgumentTypeError(
                    f"Unknown category '{name}'. Valid choices: {choices}, all"
                )
            cat = valid_names[name]
            if cat == CleanCategory.TRASH:
                include_trash = True
            elif cat not in selected:
                selected.append(cat)

    return selected, include_trash


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="system-cleaner",
        description=(
            "Safely scan and remove temporary files, caches, and logs to reclaim disk space."
        ),
    )
    parser.add_argument(
        "-n",
        "--dry-run",
        action="store_true",
        help="Preview files and reclaimable space without deleting anything.",
    )
    parser.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="Skip the interactive confirmation prompt.",
    )
    parser.add_argument(
        "-c",
        "--categories",
        action="append",
        metavar="LIST",
        help=(
            "Comma-separated categories to clean: temp, cache, logs, browsers, dev, trash, all. "
            "Default: temp,cache,logs."
        ),
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Include all safe categories (temp, cache, logs, browsers, dev).",
    )
    parser.add_argument(
        "--include-trash",
        action="store_true",
        help="Also empty the OS Recycle Bin / Trash (disabled by default).",
    )
    parser.add_argument(
        "--min-age",
        type=float,
        default=0.0,
        metavar="DAYS",
        help="Only remove files older than DAYS days (default: 0).",
    )
    parser.add_argument(
        "--exclude",
        action="append",
        default=[],
        metavar="GLOB",
        help="Exclude file names or relative paths matching GLOB (repeatable).",
    )
    parser.add_argument(
        "--list-targets",
        action="store_true",
        help="List target paths for this OS and exit without scanning.",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Show top discovered files and detailed warnings.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit scan/cleanup summary as JSON.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
    )
    return parser


def _summary_to_dict(summary: CleanSummary) -> dict:
    return {
        "dry_run": summary.dry_run,
        "total_files_found": summary.total_files_found,
        "total_bytes_found": summary.total_bytes_found,
        "total_files_deleted": summary.total_files_deleted,
        "total_dirs_deleted": summary.total_dirs_deleted,
        "total_bytes_freed": summary.total_bytes_freed,
        "total_skipped_locked": summary.total_skipped_locked,
        "trash_emptied": summary.trash_emptied,
        "trash_message": summary.trash_message,
        "categories": {
            cat.value: {
                "files_found": rep.files_found,
                "bytes_found": rep.bytes_found,
                "files_deleted": rep.files_deleted,
                "dirs_deleted": rep.dirs_deleted,
                "bytes_freed": rep.bytes_freed,
                "skipped_locked": rep.skipped_locked,
                "errors": rep.errors,
            }
            for cat, rep in summary.categories.items()
        },
    }


def _safe_exists(path: Path) -> bool:
    try:
        return path.exists()
    except OSError:
        return False


def _print_scan_table(summary: CleanSummary, color_enabled: bool, verbose: bool) -> None:
    header = _color("System Cleaner Scan Summary", "1;36", color_enabled)
    print(f"\n{header}")
    print("-" * 58)
    print(f"{'Category':<14} {'Files':>10} {'Reclaimable':>16} {'Locked':>10}")
    print("-" * 58)
    for cat, rep in summary.categories.items():
        if rep.files_found == 0 and rep.skipped_locked == 0 and not rep.errors:
            continue
        print(
            f"{cat.value:<14} {rep.files_found:>10,} {format_bytes(rep.bytes_found):>16} {rep.skipped_locked:>10,}"
        )
    print("-" * 58)
    print(
        f"{'TOTAL':<14} {summary.total_files_found:>10,} "
        f"{format_bytes(summary.total_bytes_found):>16} {summary.total_skipped_locked:>10,}"
    )

    if verbose and summary.items:
        top_items = sorted(summary.items, key=lambda i: i.size_bytes, reverse=True)[:15]
        print("\nLargest cleanable files:")
        for item in top_items:
            print(f"  {format_bytes(item.size_bytes):>10}  [{item.category.value}] {item.path}")


def _print_clean_result(summary: CleanSummary, color_enabled: bool, verbose: bool) -> None:
    if summary.dry_run:
        tag = _color("[DRY RUN]", "1;33", color_enabled)
        print(
            f"\n{tag} Would remove {summary.total_files_found:,} file(s) "
            f"and free up to {format_bytes(summary.total_bytes_found)}."
        )
        if summary.trash_message:
            print(f"  {summary.trash_message}")
        return

    tag = _color("[DONE]", "1;32", color_enabled)
    print(
        f"\n{tag} Removed {summary.total_files_deleted:,} file(s) and "
        f"{summary.total_dirs_deleted:,} empty folder(s), freeing "
        f"{format_bytes(summary.total_bytes_freed)}."
    )
    if summary.total_skipped_locked > 0:
        print(
            f"  Skipped {summary.total_skipped_locked:,} locked/in-use item(s) "
            "(normal for files currently open by running apps)."
        )
    if summary.trash_message:
        print(f"  {summary.trash_message}")

    if verbose:
        for cat, rep in summary.categories.items():
            for err in rep.errors:
                print(f"  [warn:{cat.value}] {err}", file=sys.stderr)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.min_age < 0:
        parser.error("--min-age must be 0 or greater.")

    try:
        categories, trash_from_cat = _parse_categories(args.categories, args.all)
    except argparse.ArgumentTypeError as exc:
        parser.error(str(exc))

    include_trash = args.include_trash or trash_from_cat
    targets = discover_targets(categories=categories)

    if args.list_targets:
        if args.json:
            print(
                json.dumps(
                    [
                        {
                            "name": t.name,
                            "category": t.category.value,
                            "path": str(t.path),
                            "exists": _safe_exists(t.path),
                            "description": t.description,
                        }
                        for t in targets
                    ],
                    indent=2,
                )
            )
            return 0

        print(f"Discovered {len(targets)} target location(s) for {sys.platform}:")
        for t in targets:
            status = "exists" if _safe_exists(t.path) else "missing"
            print(f"  [{t.category.value:<8}] {t.name}: {t.path} ({status})")
        return 0

    color_enabled = _supports_color() and not args.json
    summary = scan_targets(
        targets,
        min_age_days=args.min_age,
        exclude_patterns=args.exclude,
        dry_run=args.dry_run,
    )

    if not args.json:
        _print_scan_table(summary, color_enabled, args.verbose)

    if summary.total_files_found == 0 and not include_trash:
        if args.json:
            print(json.dumps(_summary_to_dict(summary), indent=2))
        else:
            print("\nNo cleanable files found. Your system is already tidy!")
        return 0

    if not args.dry_run and not args.yes:
        if args.json:
            parser.error("--json without --dry-run requires --yes to avoid interactive prompt.")
        trash_note = " and empty OS Trash/Recycle Bin" if include_trash else ""
        try:
            answer = input(
                f"\nDelete {summary.total_files_found:,} file(s) "
                f"({format_bytes(summary.total_bytes_found)}){trash_note}? [y/N]: "
            ).strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nCancelled. No files were deleted.")
            return 1

        if answer not in ("y", "yes"):
            print("Cancelled. No files were deleted.")
            return 0

    execute_clean(summary, include_trash=include_trash)

    if args.json:
        print(json.dumps(_summary_to_dict(summary), indent=2))
    else:
        _print_clean_result(summary, color_enabled, args.verbose)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
