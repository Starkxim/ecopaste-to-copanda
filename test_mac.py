# SPDX-License-Identifier: GPL-3.0-only
"""Synthetic checks for CoPanda's macOS storage formats, without a pasteboard."""

import json
import sqlite3
import tempfile
import unittest
import zipfile
from collections import Counter
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from xxhash import xxh3_64_intdigest

import clip_formats
import migrate
from test_migrate import TARGET, pixel, write_export


def signed_hash(data):
    value = xxh3_64_intdigest(data)
    return value if value < (1 << 63) else value - (1 << 64)


def mac_export(path, version):
    """Adapt the shared synthetic archive to the two published macOS layouts."""
    write_export(path)
    with zipfile.ZipFile(path) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    manifest = json.loads(files["manifest.json"])
    manifest["formatVersion"] = version
    if version == 1:
        manifest.update(platform="macos", appVersion="1.1.0")
    else:
        manifest.pop("platform", None)
        manifest["appVersion"] = "2.0.0"
        with closing(sqlite3.connect(":memory:")) as db:
            db.deserialize(files["db/clipboard.db"])
            db.executescript("""
                PRAGMA user_version=2;
                ALTER TABLE clipboard_groups DROP COLUMN is_hidden;
                UPDATE clipboard_items SET created_at='2001-01-01T00:00:00.123456789Z';
            """)
            files["db/clipboard.db"] = db.serialize()
    files["manifest.json"] = json.dumps(manifest).encode()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as out:
        for name, data in files.items():
            out.writestr(name, data)


def render(kind, value, sub=None, plain=None):
    row = {
        "id": "demo",
        "kind": kind,
        "sub_kind": sub,
        "content": value,
        "search_text": plain,
        "group_name": None,
        "group_hidden": 0,
        "note": None,
        "is_favorite": 0,
        "is_pinned": 0,
        "is_sensitive": 0,
        "app_name": None,
        "created_at": "2001-01-01T00:00:00Z",
        "updated_at": "2001-01-02T00:00:00Z",
        "use_count": 1,
    }
    return clip_formats.render(row, None, "private", Counter())


class MacFormatTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(clip_formats, "sys", SimpleNamespace(platform="darwin")))

    def test_mac_backups_and_native_formats(self):
        for version in (1, 2):
            with self.subTest(version=version), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                source = root / "sample.ecopastebak"
                mac_export(source, version)
                (root / "config.toml").write_text("keeps-days = 0\n", encoding="utf8")
                target = root / "history.db"
                with closing(sqlite3.connect(target)) as db:
                    db.executescript(TARGET)
                migrate.run(source, root, "private", apply=True)
                with closing(sqlite3.connect(target)) as db:
                    formats = {
                        (uuid, name): data
                        for uuid, name, data in db.execute("""
                            SELECT uuid,format,inline_data FROM items
                            JOIN item_formats ON id=item_id WHERE uuid LIKE 'eco-%'
                        """)
                    }
                    self.assertEqual(
                        formats["eco-hello", "public.utf8-plain-text"], "你好 Panda".encode()
                    )
                    self.assertEqual(
                        formats["eco-rich", "public.html"], "<b>你好 Panda</b>".encode()
                    )
                    self.assertEqual(
                        {name for _, name in formats},
                        {"public.html", "public.png", "public.utf8-plain-text"},
                    )
                    key = migrate.digest(pixel())
                    self.assertEqual(
                        db.execute(
                            "SELECT digest FROM item_formats WHERE format='public.png'"
                        ).fetchone(),
                        (key,),
                    )
                    self.assertEqual(
                        (root / "blobs" / key[:2] / key[2:4] / key).read_bytes(), pixel()
                    )
                    [(image_hash,)] = db.execute(
                        "SELECT content_hash FROM items WHERE uuid='eco-pixel'"
                    )
                    self.assertEqual(image_hash, signed_hash(b"public.png\0" + pixel() + b"\0"))
                    if version == 2:
                        [(created,)] = db.execute(
                            "SELECT created_at FROM items WHERE uuid='eco-hello'"
                        )
                        self.assertEqual(created, 978307200123)

    def test_text_identity_and_rich_payloads(self):
        plain = "你好 🐼"
        expected = signed_hash(b"public.utf8-plain-text\0" + plain.encode() + b"\0")
        html = "<b>你好 🐼</b>"
        rtf = r"{\rtf1\ansi demo}"
        for sub, content in [
            (None, plain),
            ("html", "Version:1.0\r\n" + html + "\0"),
            ("rtf", rtf + "\0"),
        ]:
            with self.subTest(sub=sub):
                fields, formats, _, _ = render("text", content, sub, plain)
                self.assertEqual(fields["content_hash"], expected)
                self.assertEqual(formats["public.utf8-plain-text"], plain.encode())
                if sub:
                    self.assertEqual(
                        formats["public." + sub], (html if sub == "html" else rtf).encode()
                    )

    def test_multiple_file_urls_and_partial_recovery(self):
        # Stub all filesystem checks so the same fixture runs on Windows and macOS.
        file = "/tmp/demo #1%.txt"
        folder = "/tmp/中文"
        paths = f"{file}\n{folder}\n/tmp/unavailable"
        urls = b"file:///tmp/demo%20%231%25.txt\nfile:///tmp/%E4%B8%AD%E6%96%87/"
        with (
            patch("clip_formats.os.path.isfile", side_effect=lambda p: p == file),
            patch("clip_formats.os.path.isdir", side_effect=lambda p: p == folder),
        ):
            fields, formats, _, jobs = render("files", paths)
            self.assertEqual(fields["file_count"], 2)
            self.assertEqual(fields["kind"], "file")
            self.assertEqual(formats["public.file-url"], urls)
            self.assertEqual(formats["public.utf8-plain-text"], paths.encode())
            self.assertEqual(jobs, [])
            material = (
                b"public.file-url\0" + urls + b"\0public.utf8-plain-text\0" + paths.encode() + b"\0"
            )
            self.assertEqual(fields["content_hash"], signed_hash(material))
            fields, formats, _, jobs = render("files", folder)
            self.assertEqual(fields["kind"], "folder")
            self.assertEqual(set(formats), {"public.file-url"})
            self.assertEqual(jobs, ["folder"])

    def test_foreign_paths_are_text_only(self):
        for path in (
            r"C:\sample\example.txt",
            "//server/sample",
            "relative/example",
            "/net/test/file",
        ):
            with self.subTest(path=path), patch("clip_formats.os.path.isfile") as probe:
                fields, formats, _, _ = render("files", path)
                probe.assert_not_called()
                self.assertEqual(fields["kind"], "text")
                self.assertEqual(formats, {"public.utf8-plain-text": path.encode()})


if __name__ == "__main__":
    unittest.main()
