"""Data models for targets, scan results, and cleanup reports."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class CleanCategory(str, Enum):
    """Logical categories of cleanable temporary or cache data."""

    TEMP = "temp"
    CACHE = "cache"
    BROWSERS = "browsers"
    DEV = "dev"
    LOGS = "logs"
    TRASH = "trash"


DEFAULT_CATEGORIES: tuple[CleanCategory, ...] = (
    CleanCategory.TEMP,
    CleanCategory.CACHE,
    CleanCategory.LOGS,
)

ALL_SAFE_CATEGORIES: tuple[CleanCategory, ...] = (
    CleanCategory.TEMP,
    CleanCategory.CACHE,
    CleanCategory.BROWSERS,
    CleanCategory.DEV,
    CleanCategory.LOGS,
)


@dataclass(frozen=True)
class TargetSpec:
    """Describes a directory or file-glob target eligible for cleanup."""

    name: str
    category: CleanCategory
    path: Path
    description: str
    glob_pattern: str = "*"
    recursive: bool = True
    require_owner: bool = False
    delete_empty_dirs: bool = True


@dataclass
class ScanItem:
    """A single file discovered during scanning."""

    path: Path
    size_bytes: int
    target_name: str
    category: CleanCategory
    root_path: Path


@dataclass
class CategoryReport:
    """Aggregated scan or cleanup statistics for a single category."""

    category: CleanCategory
    files_found: int = 0
    bytes_found: int = 0
    files_deleted: int = 0
    dirs_deleted: int = 0
    bytes_freed: int = 0
    skipped_locked: int = 0
    errors: list[str] = field(default_factory=list)


@dataclass
class CleanSummary:
    """Overall summary of a scan and optional cleanup run."""

    dry_run: bool
    items: list[ScanItem] = field(default_factory=list)
    empty_dirs: list[tuple[Path, Path, CleanCategory]] = field(default_factory=list)
    categories: dict[CleanCategory, CategoryReport] = field(default_factory=dict)
    trash_emptied: bool = False
    trash_message: str = ""

    @property
    def total_files_found(self) -> int:
        return sum(c.files_found for c in self.categories.values())

    @property
    def total_bytes_found(self) -> int:
        return sum(c.bytes_found for c in self.categories.values())

    @property
    def total_files_deleted(self) -> int:
        return sum(c.files_deleted for c in self.categories.values())

    @property
    def total_dirs_deleted(self) -> int:
        return sum(c.dirs_deleted for c in self.categories.values())

    @property
    def total_bytes_freed(self) -> int:
        return sum(c.bytes_freed for c in self.categories.values())

    @property
    def total_skipped_locked(self) -> int:
        return sum(c.skipped_locked for c in self.categories.values())
