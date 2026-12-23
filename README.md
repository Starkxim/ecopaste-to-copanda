# EcoPaste → CoPanda

**English** · [简体中文](README.zh-CN.md) · [Download v1.1.0](https://github.com/Starkxim/ecopaste-to-copanda/releases/tag/v1.1.0)

Convert an EcoPaste export into a **`.cpbackup` file**, then import it in [CoPanda](https://www.copanda.app/). By default, v1.1.0 creates the file locally on Windows or macOS without opening your CoPanda database. You can convert before installing CoPanda.

> **Privacy** — Your EcoPaste export and the resulting backup are both unencrypted. Keep them in a private local folder outside cloud sync. Use only your own trusted exports. Never post clipboard content, backups, personal paths or screenshots of real history to an issue, an AI service or a repository.

## Quick start

1. Export an **unencrypted** `.ecopastebak` from EcoPaste. Keep your original history until you have verified the import.
2. Open the converter, leave **Create a .cpbackup file** selected and choose your export. The output goes beside the export with the same base name. Use **Save as…** for a different name or folder. Existing files are never overwritten.
3. Choose text, images and file groups in any combination. All are selected by default. You can limit them to favorites or pins. Sensitive items and hidden groups are skipped by default.
4. Click **Preview**. Review counts and unavailable paths, then choose **Create backup…** and confirm. Preview again if you change the selection. Use the language button to override the system language.
5. Before importing, back up your existing CoPanda data and check capacity and retention. Choose **Forever** if you want to keep old history. For a complete copy including private items, quit CoPanda, copy its entire data folder separately, then reopen it.
6. In CoPanda go to **Settings → Backup → Choose a file…** and select the new `.cpbackup`. Check the import summary and a few items of each type. [CoPanda’s import guide](https://www.copanda.app/docs/backup-and-migration/)

**Before importing into an existing history**, note that CoPanda checks for duplicates by content. When a regular item matches an existing private item, [CoPanda can make the private item regular](https://github.com/rgdevment/CopyPaste/blob/v3.15.0/crates/cp-store/src/backup.rs#L480-L489). The converter cannot detect these matches in backup mode. Review the selected items in EcoPaste first if this matters to you.

## Three ways to run

### 1. Download the app

Choose the v1.1.0 ZIP for your computer. Extract it completely and open the app inside. Python is included. You can verify the download against the [SHA-256 checksums](https://github.com/Starkxim/ecopaste-to-copanda/releases/download/v1.1.0/SHA256SUMS.txt).

| Platform | Download | Open |
| --- | --- | --- |
| Windows x64 | [EcoPasteToCoPanda-Windows-x64.zip](https://github.com/Starkxim/ecopaste-to-copanda/releases/download/v1.1.0/EcoPasteToCoPanda-Windows-x64.zip) | `EcoPasteToCoPanda.exe` |
| Mac with Apple silicon | [EcoPasteToCoPanda-macOS-arm64.zip](https://github.com/Starkxim/ecopaste-to-copanda/releases/download/v1.1.0/EcoPasteToCoPanda-macOS-arm64.zip) | `EcoPasteToCoPanda.app` |
| Mac with Intel processor | [EcoPasteToCoPanda-macOS-x64.zip](https://github.com/Starkxim/ecopaste-to-copanda/releases/download/v1.1.0/EcoPasteToCoPanda-macOS-x64.zip) | `EcoPasteToCoPanda.app` |

The Windows build has no publisher certificate. The macOS apps use ad hoc signatures without Apple notarization. If the OS blocks a build, keep its security controls enabled. You can review and run the source below.

### 2. Run the Python source

Download and extract the [v1.1.0 source ZIP](https://github.com/Starkxim/ecopaste-to-copanda/releases/download/v1.1.0/EcoPasteToCoPanda-source.zip) or clone the `v1.1.0` tag. Install [Python 3.14](https://www.python.org/downloads/) with Tkinter and SQLite FTS5. Run the commands in the source folder. Installing dependencies uses the network.

**Windows · PowerShell**

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

**macOS · Terminal**

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
.venv/bin/python main.py
```

### 3. Use a local AI coding agent

[Full English prompt](AGENT.md) · [中文提示词](AGENT.zh-CN.md). Give this prompt to a trusted coding agent with a terminal on your computer.

```text
Clone https://github.com/Starkxim/ecopaste-to-copanda.git at tag v1.1.0 into a new folder and follow AGENT.md. Use only that release tag. Stop if it is unavailable. Ask which local export, output file, item types, favorites filter and sensitive policy I want. Keep my data local. Preview first and report only counts and warnings. Wait for my explicit approval before creating the .cpbackup. Leave the final import to me and do not access my CoPanda database.
```

## Command line

Use the virtual environment above. On macOS substitute `.venv/bin/python` for `.\.venv\Scripts\python.exe`. The first command previews the export. Run the second with `--apply` after review to create `sample.cpbackup`.

```powershell
.\.venv\Scripts\python.exe main.py "sample.ecopastebak" --lang en
.\.venv\Scripts\python.exe main.py "sample.ecopastebak" --lang en --apply
```

To choose another output and keep only favorite or pinned text and images, preview the following command. After review, repeat with `--apply`.

```powershell
.\.venv\Scripts\python.exe main.py "sample.ecopastebak" --output "selected.cpbackup" --kinds text,image --favorites-only --sensitive skip --lang en
```

Omit the filters to include all types (`text,image,files`). See `main.py --lang en --help` for all options.

## What transfers

| Item | How it transfers |
| --- | --- |
| Text | Native plain text with HTML or RTF when present. Empty rich content falls back to plain text. |
| Images | Original PNGs are verified and saved. CoPanda generates previews. |
| Files and folders | Exports contain paths only. Available files remain pasteable. If any are unavailable, all paths are also saved as text. If none are available, only text remains. Verify that paths still refer to the same files on another device. |
| Metadata | Creation and update times, known source apps, group names and notes as labels. Favorites and pins become pins except in private mode for sensitive items. Paste count is estimated from use count minus one. Classification and search may differ. |
| CoPanda import | CoPanda adds items alongside existing history. Matching content can collapse into a single item even when the source IDs or labels differ. The preview counts items for the file. CoPanda reports the actual number added, already present or refused. |

Convert on the destination computer when possible. Clipboard formats depend on the operating system. Paths that work on one computer may be missing or point to different files on another. Thumbnail and image search processing can take time.

### Sensitive items and hidden groups

[CoPanda excludes private items from its backups](https://github.com/rgdevment/CopyPaste/issues/386#issuecomment-7967870376), so **a `.cpbackup` cannot preserve private status**. By default the converter skips items marked sensitive in EcoPaste and items in hidden groups. It reports how many it skipped. If it skips the entire selection, it reports the count and creates no file. Choosing **Import as regular items** (`normal`) explicitly includes those items as visible, searchable plain text.

The tool uses EcoPaste’s flags. Unmarked items may also contain secrets. Neither app’s cleanup policy erases exported files.

| Policy | Available in | Behavior |
| --- | --- | --- |
| `skip` | **Backup default**, also direct | Exclude sensitive records and items in hidden groups. |
| `normal` | Both | Include as regular, visible and searchable items. Only choose this if you accept plaintext exposure. |
| `private` | **Direct default** | Start CoPanda’s private retention period at import. Items stay unpinned and can be visible in plain text. Private retention provides no encryption. |
| `mask` | Direct only | Hide list previews for text. Paste, details, databases and backups can expose the original text. |

## Advanced option — direct database write

Use this only if you need the original v1.0 behavior. It modifies the active database. **Existing scripts must add `--direct` to write to CoPanda.** The `--target` directory option requires `--direct`. Use `--output` only in backup mode.

1. Start CoPanda once, check retention, private expiry and capacity, then quit from the system tray or menu bar. Back up the entire data folder separately.
2. Select **Direct write (advanced)** in the wizard or pass `--direct`. Check the detected folder or choose the one containing `history.db` and `config.toml`.
3. Preview and confirm the merge. Restart CoPanda and verify the imported items. With the CLI, replace the example folder and add `--apply` only after reviewing the preview.

```powershell
.\.venv\Scripts\python.exe main.py "sample.ecopastebak" --direct --target "CoPanda" --sensitive private --lang en
```

Direct mode skips previously imported EcoPaste IDs. Different IDs can preserve identical text. It does not sync later edits. Fully purged records can return if imported again.

### Direct mode recovery

The tool checks retention and capacity, rehearses on an in-memory copy and creates a recovery snapshot before adding items. It checks rows, foreign keys and the full-text index before committing the SQLite transaction.

**Restoring a snapshot discards later changes and excludes pre-existing private items.** Use your separate full backup if you need those items.

1. Quit CoPanda. Copy the entire current data folder elsewhere. Locate the correct `EcoPaste-Rollback/<timestamp-suffix>/` inside it. Use only a snapshot with `complete.txt`.
2. Move the current top-level `history.db`, `history.db-wal`, `history.db-shm`, `history.db-journal`, `blobs` and `thumbs` to separate storage if present. Leave the configuration and rollback folder intact.
3. Copy `history.db` and `blobs`, if present, from the **same snapshot** into the active data folder. Restart CoPanda and verify the history.

## Compatibility and tests

- Unencrypted EcoPaste backup formats 1 and 2, targeting CoPanda 3.15.0, backup format 1 and SQLite schema 10. Direct mode rejects other schema versions. Never edit version numbers to force compatibility.
- Compatibility tests use CoPanda’s own importer to import the same synthetic backup twice, both into an empty history and into an existing one. Each second import must add zero items and refuse none. A separate test checks the skipped count and absence of an output file when all selected items are sensitive.
- The original direct migration used real EcoPaste 1.1.0 data on Windows 11 x64. macOS support remains experimental, with synthetic data only on Apple silicon and Intel.
- Allow memory for conversion and disk space for attachments and backups. The maximum source database size is 1 GiB and each clipboard format is limited to 64 MiB. See [BUILD.md](BUILD.md) for testing and packaging.

## Credits and license

Thanks to [EcoPaste](https://github.com/ayangweb/EcoPaste) and [CoPanda](https://github.com/rgdevment/CopyPaste). This independent project adapts parts of CoPanda’s storage and format logic. [GPL-3.0-only](LICENSE), without warranty. See [credits and changes](NOTICE.md).
