# SPDX-License-Identifier: GPL-3.0-only
import contextlib
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path

import main
import migrate
from test_migrate import TARGET, write_export


class SelectionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "sample.ecopastebak"
        self.db = self.root / "history.db"
        (self.root / "config.toml").write_text("keeps-days=0\n", encoding="utf8")
        write_export(self.source)
        with contextlib.closing(sqlite3.connect(self.db)) as d:
            d.executescript(TARGET)

    def records(self):
        with contextlib.closing(sqlite3.connect(self.db)) as d:
            return {row[0] for row in d.execute("SELECT uuid FROM items WHERE uuid LIKE 'eco-%'")}

    def cli(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main.main([str(self.source), "--direct", "--target", str(self.root), *args])
        return rc, buf.getvalue()

    def test_progress_errors_and_reports(self):
        messages = []
        report = migrate.run(
            self.source, self.root, lang="en", progress=messages.append, kinds={"image"}
        )
        self.assertIn("Filtered out: 4", report)
        self.assertNotRegex("\n".join([*messages, report]), r"[\u4e00-\u9fff]")
        self.assertIn("副本验证通过", self.cli("--lang", "zh", "--kinds", "image")[1])
        self.assertEqual(self.cli("--lang", "en", "--kinds", "none", "--apply")[0], 1)
        self.assertEqual(self.records(), set())

    def test_selection_and_incremental_merge(self):
        args = ("--kinds", "text,files", "--favorites-only", "--lang", "en")
        self.assertEqual(self.cli(*args)[0], 0)
        self.assertEqual(self.records(), set())
        self.assertEqual(self.cli(*args, "--apply")[0], 0)
        self.assertEqual(self.records(), {"eco-hello"})
        self.assertEqual(self.cli("--kinds", "image,files", "--lang", "zh", "--apply")[0], 0)
        self.assertEqual(self.records(), {"eco-hello", "eco-missing", "eco-pixel"})
        self.assertIn("0 to add", self.cli("--lang", "en", "--kinds", "image,files")[1])
