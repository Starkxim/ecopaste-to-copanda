# SPDX-License-Identifier: GPL-3.0-only
"""Exercise the wizard with a hidden Tk window and no real clipboard or filesystem."""

import time
import unittest
from types import SimpleNamespace
from unittest.mock import ANY, Mock, patch

try:
    import tkinter as tk

    import gui
except ImportError as exc:
    raise unittest.SkipTest("Tk is unavailable") from exc


class _MigrationError(Exception):
    pass


class WizardTests(unittest.TestCase):
    def setUp(self):
        try:
            self.window = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"No Tk display available ({exc})")
        self.window.withdraw()
        self.addCleanup(self.window.destroy)
        self.backend = SimpleNamespace(
            default_lang=Mock(return_value="zh"),
            detect_target=Mock(return_value="example"),
            run=Mock(return_value="Summary"),
            MigrationError=_MigrationError,
        )

    def make(self, lang=None):
        wizard = gui._Wizard(self.window, self.backend, "test.ecopastebak", lang)
        self.window.update()
        return wizard

    def wait(self, wizard):
        deadline = time.monotonic() + 5
        while wizard.busy and time.monotonic() < deadline:
            self.window.update()
            time.sleep(0.01)
        self.assertFalse(wizard.busy, "Timed out waiting for the worker")

    def test_language_switch_preserves_choices_and_requires_new_preview(self):
        ui = self.make()
        self.backend.default_lang.assert_called_once_with()
        self.assertEqual(ui.check["text"], "开始预检")
        self.assertEqual(ui.selection().kinds, {"text", "image", "files"})
        self.assertEqual(ui.selection().mode, "private")
        self.assertFalse(ui.selection().favorites_only)
        ui.boxes["files"].invoke()
        ui.only.invoke()
        ui.combo.current(1)
        ui.combo.event_generate("<<ComboboxSelected>>")
        ui.check.invoke()
        self.assertTrue(ui.language.instate(["disabled"]))
        self.assertTrue(ui.only.instate(["disabled"]))
        self.wait(ui)
        self.backend.run.assert_called_once_with(
            "test.ecopastebak",
            "example",
            "mask",
            apply=False,
            progress=ANY,
            lang="zh",
            kinds={"text", "image"},
            favorites_only=True,
        )
        self.assertTrue(ui.commit.instate(["!disabled"]))
        previous = ui.selection()
        ui.language.invoke()
        self.assertEqual(ui.selection(), previous._replace(lang="en"))
        self.assertEqual(ui.check["text"], "Preview")
        self.assertEqual(ui.combo.get(), "Hide list previews")
        self.assertTrue(ui.commit.instate(["disabled"]))
        ui.language.invoke()
        self.assertEqual(ui.selection(), previous)
        self.assertTrue(ui.commit.instate(["disabled"]))

    def test_empty_filter_cancel_confirm_and_finish(self):
        ui = self.make("en")
        self.backend.default_lang.assert_not_called()
        for widget in ui.boxes.values():
            widget.invoke()
        ui.only.invoke()
        self.assertTrue(ui.check.instate(["disabled"]))
        ui.start(False)
        self.backend.run.assert_not_called()
        ui.boxes["text"].invoke()
        ui.check.invoke()
        self.wait(ui)
        with patch.object(gui.messagebox, "askokcancel", side_effect=[False, True]) as confirm:
            ui.commit.invoke()
            self.assertEqual(self.backend.run.call_count, 1)
            self.assertIn("Text (favorites or pinned items only)", confirm.call_args.args[1])
            ui.commit.invoke()
        self.wait(ui)
        self.backend.run.assert_called_with(
            "test.ecopastebak",
            "example",
            "private",
            apply=True,
            progress=ANY,
            lang="en",
            kinds={"text"},
            favorites_only=True,
        )
        self.assertIn("Restart CoPanda", ui.text.get("1.0", "end"))
        self.assertTrue(ui.commit.instate(["disabled"]))

    def test_every_filter_change_invalidates_preview(self):
        ui = self.make("en")
        for widget in [ui.boxes["image"], ui.only]:
            ui.check.invoke()
            self.wait(ui)
            self.assertTrue(ui.commit.instate(["!disabled"]))
            widget.invoke()
            self.assertTrue(ui.commit.instate(["disabled"]))
        for index, mode in enumerate(("private", "mask", "normal", "skip")):
            ui.combo.current(index)
            ui.combo.event_generate("<<ComboboxSelected>>")
            self.assertEqual(ui.selection().mode, mode)
            self.assertTrue(ui.commit.instate(["disabled"]))
            ui.check.invoke()
            self.wait(ui)
        ui.target.set("different")
        self.assertTrue(ui.commit.instate(["disabled"]))

    def test_error_messages_hide_unexpected_exception_details(self):
        ui = self.make()
        self.backend.run.side_effect = [
            _MigrationError("Invalid folder"),
            RuntimeError("private data"),
        ]
        ui.check.invoke()
        self.wait(ui)
        self.assertIn("Invalid folder", ui.text.get("1.0", "end"))
        ui.check.invoke()
        self.wait(ui)
        content = ui.text.get("1.0", "end")
        self.assertIn("RuntimeError", content)
        self.assertNotIn("private data", content)
        self.assertTrue(ui.commit.instate(["disabled"]))
