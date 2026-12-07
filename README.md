# ClearSpace 🧹

**A zero-dependency, cross-platform CLI tool for safely cleaning temporary files and temporary logs.**

ClearSpace scans and removes unnecessary temporary files and diagnostic logs on **Windows, macOS, and Linux**, helping you reclaim disk space without touching important user data.

---

## ✨ Features

- **Zero Dependencies:** Built using Python's standard library. No third-party packages required.
- **Cross-Platform:** Supports Windows, macOS, and Linux.
- **Safe Cleaning:** Targets only temporary files and temporary diagnostic logs.
- **Dry Run Mode:** Preview files before deleting them.
- **Interactive Confirmation:** Asks for confirmation (`y/N`) before deleting files.
- **Selective Cleaning:** Clean temporary files or logs independently.
- **Age-Based Filtering:** Delete only files older than a specified number of days.
- **Exclusion Patterns:** Protect specific files using custom exclusion patterns.
- **JSON Output:** Generate structured output for automation and scripting.
- **Verbose Mode:** Identify the largest temporary files.

---

## 📂 What It Cleans

ClearSpace targets only temporary files (`temp`) and temporary diagnostic logs (`logs`).

| Category | Windows | macOS | Linux |
|---|---|---|---|
| **Temporary Files** | `%TEMP%`, `%TMP%`, `%LOCALAPPDATA%\Temp`, `C:\Windows\Temp`, `CrashDumps`, `WER\ReportArchive`, `WER\ReportQueue`, `SquirrelTemp` | User-owned files in `/private/tmp`, `/private/var/tmp`, `$TMPDIR` | User-owned files in `/tmp`, `/var/tmp` |
| **Temporary Logs** | `WER\Temp`, `npm-cache\_logs`, `pip\log` | `~/Library/Logs`, `~/.npm/_logs`, `~/Library/Caches/pip/log` | `~/.npm/_logs`, `~/.cache/pip/log`, `~/.local/share/xorg/*.old` |

### 🛡️ What ClearSpace Never Touches

ClearSpace is designed with safety as a priority.

- **Personal Files:** Desktop, Documents, Downloads, Pictures, and other personal folders.
- **Browser Data:** Cookies, saved logins, browsing history, bookmarks, and browser caches.
- **Developer/App Caches:** pip, npm, yarn, Go package caches, shader caches, and thumbnail caches.
- **Recycle Bin / Trash:** Never emptied automatically.
- **Protected System Folders:** Blocks sensitive locations such as `C:\Windows\System32`, `/etc`, `/usr`, and the home root.
- **Symbolic Links:** Skips symlinks and junctions.
- **Locked Files:** Skips files currently in use by running applications.

**Safety First:** ClearSpace previews discovered files and requests `y/N` confirmation before deletion by default. You can bypass confirmation using `--yes`.

---

## 🚀 Getting Started

### Requirements

- Python **3.9 or newer**.
- No third-party dependencies required.

### 1. Clone the Repository

```bash
git clone https://github.com/AKR-Anmol-Kumar-Rai/ClearSpace.git
cd ClearSpace
```

Alternatively, download the repository using **GitHub → Code → Download ZIP**.

### 2. Preview Temporary Files (Dry Run)

Always preview the files before performing cleanup.

**Windows (PowerShell / Command Prompt)**

```powershell
python run_cleaner.py --dry-run
```

Alternatively, double-click `clean.bat` in Windows Explorer to scan temporary files and follow the confirmation prompt.

**macOS & Linux**

```bash
python3 run_cleaner.py --dry-run
```

Alternatively, make the shell script executable:

```bash
chmod +x clean.sh
./clean.sh
```

### 3. Clean Temporary Files & Logs

**Basic cleanup (asks for confirmation):**

```bash
python run_cleaner.py
```

**Clean without confirmation:**

```bash
python run_cleaner.py --yes
```

**Clean only temporary files:**

```bash
python run_cleaner.py --categories temp
```

**Clean only temporary logs:**

```bash
python run_cleaner.py --categories logs
```

**Delete only files older than 7 days:**

```bash
python run_cleaner.py --min-age 7
```

**Exclude specific file patterns:**

```bash
python run_cleaner.py --exclude "*.lock" --exclude "keep_*"
```

**List available cleanup target folders:**

```bash
python run_cleaner.py --list-targets
```

**Show the largest temporary files:**

```bash
python run_cleaner.py --dry-run --verbose
```

**Generate JSON output for automation:**

```bash
python run_cleaner.py --dry-run --json
```

---

## ⚙️ Optional CLI Installation

You can optionally install ClearSpace as a CLI command:

```bash
pip install .
```

After installation, run:

```bash
system-cleaner --dry-run
```

---

## 🧪 Running Tests

Run the built-in unit tests using Python:

```bash
python -m unittest discover -s tests -v
```

---

## 📁 Project Structure

```text
ClearSpace/
│
├── run_cleaner.py
├── clean.bat
├── clean.sh
├── tests/
├── README.md
├── LICENSE
└── pyproject.toml
```

*Note: The structure above represents the expected project layout.*

---

## 🤝 Contributing

Contributions are welcome!

1. Fork this repository.
2. Create a new branch (`git checkout -b feature-name`).
3. Make your changes.
4. Commit your changes (`git commit -m "Add new feature"`).
5. Push to your branch.
6. Open a Pull Request.

---

## 📜 License

This project is licensed under the **MIT License**. See the [LICENSE](LICENSE) file for details.

---

## ⭐ Support

If you find ClearSpace useful, consider giving this repository a ⭐ on GitHub!

**Keep your system clean. Keep your space clear.**
