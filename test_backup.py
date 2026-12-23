# SPDX-License-Identifier: GPL-3.0-only
"""Headless checks with synthetic EcoPaste archives in temporary folders."""

import io
import json
import sqlite3
import tempfile
import unittest
import zipfile
from contextlib import closing, redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import clip_formats
import main
import migrate
from test_mac import mac_export
from test_migrate import pixel, write_export


def change_fixture(path, sql):
    """Edit the in-memory database and keep the synthetic manifest in sync."""
    with zipfile.ZipFile(path) as archive:
        files = {entry: archive.read(entry) for entry in archive.namelist()}
    manifest = json.loads(files["manifest.json"])
    with closing(sqlite3.connect(":memory:")) as db:
        db.deserialize(files["db/clipboard.db"])
        db.executescript(sql)
        counts = dict(db.execute("SELECT kind,count(*) FROM clipboard_items GROUP BY kind"))
        for kind in ("text", "image", "files"):
            manifest[kind + "Count"] = counts.get(kind, 0)
        manifest["itemCount"] = sum(counts.values())
        files["db/clipboard.db"] = db.serialize()
    files["manifest.json"] = json.dumps(manifest).encode()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as out:
        for name, data in files.items():
            out.writestr(name, data)


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.source = self.folder / "测试 sample.ecopastebak"
        self.output = self.source.with_suffix(".cpbackup")
        write_export(self.source)
        for name in ("detect_target", "execute", "backup", "blob_put"):
            self.enterContext(patch.object(migrate, name, side_effect=AssertionError(name)))
        self.enterContext(patch.object(main, "default_lang", return_value="en"))

    def cli(self, *options):
        with redirect_stdout(io.StringIO()) as out:
            code = main.main([str(self.source), *options])
        self.assertEqual(code, 0, out.getvalue())
        return out.getvalue()

    def query(self, sql):
        with closing(sqlite3.connect(self.output.as_uri() + "?mode=ro", uri=True)) as db:
            return db.execute(sql).fetchall()

    def test_default_cli_never_opens_a_live_store(self):
        originals = {self.source: self.source.read_bytes()}
        for name in ("history.db", "config.toml"):
            path = self.folder / name
            path.write_bytes(b"untouched")
            originals[path] = path.read_bytes()
        connect = migrate.connect

        def staged_only(path, write=False):
            self.assertEqual(path.parent.parent, self.folder)
            self.assertTrue(path.parent.name.startswith(".ecopaste-"))
            return connect(path, write)

        with patch.object(migrate, "connect", side_effect=staged_only) as opened:
            preview = self.cli()
            opened.assert_not_called()
            self.assertFalse(self.output.exists())
            self.assertIn("No file created", preview)
            self.assertIn("Unencrypted", preview)
            self.assertIn("private", preview)
            created = self.cli("--lang", "zh", "--apply")
            self.assertIn("备份已创建", created)
            self.assertEqual(created.count("设置 → 备份 → 选择文件"), 1)
            self.assertIn(str(self.output), created)
        self.assertEqual(set(self.folder.iterdir()), set(originals) | {self.output})
        self.assertEqual({p: p.read_bytes() for p in originals}, originals)
        self.assertEqual(self.query("PRAGMA integrity_check"), [("ok",)])
        self.assertFalse(self.query("PRAGMA foreign_key_check"))
        self.assertEqual(self.query("SELECT count(*) FROM items"), [(4,)])

    def test_cli_requires_an_explicit_choice_for_direct_import(self):
        for options in (
            ("--target", str(self.folder)),
            ("--direct", "--output", str(self.output)),
            ("--sensitive", "private"),
            ("--sensitive", "mask"),
        ):
            with self.subTest(options=options), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as exit_code:
                    self.cli(*options, "--apply")
                self.assertEqual(exit_code.exception.code, 2)
        with patch.object(migrate, "run", return_value="ok") as direct:
            self.cli("--direct", "--target", str(self.folder))
            self.assertEqual(direct.call_args.args, (str(self.source), str(self.folder), "private"))
            self.assertFalse(direct.call_args.kwargs["apply"])
        self.assertEqual(list(self.folder.iterdir()), [self.source])

    def test_native_formats_and_manifest(self):
        for version, platform, system, plain, html, image in (
            (1, "win32", "windows", "CF_UNICODETEXT", "HTML Format", "image/png"),
            (2, "darwin", "macos", "public.utf8-plain-text", "public.html", "public.png"),
        ):
            host = SimpleNamespace(platform=platform)
            with (
                self.subTest(version=version),
                patch.object(clip_formats, "sys", host),
                patch.object(migrate, "sys", host),
            ):
                if version == 2:
                    mac_export(self.source, version)
                self.output = self.folder / f"v{version}.cpbackup"
                migrate.export_backup(self.source, self.output, apply=True, lang="en")
                note = dict(self.query("SELECT key,value FROM backup_note"))
                self.assertGreater(int(note.pop("written_at")), 0)
                self.assertEqual(
                    note, {"format": "1", "schema": "10", "items": "4", "platform": system}
                )
                self.assertEqual(self.query("PRAGMA user_version"), [(10,)])
                self.assertEqual(
                    {x for (x,) in self.query("SELECT DISTINCT format FROM item_formats")},
                    {plain, html, image},
                )
                self.assertEqual(
                    self.query("SELECT pinned,label FROM items WHERE uuid='eco-hello'"),
                    [(1, "[示例] · 备注")],
                )
                self.assertEqual(self.query("SELECT bytes FROM backup_blobs"), [(pixel(),)])

    def test_sensitive_and_hidden_items_leave_no_data_in_default_file(self):
        change_fixture(
            self.source,
            """
            UPDATE clipboard_groups SET is_hidden=1, name='Hidden group';
            UPDATE clipboard_items SET content='Hidden content', search_text='Hidden content'
                WHERE id='hello';
            UPDATE clipboard_items SET group_id='g' WHERE kind='image';
        """,
        )
        report = self.cli("--apply")
        self.assertIn("Skipped: 3", report)
        self.assertEqual(
            self.query("SELECT uuid FROM items ORDER BY uuid"), [("eco-missing",), ("eco-rich",)]
        )
        self.assertFalse(self.query("SELECT 1 FROM backup_blobs"))
        contents = self.output.read_bytes()
        for value in (
            "Hidden group",
            "Hidden content",
            "Synthetic secret",
            migrate.digest(pixel()),
        ):
            self.assertNotIn(value, report)
            self.assertNotIn(value.encode(), contents)
            self.assertNotIn(value.encode("utf-16le"), contents)
        self.assertNotIn(pixel(), contents)
        self.output = self.folder / "explicit.cpbackup"
        result = self.cli("--output", str(self.output), "--sensitive", "normal", "--apply")
        self.assertIn("Warning", result)
        self.assertNotIn("Synthetic secret", result)
        self.assertEqual(self.query("SELECT count(*) FROM items"), [(5,)])
        self.assertFalse(self.query("SELECT 1 FROM item_meta WHERE key='private'"))

    def test_all_sensitive_items_report_count_without_creating_a_backup(self):
        change_fixture(self.source, "UPDATE clipboard_items SET is_sensitive=1")
        for lang, skipped, no_file in (
            ("en", "Skipped 5 sensitive or hidden items", "No file created"),
            ("zh", "已跳过 5 条敏感或隐藏项", "未创建文件"),
        ):
            for options in ([], ["--apply"]):
                with self.subTest(lang=lang, options=options):
                    output = io.StringIO()
                    with redirect_stdout(output), redirect_stderr(output):
                        code = main.main([str(self.source), "--lang", lang, *options])
                    self.assertEqual(code, 1)
                    report = output.getvalue()
                    self.assertIn(skipped, report)
                    self.assertIn(no_file, report)
                    for content in ("Synthetic secret", "你好 Panda", "missing demo.txt"):
                        self.assertNotIn(content, report)
                    self.assertEqual(list(self.folder.iterdir()), [self.source])

    def test_selection_and_empty_selection(self):
        self.cli("--kinds", "text,image", "--favorites-only", "--apply")
        self.assertEqual(self.query("SELECT uuid,pinned FROM items"), [("eco-hello", 1)])
        self.assertFalse(self.query("SELECT 1 FROM backup_blobs"))
        empty = self.folder / "empty.cpbackup"
        with self.assertRaises(migrate.MigrationError):
            migrate.export_backup(
                self.source, empty, apply=True, kinds={"image"}, favorites_only=True
            )
        self.assertFalse(empty.exists())

    def test_identical_images_share_one_verified_attachment(self):
        change_fixture(
            self.source,
            """
            INSERT INTO clipboard_items(id,kind,content,is_sensitive,is_favorite)
            SELECT 'second',kind,content,0,0 FROM clipboard_items WHERE kind='image';
        """,
        )
        migrate.export_backup(self.source, kinds={"image"}, apply=True)
        key = migrate.digest(pixel())
        self.assertEqual(self.query("SELECT digest,bytes FROM backup_blobs"), [(key, pixel())])
        self.assertEqual(
            self.query("SELECT digest,inline_data,size_bytes FROM item_formats"),
            [(key, None, len(pixel()))] * 2,
        )

    def test_corrupt_attachment_fails_readback_without_publishing(self):
        write = migrate._write_package

        def corrupt(db, *args):
            note = write(db, *args)
            db.execute("UPDATE backup_blobs SET bytes=zeroblob(length(bytes))")
            db.commit()
            return note

        with (
            patch.object(migrate, "_write_package", side_effect=corrupt),
            self.assertRaisesRegex(migrate.MigrationError, "attachment"),
        ):
            migrate.export_backup(self.source, apply=True, lang="en")
        self.assertEqual(list(self.folder.iterdir()), [self.source])

    def test_interrupted_write_removes_staging_files(self):
        with (
            patch.object(migrate, "insert_and_verify", side_effect=sqlite3.OperationalError),
            self.assertRaises(migrate.MigrationError),
        ):
            migrate.export_backup(self.source, apply=True)
        self.assertEqual(list(self.folder.iterdir()), [self.source])

    def test_existing_file_after_preview_is_not_overwritten(self):
        migrate.export_backup(self.source)
        self.output.write_bytes(b"other application")
        for apply in (False, True):
            with self.assertRaises(migrate.MigrationError):
                migrate.export_backup(self.source, apply=apply)
            self.assertEqual(self.output.read_bytes(), b"other application")

    def test_rejects_non_backup_filename_and_live_database_name(self):
        for name in ["new.db", "history.db", "sample.ecopastebak", "clipboard"]:
            with self.subTest(name=name), self.assertRaises(migrate.MigrationError):
                migrate.export_backup(self.source, self.folder / name, apply=True)
        self.assertEqual(list(self.folder.iterdir()), [self.source])

    def test_another_creator_wins_even_during_final_verification(self):
        verify = migrate._verify_package

        def race(*args):
            verify(*args)
            self.output.write_bytes(b"winner")

        with (
            patch.object(migrate, "_verify_package", side_effect=race),
            self.assertRaises(migrate.MigrationError),
        ):
            migrate.export_backup(self.source, apply=True)
        self.assertEqual(self.output.read_bytes(), b"winner")
        self.assertEqual(set(self.folder.iterdir()), {self.source, self.output})
