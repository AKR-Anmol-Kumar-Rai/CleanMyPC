"""Cross-platform discovery of safe temporary, cache, log, and browser targets."""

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
            key_path = str(target.path.resolve()).lower() if sys.platform == "win32" else str(target.path.resolve())
        except OSError:
            key_path = str(target.path)
        key = (key_path, target.glob_pattern, target.category)
        if key not in seen:
            seen.add(key)
            result.append(target)
    return result


def _safe_is_dir(path: Path) -> bool:
    try:
        return path.is_dir() and not path.is_symlink()
    except OSError:
        return False


def _discover_profile_subpaths(
    base_dir: Path,
    profile_glob: str,
    relative_subpaths: tuple[str, ...],
    name_prefix: str,
    category: CleanCategory,
    description: str,
) -> list[TargetSpec]:
    """Find cache subdirectories across browser profiles without touching profile data."""
    targets: list[TargetSpec] = []
    if not _safe_is_dir(base_dir):
        return targets

    try:
        profile_dirs = sorted(p for p in base_dir.glob(profile_glob) if _safe_is_dir(p))
    except OSError:
        return targets

    for profile_dir in profile_dirs:
        for rel in relative_subpaths:
            candidate = profile_dir / rel
            if _safe_is_dir(candidate):
                targets.append(
                    TargetSpec(
                        name=f"{name_prefix} ({profile_dir.name}/{rel})",
                        category=category,
                        path=candidate,
                        description=description,
                    )
                )
    return targets


