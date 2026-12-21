# SPDX-License-Identifier: GPL-3.0-only
"""Synthetic end-to-end tests. All input, output and recovery files are temporary."""

import json
import sqlite3
import struct
import sys
import tempfile
import unittest
import zipfile
import zlib
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import migrate

# Only the columns, constraints and index operations exercised by the converter.
TARGET = """
PRAGMA user_version = 10;
CREATE TABLE store_passes(name TEXT PRIMARY KEY, done_at INTEGER);
INSERT INTO store_passes VALUES ('plain-text-alone-is-identity', 1);
CREATE TABLE items(
    id INTEGER PRIMARY KEY, uuid TEXT UNIQUE NOT NULL, kind TEXT, preview_text TEXT,
    app_source TEXT, label TEXT, created_at INTEGER, modified_at INTEGER,
    updated_at INTEGER, deleted_at INTEGER, paste_count INTEGER, pinned INTEGER,
    content_hash INTEGER, search_text TEXT, search_label TEXT, search_app TEXT,
    search_ocr TEXT, ocr_text TEXT, search_stems_en TEXT, search_stems_es TEXT,
    file_count INTEGER
);
CREATE TABLE item_formats(
    item_id INTEGER REFERENCES items(id) ON DELETE CASCADE, format TEXT,
    size_bytes INTEGER, inline_data BLOB, digest TEXT, PRIMARY KEY(item_id, format)
);
CREATE TABLE item_meta(
    item_id INTEGER REFERENCES items(id) ON DELETE CASCADE, key TEXT, value TEXT,
    PRIMARY KEY(item_id, key)
);
CREATE TABLE pending_work(
    item_id INTEGER REFERENCES items(id) ON DELETE CASCADE, job TEXT,
    PRIMARY KEY(item_id, job)
);
CREATE VIRTUAL TABLE items_fts USING fts5(
    search_text, content='items', content_rowid='id'
);
CREATE TRIGGER items_ai AFTER INSERT ON items BEGIN
    INSERT INTO items_fts(rowid,search_text) VALUES(new.id,new.search_text);
END;
CREATE TRIGGER items_ad AFTER DELETE ON items BEGIN
    INSERT INTO items_fts(items_fts,rowid,search_text)
      VALUES('delete',old.id,old.search_text);
END;
CREATE TRIGGER items_au AFTER UPDATE OF search_text ON items BEGIN
    INSERT INTO items_fts(items_fts,rowid,search_text)
      VALUES('delete',old.id,old.search_text);
    INSERT INTO items_fts(rowid,search_text) VALUES(new.id,new.search_text);
END;
INSERT INTO items(id,uuid,kind,preview_text,search_text) VALUES
    (1,'old','text','Original','original'),
    (2,'old-private','text','Ephemeral','ephemeral');
INSERT INTO item_formats VALUES(1,'CF_UNICODETEXT',4,X'41000000',NULL);
INSERT INTO item_meta VALUES(2,'private','123');
"""

SOURCE = """
CREATE TABLE clipboard_apps(id TEXT, name TEXT);
CREATE TABLE clipboard_groups(id TEXT, name TEXT, is_hidden INTEGER);
INSERT INTO clipboard_apps VALUES ('a','Sample App');
INSERT INTO clipboard_groups VALUES ('g','示例',0);
CREATE TABLE clipboard_items(
    id TEXT PRIMARY KEY, kind TEXT, sub_kind TEXT, content TEXT, search_text TEXT,
    is_sensitive INTEGER, is_favorite INTEGER, is_pinned INTEGER DEFAULT 0,
    use_count INTEGER DEFAULT 2, note TEXT, group_id TEXT, source_app_id TEXT DEFAULT 'a',
    created_at TEXT DEFAULT '2001-01-01T00:00:00Z',
    updated_at TEXT DEFAULT '2001-01-02T00:00:00Z'
);
"""


def pixel():
    """A single synthetic RGB pixel, encoded using only the standard library."""

    def chunk(kind, body):
        return (
            struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
        )

    header = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(b"\0\x40\x80\xff"))
        + chunk(b"IEND", b"")
    )


def write_export(path):
    png = pixel()
    name = migrate.digest(png) + ".png"
    missing = str(path.parent / "missing demo.txt")
    rows = [
        ("hello", "text", None, "你好 Panda", "你好 Panda", 0, 1, "备注", "g"),
        ("rich", "text", "html", "<b>你好 Panda</b>", "你好 Panda", 0, 0, None, None),
        ("limited", "text", None, "Synthetic secret", "Synthetic secret", 1, 0, None, None),
        ("pixel", "image", None, name, None, 0, 0, None, None),
        ("missing", "files", None, missing, None, 0, 0, None, None),
    ]
    manifest = {
        "appName": "EcoPaste",
        "formatVersion": 1,
        "platform": "windows",
        "encryption": "none",
        "itemCount": len(rows),
        "textCount": 3,
        "imageCount": 1,
        "filesCount": 1,
    }
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(SOURCE)
        db.executemany(
            """INSERT INTO clipboard_items
            (id,kind,sub_kind,content,search_text,is_sensitive,is_favorite,note,group_id)
            VALUES(?,?,?,?,?,?,?,?,?)""",
            rows,
        )
        db.commit()
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("manifest.json", json.dumps(manifest))
            archive.writestr("db/clipboard.db", db.serialize())
            archive.writestr(f"resources/clipboard-images/origin/{name[:2]}/{name}", png)


class MigrationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "测试 target"
        self.root.mkdir()
        self.source = Path(tmp.name) / "sample.ecopastebak"
        self.db = self.root / "history.db"
        self.config = self.root / "config.toml"
        self.recovery = self.root / "EcoPaste-Rollback"
        self.config.write_text('keeps-days = 0\nprivate-for = "seven-days"\n', encoding="utf8")
        with closing(sqlite3.connect(self.db)) as db:
            db.executescript(TARGET)
        write_export(self.source)

    def query(self, sql, database=None):
        with closing(sqlite3.connect(database or self.db)) as db:
            return db.execute(sql).fetchall()

    def test_dry_run_does_not_write(self):
        before = {p: p.read_bytes() for p in (self.source, self.db, self.config)}
        report = migrate.run(self.source, self.root)
        self.assertNotIn("Synthetic secret", report)
        self.assertEqual(before, {p: p.read_bytes() for p in before})
        self.assertFalse(self.recovery.exists())
        self.assertFalse((self.root / "blobs").exists())

    def test_merge_and_repeat(self):
        old = self.query("SELECT * FROM items ORDER BY id")
        old_formats = self.query("SELECT * FROM item_formats")
        before = migrate.now_ms()
        migrate.run(self.source, self.root, "private", apply=True)
        after = migrate.now_ms()
        self.assertEqual(old, self.query("SELECT * FROM items WHERE id <= 2 ORDER BY id"))
        self.assertEqual(old_formats, self.query("SELECT * FROM item_formats WHERE item_id <= 2"))
        self.assertEqual(self.query("SELECT count(*) FROM items"), [(7,)])
        self.assertEqual(
            self.query("""SELECT pinned,label,app_source FROM items
            WHERE uuid='eco-hello'"""),
            [(1, "[示例] · 备注", "Sample App")],
        )
        self.assertEqual(
            self.query("""SELECT count(*) FROM items_fts
            WHERE items_fts MATCH '你 AND 好'"""),
            [(2,)],
        )
        html = "public.html" if sys.platform == "darwin" else "HTML Format"
        self.assertIn(
            (html,),
            self.query("""SELECT format FROM item_formats
            JOIN items ON item_id=id WHERE uuid='eco-rich'"""),
        )
        self.assertEqual(
            self.query("""SELECT kind,preview_text FROM items
            WHERE uuid='eco-missing'"""),
            [("text", str(self.source.parent / "missing demo.txt"))],
        )
        key = migrate.digest(pixel())
        self.assertEqual((self.root / "blobs" / key[:2] / key[2:4] / key).read_bytes(), pixel())
        private_sql = """SELECT value FROM item_meta JOIN items ON item_id=id
            WHERE uuid='eco-limited' AND key='private'"""
        [(stamp,)] = self.query(private_sql)
        self.assertLessEqual(before, int(stamp))
        self.assertLessEqual(int(stamp), after)
        [backup] = self.recovery.iterdir()
        self.assertTrue((backup / "complete.txt").is_file())
        self.assertEqual(self.query("SELECT uuid FROM items", backup / "history.db"), [("old",)])
        migrate.run(self.source, self.root, "private", apply=True)
        self.assertEqual(self.query("SELECT count(*) FROM items"), [(7,)])
        self.assertEqual(self.query(private_sql), [(stamp,)])
        self.assertEqual(list(self.recovery.iterdir()), [backup])

    def test_skipped_private_can_be_added_later(self):
        migrate.run(self.source, self.root, "skip", apply=True)
        self.assertFalse(self.query("SELECT id FROM items WHERE uuid='eco-limited'"))
        migrate.run(self.source, self.root, "mask", apply=True)
        [(preview, search, fmt, data)] = (
            self.query("""SELECT preview_text,search_text,format,inline_data
            FROM items JOIN item_formats ON id=item_id
            WHERE uuid='eco-limited'""")
        )
        self.assertNotIn("secret", (preview + search).lower())
        if sys.platform == "darwin":
            self.assertEqual((fmt, data), ("public.utf8-plain-text", b"Synthetic secret"))
        else:
            self.assertEqual(
                (fmt, data), ("CF_UNICODETEXT", "Synthetic secret\0".encode("utf-16le"))
            )
        self.assertEqual(self.query("SELECT count(*) FROM items"), [(7,)])

    def test_retention_protects_old_records(self):
        self.config.write_text("keeps-days = 30\n", encoding="utf8")
        with self.assertRaises(migrate.MigrationError):
            migrate.run(self.source, self.root, apply=True)
        self.assertEqual(self.query("SELECT count(*) FROM items"), [(2,)])
        self.assertFalse(self.recovery.exists())

    def test_failure_before_commit_rolls_back_rows_and_new_blobs(self):
        insert = migrate.insert_and_verify
        original = self.query("SELECT * FROM items ORDER BY id")

        def interrupted(db, items, at):
            insert(db, items, at)
            if db.execute("PRAGMA database_list").fetchone()[2]:
                raise OSError("simulated write failure")

        with (
            patch.object(migrate, "insert_and_verify", interrupted),
            self.assertRaises(migrate.MigrationError) as error,
        ):
            migrate.run(self.source, self.root, apply=True)
        self.assertIsInstance(error.exception.__cause__, OSError)
        self.assertEqual(original, self.query("SELECT * FROM items ORDER BY id"))
        self.assertFalse(any(p.is_file() for p in (self.root / "blobs").rglob("*")))
        self.assertEqual(self.query("PRAGMA integrity_check"), [("ok",)])


if __name__ == "__main__":
    unittest.main()
