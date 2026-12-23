// SPDX-License-Identifier: GPL-3.0-only
use cp_core::item::{Item, SYNTHETIC_TEXT};
use cp_core::kind::Kind;
use cp_store::{Filter, Store, backup};
use std::path::PathBuf;

fn fixtures() -> [(PathBuf, &'static str); 2] {
    let root = PathBuf::from(std::env::var_os("ECOPASTE_FIXTURES").expect("fixture folder"));
    [
        (root.join("native"), "windows"),
        (root.join("mac-v2"), "macos"),
    ]
}

fn report(message: &str) {
    panic!("CoPanda rejected a fixture: {message}");
}

#[test]
fn repeated_import_into_empty_history_adds_nothing() -> Result<(), Box<dyn std::error::Error>> {
    for (folder, platform) in fixtures() {
        let all = folder.join("all.cpbackup");
        let info = backup::read(&all)?;
        assert_eq!(info.platform.as_deref(), Some(platform));
        let dir = tempfile::tempdir()?;
        let target = Store::open(&dir.path().join("history.db"))?;
        assert_eq!(target.count()?, 0);

        let first = backup::bring(&all, &target, 1_000, &report)?;
        // Even in an empty store, the rich and plain samples can merge.
        assert!(first.added > 0);
        assert_eq!(first.refused, 0);
        assert_eq!(first.added + first.already, info.items);
        assert_eq!(target.count()?, first.added);

        let again = backup::bring(&all, &target, 2_000, &report)?;
        assert_eq!(
            (again.added, again.refused, again.already),
            (0, 0, info.items)
        );
        assert_eq!(target.count()?, first.added);
    }
    Ok(())
}

#[test]
fn official_importer_reads_and_merges_cli_backups() -> Result<(), Box<dyn std::error::Error>> {
    for (folder, _) in fixtures() {
        check_import(folder)?;
    }
    Ok(())
}

fn check_import(fixtures: PathBuf) -> Result<(), Box<dyn std::error::Error>> {
    let all = fixtures.join("all.cpbackup");
    let pins = fixtures.join("pins.cpbackup");
    let info = backup::read(&all)?;
    assert_eq!(info.format, backup::FORMAT);
    assert_eq!(info.items, 4);
    assert!(info.schema > 0 && info.schema <= cp_store::SCHEMA_VERSION);
    assert_eq!(backup::read(&pins)?.items, 1);

    let dir = tempfile::tempdir()?;
    let target = Store::open(&dir.path().join("history.db"))?;
    let old = target.insert_item("original", &Item::plain("Keep me"), "Keep me", 1_000)?;
    // The rich and plain examples have the same text. Import the favorite first
    // so we can test its metadata independently of CoPanda's duplicate ordering.
    let favorite = backup::bring(&pins, &target, 2_000, &report)?;
    assert_eq!((favorite.added, favorite.refused), (1, 0));
    let first = backup::bring(&all, &target, 3_000, &report)?;
    assert_eq!(first.refused, 0);
    assert!(first.added > 0 && first.already > 0);
    assert_eq!(first.added + first.already, info.items);
    let count = target.count()?;
    assert_eq!(count, 2 + first.added);
    let again = backup::bring(&all, &target, 4_000, &report)?;
    assert_eq!(
        (again.added, again.refused, again.already),
        (0, 0, info.items)
    );
    assert_eq!(target.count()?, count);
    assert_eq!(
        target.payload_of(old, SYNTHETIC_TEXT)?.as_deref(),
        Some(&b"Keep me"[..])
    );
    assert!(!target.knows_name("eco-limited")?);

    let rows = target.list(&Filter::default(), 20, None)?.rows;
    let mut texts = rows.iter().filter(|row| row.preview == "你好 Panda");
    let text = texts.next().expect("favorite text");
    assert!(text.pinned && texts.next().is_none());
    assert_eq!(text.label.as_deref(), Some("[示例] · 备注"));
    assert!(
        rows.iter()
            .any(|row| row.preview.ends_with("missing demo.txt"))
    );
    let image = rows
        .iter()
        .find(|r| r.kind == Some(Kind::Image))
        .expect("picture");
    let (format, plain, expected) = match info.platform.as_deref() {
        Some("windows") => (
            "image/png",
            "CF_UNICODETEXT",
            "你好 Panda\0"
                .encode_utf16()
                .flat_map(u16::to_le_bytes)
                .collect::<Vec<_>>(),
        ),
        Some("macos") => (
            "public.png",
            "public.utf8-plain-text",
            "你好 Panda".as_bytes().to_vec(),
        ),
        other => panic!("unexpected backup platform: {other:?}"),
    };
    assert_eq!(target.payload_of(text.id, plain)?, Some(expected));
    let png = std::fs::read(fixtures.join("pixel.png"))?;
    assert_eq!(target.payload_of(image.id, format)?, Some(png));
    Ok(())
}
