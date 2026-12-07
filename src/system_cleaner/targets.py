"""Cross-platform discovery of safe temporary file and temporary log targets."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Iterable

from .models import CleanCategory, TargetSpec


def _existing_env_paths(names: Iterable[str]) -> list[Path]:
    paths: list[Path] = []
    for name in names:
        val = os.environ.get(name)
        if val:
            paths.append(Path(val))
    return paths


def _dedupe_targets(targets: Iterable[TargetSpec]) -> list[TargetSpec]:
    """Remove duplicate targets pointing to the exact same resolved path and pattern."""
    seen: set[tuple[str, str, CleanCategory]] = set()
    result: list[TargetSpec] = []
    for target in targets:
        try:
            key_path = (
                str(target.path.resolve()).lower()
                if sys.platform == "win32"
                else str(target.path.resolve())
            )
        except OSError:
            key_path = str(target.path)
        key = (key_path, target.glob_pattern, target.category)
        if key not in seen:
            seen.add(key)
            result.append(target)
    return result


def _windows_targets() -> list[TargetSpec]:
    home = Path.home()
    local_app_data = Path(os.environ.get("LOCALAPPDATA", home / "AppData" / "Local"))
    app_data = Path(os.environ.get("APPDATA", home / "AppData" / "Roaming"))
    win_dir = Path(os.environ.get("SystemRoot", r"C:\Windows"))

    targets: list[TargetSpec] = []

    # Temporary files
    for idx, env_path in enumerate(_existing_env_paths(("TEMP", "TMP"))):
        targets.append(
            TargetSpec(
                name=f"User Temp ({'TEMP' if idx == 0 else 'TMP'})",
                category=CleanCategory.TEMP,
                path=env_path,
                description="User temporary files",
            )
        )

    targets.extend(
        [
            TargetSpec(
                name="LocalAppData Temp",
                category=CleanCategory.TEMP,
                path=local_app_data / "Temp",
                description="Local user temporary files",
            ),
            TargetSpec(
                name="Windows Temp",
                category=CleanCategory.TEMP,
                path=win_dir / "Temp",
                description="System-wide Windows temporary files (some files require admin)",
            ),
            TargetSpec(
                name="Crash Dumps",
                category=CleanCategory.TEMP,
                path=local_app_data / "CrashDumps",
                description="Application crash dump files",
            ),
            TargetSpec(
                name="Windows Error Reporting Archive",
                category=CleanCategory.TEMP,
                path=local_app_data / "Microsoft" / "Windows" / "WER" / "ReportArchive",
                description="Archived Windows Error Reporting diagnostics",
            ),
            TargetSpec(
                name="Windows Error Reporting Queue",
                category=CleanCategory.TEMP,
                path=local_app_data / "Microsoft" / "Windows" / "WER" / "ReportQueue",
                description="Queued Windows Error Reporting diagnostics",
            ),
            TargetSpec(
                name="Squirrel Installer Temp",
                category=CleanCategory.TEMP,
                path=local_app_data / "SquirrelTemp",
                description="Temporary files left by Electron/Squirrel updaters",
            ),
        ]
    )

    # Temporary diagnostic logs
    targets.extend(
        [
            TargetSpec(
                name="Windows Error Reporting Temp Logs",
                category=CleanCategory.LOGS,
                path=local_app_data / "Microsoft" / "Windows" / "WER" / "Temp",
                description="Temporary error reporting logs",
            ),
            TargetSpec(
                name="npm Logs (Local)",
                category=CleanCategory.LOGS,
                path=local_app_data / "npm-cache" / "_logs",
                description="npm temporary debug log files",
            ),
            TargetSpec(
                name="npm Logs (Roaming)",
                category=CleanCategory.LOGS,
                path=app_data / "npm-cache" / "_logs",
                description="npm temporary debug log files",
            ),
            TargetSpec(
                name="pip Logs",
                category=CleanCategory.LOGS,
                path=local_app_data / "pip" / "log",
                description="pip temporary diagnostic log files",
            ),
        ]
    )

    return targets


def _macos_targets() -> list[TargetSpec]:
    home = Path.home()
    caches = home / "Library" / "Caches"
    logs = home / "Library" / "Logs"

    targets: list[TargetSpec] = [
        TargetSpec(
            name="System /private/tmp (User-Owned)",
            category=CleanCategory.TEMP,
            path=Path("/private/tmp"),
            description="User-owned temporary files in /private/tmp",
            require_owner=True,
        ),
        TargetSpec(
            name="System /private/var/tmp (User-Owned)",
            category=CleanCategory.TEMP,
            path=Path("/private/var/tmp"),
            description="User-owned temporary files in /private/var/tmp",
            require_owner=True,
        ),
        TargetSpec(
            name="macOS User Logs",
            category=CleanCategory.LOGS,
            path=logs,
            description="User application temporary log files",
        ),
        TargetSpec(
            name="npm Logs",
            category=CleanCategory.LOGS,
            path=home / ".npm" / "_logs",
            description="npm temporary debug log files",
        ),
        TargetSpec(
            name="pip Logs",
            category=CleanCategory.LOGS,
            path=caches / "pip" / "log",
            description="pip temporary diagnostic log files",
        ),
    ]

    for env_path in _existing_env_paths(("TMPDIR",)):
        targets.append(
            TargetSpec(
                name="User TMPDIR",
                category=CleanCategory.TEMP,
                path=env_path,
                description="macOS per-user temporary directory",
                require_owner=True,
            )
        )

    return targets


def _linux_targets() -> list[TargetSpec]:
    home = Path.home()
    xdg_cache = Path(os.environ.get("XDG_CACHE_HOME", home / ".cache"))
    xdg_data = Path(os.environ.get("XDG_DATA_HOME", home / ".local" / "share"))

    return [
        TargetSpec(
            name="System /tmp (User-Owned)",
            category=CleanCategory.TEMP,
            path=Path("/tmp"),
            description="User-owned temporary files in /tmp",
            require_owner=True,
        ),
        TargetSpec(
            name="System /var/tmp (User-Owned)",
            category=CleanCategory.TEMP,
            path=Path("/var/tmp"),
            description="User-owned temporary files in /var/tmp",
            require_owner=True,
        ),
        TargetSpec(
            name="npm Logs",
            category=CleanCategory.LOGS,
            path=home / ".npm" / "_logs",
            description="npm temporary debug log files",
        ),
        TargetSpec(
            name="pip Logs",
            category=CleanCategory.LOGS,
            path=xdg_cache / "pip" / "log",
            description="pip temporary diagnostic log files",
        ),
        TargetSpec(
            name="Xorg Old Logs",
            category=CleanCategory.LOGS,
            path=xdg_data / "xorg",
            description="Rotated Xorg log files (*.old)",
            glob_pattern="*.old",
            recursive=False,
            delete_empty_dirs=False,
        ),
    ]


def discover_targets(
    categories: Iterable[CleanCategory] | None = None,
    platform_name: str | None = None,
) -> list[TargetSpec]:
    """Return deduplicated targets for the current (or specified) OS and categories."""
    plat = platform_name or sys.platform
    if plat.startswith("win"):
        raw = _windows_targets()
    elif plat == "darwin":
        raw = _macos_targets()
    else:
        raw = _linux_targets()

    deduped = _dedupe_targets(raw)
    if categories is None:
        return deduped

    allowed = set(categories)
    return [t for t in deduped if t.category in allowed]
