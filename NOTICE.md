# Copyright and third-party notices

EcoPaste to CoPanda  
Copyright © 2026 EcoPaste to CoPanda contributors

This independent community project is licensed under the GNU General Public License, version 3 only (SPDX `GPL-3.0-only`). See [LICENSE](LICENSE) for the full terms. The program is distributed without warranty.

## CoPanda

Portions adapted from [CoPanda v3.15.0](https://github.com/rgdevment/CopyPaste/tree/v3.15.0), commit `ceaf889858b215765a0f4c3a17a2a9428e3ea101`.  
Copyright © 2026 Mario Hidalgo García (rgdevment) and contributors.  
[GPL-3.0-only](https://github.com/rgdevment/CopyPaste/blob/v3.15.0/Cargo.toml#L9) · [Upstream license](https://github.com/rgdevment/CopyPaste/blob/v3.15.0/LICENSE)

On 2026-12-21, the following conventions and routines were adapted from Rust into Python for this importer.

- [clip_formats.py](clip_formats.py) implements the payload fingerprint, sampling, character folding and segmentation rules using Python libraries. It approximates stemming and classification. See upstream [item](https://github.com/rgdevment/CopyPaste/blob/v3.15.0/crates/cp-core/src/item.rs), [hash](https://github.com/rgdevment/CopyPaste/blob/v3.15.0/crates/cp-core/src/hash.rs), [search](https://github.com/rgdevment/CopyPaste/blob/v3.15.0/crates/cp-core/src/search.rs) and [Windows file lists](https://github.com/rgdevment/CopyPaste/blob/v3.15.0/crates/cp-win/src/drop.rs).
- [migrate.py](migrate.py) translates storage conventions into an additive SQLite import, with source IDs, in-memory rehearsal, partial file recovery and rollback snapshots specific to this tool. See [store](https://github.com/rgdevment/CopyPaste/blob/v3.15.0/crates/cp-store/src/store.rs), [private items](https://github.com/rgdevment/CopyPaste/blob/v3.15.0/crates/cp-store/src/store_private.rs) and [blobs](https://github.com/rgdevment/CopyPaste/blob/v3.15.0/crates/cp-store/src/blobs.rs).

On 2026-12-21 the importer added macOS native pasteboard types and file URLs based on [macOS content](https://github.com/rgdevment/CopyPaste/blob/v3.15.0/crates/cp-mac/src/content.rs), [capture](https://github.com/rgdevment/CopyPaste/blob/v3.15.0/crates/cp-mac/src/capture.rs) and [restore](https://github.com/rgdevment/CopyPaste/blob/v3.15.0/crates/cp-mac/src/restore.rs).

On 2026-12-22, [backup_schema.py](https://github.com/Starkxim/ecopaste-to-copanda/blob/v1.1.0/backup_schema.py) adapted the SQL definitions from [schema.rs](https://github.com/rgdevment/CopyPaste/blob/v3.15.0/crates/cp-store/src/schema.rs), [store_rehash.rs](https://github.com/rgdevment/CopyPaste/blob/v3.15.0/crates/cp-store/src/store_rehash.rs) and [backup.rs](https://github.com/rgdevment/CopyPaste/blob/v3.15.0/crates/cp-store/src/backup.rs) for a new standalone SQLite file. The Python writer builds format 1 from selected EcoPaste entries, with its own filtering, read-back checks and no-overwrite handling. The upstream Rust importer runs separately in CI and is not shipped with the app.

The GUI, command line and synthetic tests belong to this project. The upstream authors do not maintain this importer.

## EcoPaste

[EcoPaste v1.1.0](https://github.com/ayangweb/EcoPaste/tree/v1.1.0) by ayangweb and contributors is distributed under [Apache-2.0](https://github.com/ayangweb/EcoPaste/blob/v1.1.0/LICENSE). This importer reads the [backup format](https://github.com/ayangweb/EcoPaste/blob/v1.1.0/src-tauri/src/backup/mod.rs). It does not bundle EcoPaste code or assets.

## Dependencies

The importer also reads [EcoPaste 2.0 backup format 2](https://github.com/ayangweb/EcoPaste/blob/v2.0.0/internal/backup/payload.go). No EcoPaste program is bundled.

Source users install the following packages separately. Desktop archives include their own third-party notices in THIRD-PARTY.txt.

| Package | License |
| --- | --- |
| [Python](https://docs.python.org/3/license.html) | PSF License and bundled component notices |
| [blake3](https://pypi.org/project/blake3/1.0.12/) | CC0-1.0 OR Apache-2.0 |
| [xxhash](https://pypi.org/project/xxhash/4.1.0/) | BSD-2-Clause, including [xxHash](https://github.com/Cyan4973/xxHash/blob/v0.8.4/LICENSE) under its own BSD-2-Clause notice |
| [snowballstemmer](https://pypi.org/project/snowballstemmer/3.2.1/) | BSD-3-Clause |

Release packages use [PyInstaller's bootloader exception](https://pyinstaller.org/en/stable/license.html). See the [license inventory](https://github.com/Starkxim/ecopaste-to-copanda/tree/main/licenses) and [corresponding source and build scripts](https://github.com/Starkxim/ecopaste-to-copanda/releases). Each release provides the matching source archive with its binaries. Redistributors should review the native dependencies they ship, retain all applicable notices and supply the corresponding source under the GPL.