def _windows_targets() -> list[TargetSpec]:
    home = Path.home()
    local_app_data = Path(os.environ.get("LOCALAPPDATA", home / "AppData" / "Local"))
    app_data = Path(os.environ.get("APPDATA", home / "AppData" / "Roaming"))
    win_dir = Path(os.environ.get("SystemRoot", r"C:\Windows"))

    targets: list[TargetSpec] = []

    # 1. User & system temporary files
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

    # 2. Safe system & application caches
    explorer_dir = local_app_data / "Microsoft" / "Windows" / "Explorer"
    targets.extend(
        [
            TargetSpec(
                name="Windows Thumbnail Cache",
                category=CleanCategory.CACHE,
                path=explorer_dir,
                description="Explorer thumbnail database files",
                glob_pattern="thumbcache_*.db",
                recursive=False,
                delete_empty_dirs=False,
            ),
            TargetSpec(
                name="Windows Icon Cache",
                category=CleanCategory.CACHE,
                path=explorer_dir,
                description="Explorer icon database files",
                glob_pattern="iconcache_*.db",
                recursive=False,
                delete_empty_dirs=False,
            ),
            TargetSpec(
                name="DirectX Shader Cache",
                category=CleanCategory.CACHE,
                path=local_app_data / "D3DSCache",
                description="Compiled DirectX shader cache",
            ),
            TargetSpec(
                name="NVIDIA DX Cache",
                category=CleanCategory.CACHE,
                path=local_app_data / "NVIDIA" / "DXCache",
                description="NVIDIA DirectX shader cache",
            ),
            TargetSpec(
                name="NVIDIA GL Cache",
                category=CleanCategory.CACHE,
                path=local_app_data / "NVIDIA" / "GLCache",
                description="NVIDIA OpenGL shader cache",
            ),
            TargetSpec(
                name="AMD DxCache",
                category=CleanCategory.CACHE,
                path=local_app_data / "AMD" / "DxCache",
                description="AMD DirectX shader cache",
            ),
        ]
    )

    # 3. Logs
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
                description="npm debug log files",
            ),
            TargetSpec(
                name="npm Logs (Roaming)",
                category=CleanCategory.LOGS,
                path=app_data / "npm-cache" / "_logs",
                description="npm debug log files",
            ),
            TargetSpec(
                name="pip Logs",
                category=CleanCategory.LOGS,
                path=local_app_data / "pip" / "log",
                description="pip diagnostic log files",
            ),
        ]
    )

    # 4. Browser caches ONLY (never cookies, passwords, history, or bookmarks)
    chromium_subpaths = (
        "Cache/Cache_Data",
        "Code Cache",
        "GPUCache",
        "GrShaderCache",
        "ShaderCache",
    )
    for browser_name, user_data_dir in (
        ("Chrome", local_app_data / "Google" / "Chrome" / "User Data"),
        ("Edge", local_app_data / "Microsoft" / "Edge" / "User Data"),
        ("Brave", local_app_data / "BraveSoftware" / "Brave-Browser" / "User Data"),
    ):
        for profile_glob in ("Default", "Profile *"):
            targets.extend(
                _discover_profile_subpaths(
                    base_dir=user_data_dir,
                    profile_glob=profile_glob,
                    relative_subpaths=chromium_subpaths,
                    name_prefix=f"{browser_name} Cache",
                    category=CleanCategory.BROWSERS,
                    description=f"{browser_name} temporary web/code/GPU cache",
                )
            )

    targets.extend(
        _discover_profile_subpaths(
            base_dir=local_app_data / "Mozilla" / "Firefox" / "Profiles",
            profile_glob="*",
            relative_subpaths=("cache2", "startupCache", "jumpListCache"),
            name_prefix="Firefox Cache",
            category=CleanCategory.BROWSERS,
            description="Firefox temporary web cache",
        )
    )

    # 5. Developer tool caches (safe to regenerate)
    targets.extend(
        [
            TargetSpec(
                name="pip Cache",
                category=CleanCategory.DEV,
                path=local_app_data / "pip" / "Cache",
                description="Python pip HTTP and wheel cache",
            ),
            TargetSpec(
                name="uv Cache",
                category=CleanCategory.DEV,
                path=local_app_data / "uv" / "cache",
                description="Python uv package cache",
            ),
            TargetSpec(
                name="npm Cache (Local)",
                category=CleanCategory.DEV,
                path=local_app_data / "npm-cache" / "_cacache",
                description="Node npm HTTP content cache",
            ),
            TargetSpec(
                name="npm Cache (Roaming)",
                category=CleanCategory.DEV,
                path=app_data / "npm-cache" / "_cacache",
                description="Node npm HTTP content cache",
            ),
            TargetSpec(
                name="Yarn Cache",
                category=CleanCategory.DEV,
                path=local_app_data / "Yarn" / "Cache",
                description="Yarn package cache",
            ),
            TargetSpec(
                name="Go Build Cache",
                category=CleanCategory.DEV,
                path=local_app_data / "go-build",
                description="Go compiler build cache",
            ),
            TargetSpec(
                name="Ruff Cache",
                category=CleanCategory.DEV,
                path=local_app_data / "ruff" / "cache",
                description="Ruff linter cache",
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
            name="System /tmp (User-Owned)",
            category=CleanCategory.TEMP,
            path=Path("/tmp"),
            description="User-owned temporary files in /tmp",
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
            description="User application log files",
        ),
        TargetSpec(
            name="npm Logs",
            category=CleanCategory.LOGS,
            path=home / ".npm" / "_logs",
            description="npm debug log files",
        ),
        TargetSpec(
            name="Homebrew Caches",
            category=CleanCategory.CACHE,
            path=caches / "Homebrew",
            description="Downloaded Homebrew archives and caches",
        ),
        TargetSpec(
            name="pip Cache",
            category=CleanCategory.DEV,
            path=caches / "pip",
            description="Python pip HTTP and wheel cache",
        ),
        TargetSpec(
            name="uv Cache",
            category=CleanCategory.DEV,
            path=caches / "uv",
            description="Python uv package cache",
        ),
        TargetSpec(
            name="npm Cache",
            category=CleanCategory.DEV,
            path=home / ".npm" / "_cacache",
            description="Node npm HTTP content cache",
        ),
        TargetSpec(
            name="Yarn Cache",
            category=CleanCategory.DEV,
            path=caches / "Yarn",
            description="Yarn package cache",
        ),
        TargetSpec(
            name="Go Build Cache",
            category=CleanCategory.DEV,
            path=caches / "go-build",
            description="Go compiler build cache",
        ),
        TargetSpec(
            name="Xcode DerivedData",
            category=CleanCategory.DEV,
            path=home / "Library" / "Developer" / "Xcode" / "DerivedData",
            description="Xcode intermediate build artifacts",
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

    for browser_name, base_dir in (
        ("Chrome", caches / "Google" / "Chrome"),
        ("Edge", caches / "Microsoft Edge"),
        ("Brave", caches / "BraveSoftware" / "Brave-Browser"),
    ):
        for profile_glob in ("Default", "Profile *"):
            targets.extend(
                _discover_profile_subpaths(
                    base_dir=base_dir,
                    profile_glob=profile_glob,
                    relative_subpaths=("Cache", "Code Cache"),
                    name_prefix=f"{browser_name} Cache",
                    category=CleanCategory.BROWSERS,
                    description=f"{browser_name} temporary web/code cache",
                )
            )

    targets.extend(
        _discover_profile_subpaths(
            base_dir=caches / "Mozilla" / "Firefox" / "Profiles",
            profile_glob="*",
            relative_subpaths=("cache2", "startupCache"),
            name_prefix="Firefox Cache",
            category=CleanCategory.BROWSERS,
            description="Firefox temporary web cache",
        )
    )

    return targets


def _linux_targets() -> list[TargetSpec]:
    home = Path.home()
    xdg_cache = Path(os.environ.get("XDG_CACHE_HOME", home / ".cache"))

    targets: list[TargetSpec] = [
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
            name="Thumbnail Cache",
            category=CleanCategory.CACHE,
            path=xdg_cache / "thumbnails",
            description="Desktop thumbnail image cache",
        ),
        TargetSpec(
            name="Fontconfig Cache",
            category=CleanCategory.CACHE,
            path=xdg_cache / "fontconfig",
            description="Fontconfig cache files",
        ),
        TargetSpec(
            name="Mesa Shader Cache",
            category=CleanCategory.CACHE,
            path=xdg_cache / "mesa_shader_cache",
            description="Mesa OpenGL/Vulkan shader cache",
        ),
        TargetSpec(
            name="npm Logs",
            category=CleanCategory.LOGS,
            path=home / ".npm" / "_logs",
            description="npm debug log files",
        ),
        TargetSpec(
            name="pip Logs",
            category=CleanCategory.LOGS,
            path=xdg_cache / "pip" / "log",
            description="pip diagnostic log files",
        ),
        TargetSpec(
            name="pip Cache",
            category=CleanCategory.DEV,
            path=xdg_cache / "pip",
            description="Python pip HTTP and wheel cache",
        ),
        TargetSpec(
            name="uv Cache",
            category=CleanCategory.DEV,
            path=xdg_cache / "uv",
            description="Python uv package cache",
        ),
        TargetSpec(
            name="npm Cache",
            category=CleanCategory.DEV,
            path=home / ".npm" / "_cacache",
            description="Node npm HTTP content cache",
        ),
        TargetSpec(
            name="Yarn Cache",
            category=CleanCategory.DEV,
            path=xdg_cache / "yarn",
            description="Yarn package cache",
        ),
        TargetSpec(
            name="Go Build Cache",
            category=CleanCategory.DEV,
            path=xdg_cache / "go-build",
            description="Go compiler build cache",
        ),
        TargetSpec(
            name="Ruff Cache",
            category=CleanCategory.DEV,
            path=xdg_cache / "ruff",
            description="Ruff linter cache",
        ),
        TargetSpec(
            name="Mypy Cache",
            category=CleanCategory.DEV,
            path=xdg_cache / "mypy",
            description="Mypy type-checker cache",
        ),
    ]

    for browser_name, base_dir in (
        ("Chrome", xdg_cache / "google-chrome"),
        ("Chromium", xdg_cache / "chromium"),
        ("Edge", xdg_cache / "microsoft-edge"),
        ("Brave", xdg_cache / "BraveSoftware" / "Brave-Browser"),
    ):
        for profile_glob in ("Default", "Profile *"):
            targets.extend(
                _discover_profile_subpaths(
                    base_dir=base_dir,
                    profile_glob=profile_glob,
                    relative_subpaths=("Cache", "Code Cache"),
                    name_prefix=f"{browser_name} Cache",
                    category=CleanCategory.BROWSERS,
                    description=f"{browser_name} temporary web/code cache",
                )
            )

    targets.extend(
        _discover_profile_subpaths(
            base_dir=xdg_cache / "mozilla" / "firefox",
            profile_glob="*",
            relative_subpaths=("cache2", "startupCache"),
            name_prefix="Firefox Cache",
            category=CleanCategory.BROWSERS,
            description="Firefox temporary web cache",
        )
    )

    return targets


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
