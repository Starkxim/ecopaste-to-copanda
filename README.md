# EcoPaste → CoPanda

**English** · [简体中文](README.zh-CN.md) · [Latest release](https://github.com/Starkxim/ecopaste-to-copanda/releases/latest)

Merge selected EcoPaste history into [CoPanda](https://www.copanda.app/) on Windows or macOS. Preview the changes first. The bilingual wizard and command line run locally and keep your existing history.

> **Independent community tool.** It writes directly to CoPanda’s database. Use only your own trusted exports and a trusted copy of the tool. Never upload clipboard exports, databases, personal paths or screenshots of real history to an issue, an AI service or a repository. Use synthetic examples for support.

## Before you start

1. Export an **unencrypted** `.ecopastebak` in EcoPaste. Keep the original data safe.
2. Open CoPanda once. Check its data folder, private retention period and storage limit. Choose **Forever** for history so older entries survive. Quit CoPanda from the system tray or menu bar.
3. Make a separate copy of the entire CoPanda folder while the app is closed. **Automatic recovery copies exclude existing private items.** Protect all copies as sensitive data.

## Three ways to run

### 1. Download the app

Choose a ZIP from [Releases](https://github.com/Starkxim/ecopaste-to-copanda/releases/latest), extract it completely and open the app inside. No separate Python installation is required.

| Platform | Download | Open |
| --- | --- | --- |
| Windows x64 | [Portable ZIP](https://github.com/Starkxim/ecopaste-to-copanda/releases/latest/download/EcoPasteToCoPanda-Windows-x64.zip) | `EcoPasteToCoPanda.exe` |
| Mac with Apple silicon | [arm64 ZIP](https://github.com/Starkxim/ecopaste-to-copanda/releases/latest/download/EcoPasteToCoPanda-macOS-arm64.zip) | `EcoPasteToCoPanda.app` |
| Mac with Intel processor | [x64 ZIP](https://github.com/Starkxim/ecopaste-to-copanda/releases/latest/download/EcoPasteToCoPanda-macOS-x64.zip) | `EcoPasteToCoPanda.app` |

The macOS apps use local ad hoc signatures and have no Apple notarization. If the OS blocks a build, keep its security controls enabled. You can review and run the source below.

### 2. Run the Python source

Download and extract this repository via **Code → Download ZIP**, or clone it. Install [Python 3.14](https://www.python.org/downloads/) with Tkinter and SQLite FTS5. Run the commands in the source folder. Installing dependencies uses the network.

**Windows · PowerShell**

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

**macOS · Terminal**

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

### 3. Use a local AI coding agent

[Agent guide in English](AGENT.md) · [中文指南](AGENT.zh-CN.md). Give a trusted agent with local file access this prompt. Keep all clipboard content out of the conversation.

> Clone https://github.com/Starkxim/ecopaste-to-copanda and follow AGENT.md. Ask me which local export, destination, item types, favorites filter and sensitive policy to use. Keep the data on my device. Preview first, report only aggregate counts and warnings, then wait for my explicit confirmation before writing.

## Preview and merge

1. The wizard follows your system language. Use the language button to switch. Select the backup and verify the CoPanda folder containing `history.db` and `config.toml`.
2. Select any combination of **Text**, **Images** and **File groups**. All are selected by default. **Only favorites or pins** narrows that selection. Choose how to handle sensitive items.
3. Click **Preview**. Review counts, skipped items, available paths and retention. Changing options requires another preview.
4. Click **Migrate to CoPanda…** and confirm. Restart CoPanda and check examples of each type. Thumbnails and image text indexing can take time. Repeat locally on each computer.

### Command line

Use the virtual environment above. Replace the example paths. The first command previews a selection. Run the second only after review. On macOS replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`.

```powershell
.\.venv\Scripts\python.exe main.py "sample.ecopastebak" --target "CoPanda" --kinds text,image --favorites-only --sensitive private --lang en
.\.venv\Scripts\python.exe main.py "sample.ecopastebak" --target "CoPanda" --kinds text,image --favorites-only --sensitive private --lang en --apply
```

Omit `--target` to auto-detect the folder. Omit both filters for all types (`text,image,files`). See `main.py --lang en --help` for options.

## What transfers

| Item | How it transfers |
| --- | --- |
| Text | Native plain text with HTML or RTF when present. Empty rich content falls back to plain text. |
| Images | Original PNGs are verified and saved. CoPanda generates previews. |
| Files and folders | Exports contain paths only. Available files remain pasteable. If any are unavailable, all paths are also saved as text. If none are available, only text remains. Verify that paths still refer to the same files on another device. |
| Metadata | Creation and update times, known source apps, group names and notes as labels. Favorites and pins become pins except in private mode for sensitive items. Paste count is estimated from use count minus one. Classification and search may differ. |
| Repeat imports | Existing EcoPaste IDs are skipped. Different IDs can preserve identical text. Edits to previously imported items do not sync. Fully purged records can return if imported again. |

### Sensitive items and hidden groups

| Policy | Behavior |
| --- | --- |
| `private` (default) | CoPanda’s private retention period starts at import. Items stay unpinned and can be visible in plain text. **Private retention provides no encryption.** |
| `skip` | Leave these items out of the destination. |
| `mask` | Text only. Hides list previews. Paste, details, databases and backups can expose the original text. |
| `normal` | Import as ordinary, visible, searchable items. |

CoPanda’s cleanup settings do not affect the original export.

## Compatibility and tests

| Environment | Coverage |
| --- | --- |
| Windows 11 x64 | Real migration with EcoPaste 1.1.0, export format 1. |
| macOS on Apple silicon and Intel | EcoPaste 1.x and 2.0, export formats 1 and 2. Coverage is limited to synthetic data and native build tests. |
| CoPanda | 3.15.0, SQLite schema 10. Other schema versions are rejected. Never edit the version to force an import. |

Allow memory for the in-memory rehearsal and disk space for attachments and backups. The maximum source database size is 1 GiB and each clipboard format is limited to 64 MiB. See [BUILD.md](BUILD.md) for testing and packaging.

## Recovery

The tool checks retention and capacity, rehearses on an in-memory copy and creates a recovery snapshot before adding items. It checks rows, foreign keys and the full-text index before committing the SQLite transaction.

**Restoring a snapshot discards later changes and excludes pre-existing private items.** Use your separate full backup if you need those items.

1. Quit CoPanda. Copy the entire current data folder elsewhere. Locate the correct `EcoPaste-Rollback/<timestamp-suffix>/` inside it. Use only a snapshot with `complete.txt`.
2. Move the current top-level `history.db`, `history.db-wal`, `history.db-shm`, `history.db-journal`, `blobs` and `thumbs` to separate storage if present. Leave the configuration and rollback folder intact.
3. Copy `history.db` and `blobs`, if present, from the **same snapshot** into the active data folder. Restart CoPanda and verify the history.

## Credits and license

Thanks to [EcoPaste](https://github.com/ayangweb/EcoPaste) and [CoPanda](https://github.com/rgdevment/CopyPaste). This independent project adapts parts of CoPanda’s storage and format logic. [GPL-3.0-only](LICENSE), without warranty. See [credits and changes](NOTICE.md).

