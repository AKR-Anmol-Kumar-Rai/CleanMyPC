# System Cleaner

A **zero-dependency, cross-platform** CLI tool to safely scan and clear temporary files, OS caches, logs, and browser/developer caches on **Windows**, **macOS**, and **Linux** so anyone who downloads this repository can reclaim disk space in seconds.

## Features

- **Zero external dependencies** — runs with Python 3.9+ standard library only.
- **Cross-platform** — automatically detects safe targets for Windows, macOS, and Linux.
- **Safe by default**:
  - Interactive confirmation before deleting anything (or use `--dry-run` to preview first).
  - Never follows symlinks or Windows junctions/reparse points.
  - Never deletes target root directories, system directories, or user documents.
  - Browser cleaning targets **only** web/code/GPU caches — **never** cookies, passwords, history, or bookmarks.
  - OS Recycle Bin / Trash is **excluded by default** unless you explicitly pass `--include-trash`.
  - Gracefully skips files currently locked/in use by running applications.
- **Automation friendly** — supports `--yes`, `--min-age`, `--exclude`, and `--json`.

---

## Quick Start (Download & Run)

Anyone can download this repo from GitHub (via `git clone` or **Download ZIP**) and run it immediately without installing packages:

### Windows

```powershell
git clone https://github.com/<your-username>/system-cleaner.git
cd system-cleaner

# Preview what would be cleaned (safe dry run)
python run_cleaner.py --dry-run

# Interactive scan + prompt before deleting
python run_cleaner.py
```

Or double-click `clean.bat` in Windows Explorer!

### macOS & Linux

```bash
git clone https://github.com/<your-username>/system-cleaner.git
cd system-cleaner

# Preview what would be cleaned (safe dry run)
python3 run_cleaner.py --dry-run

# Interactive scan + prompt before deleting
python3 run_cleaner.py
```

Or run `./clean.sh` (make it executable once with `chmod +x clean.sh`).

### Optional: Install as a global CLI command

```bash
pip install .
system-cleaner --dry-run
```

---

## Usage Examples

```bash
# 1. Preview reclaimable space without deleting anything
python run_cleaner.py --dry-run

# 2. Clean default safe categories (temp, cache, logs) with confirmation prompt
python run_cleaner.py

# 3. Clean ALL safe categories (includes browser & dev caches) without prompting
python run_cleaner.py --all --yes

# 4. Only clean specific categories
python run_cleaner.py --categories temp,browsers --dry-run

# 5. Only delete files older than 7 days
python run_cleaner.py --min-age 7

# 6. Exclude specific file patterns
python run_cleaner.py --exclude "*.log" --exclude "important_*"

# 7. Include OS Recycle Bin / Trash
python run_cleaner.py --include-trash

# 8. List all target directories detected on your OS
python run_cleaner.py --list-targets

# 9. Emit JSON output for scripts or monitoring
python run_cleaner.py --all --yes --json
```

---

## Cleanup Categories

| Category | Included by default? | What it cleans |
| --- | :---: | --- |
| `temp` | Yes | User/OS temp folders (`%TEMP%`, `C:\Windows\Temp`, `/tmp` user-owned), crash dumps, Windows Error Reporting |
| `cache` | Yes | OS thumbnail/icon caches, DirectX/NVIDIA/AMD/Mesa shader caches, Homebrew cache |
| `logs` | Yes | Safe OS/app/package-manager diagnostic logs (`WER/Temp`, `npm _logs`, `pip log`, `~/Library/Logs`) |
| `browsers` | With `--all` or `-c browsers` | Chrome, Edge, Brave, Chromium, and Firefox HTTP/code/GPU caches only |
| `dev` | With `--all` or `-c dev` | `pip`, `uv`, `npm _cacache`, `yarn`, `go-build`, `ruff`, `mypy`, Xcode `DerivedData` |
| `trash` | Only with `--include-trash` | OS Recycle Bin (Windows) / Trash (macOS & Linux) |

---

## Running Tests

```bash
python -m unittest discover -s tests -v
```

---

## Deploying to Your Own GitHub Repository

```bash
git init
git add .
git commit -m "Initial commit: cross-platform system cleaner"
git branch -M main
git remote add origin https://github.com/<your-username>/system-cleaner.git
git push -u origin main
```

## License

MIT License — see [LICENSE](LICENSE).
