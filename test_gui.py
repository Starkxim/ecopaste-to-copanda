# SPDX-License-Identifier: GPL-3.0-only
"""Exercise the wizard with a hidden Tk window and no real clipboard or filesystem."""

import time
import unittest
from pathlib import Path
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
            export_backup=Mock(return_value="Backup summary"),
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
        self.backend.detect_target.assert_not_called()
        ui.direct_button.invoke()
        self.backend.detect_target.assert_called_once_with()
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
        self.assertTrue(ui.backup_button.instate(["disabled"]))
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
        ui.direct_button.invoke()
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
        self.backend.export_backup.assert_not_called()
        self.assertTrue(ui.commit.instate(["disabled"]))

    def test_default_creates_backup_without_reading_copanda_folder(self):
        ui = self.make("en")
        self.assertFalse(ui.direct.get())
        self.assertEqual(ui.selection().target, "test.cpbackup")
        self.assertEqual(ui.selection().mode, "skip")
        self.assertEqual(ui.commit["text"], "Create backup…")
        self.assertIn("unencrypted", ui.reminder["text"])
        self.assertIn("Settings → Backup", ui.guide["text"])
        ui.start(True)
        self.backend.export_backup.assert_not_called()
        ui.only.invoke()
        ui.boxes["text"].invoke()
        ui.check.invoke()
        self.assertTrue(ui.direct_button.instate(["disabled"]))
        self.wait(ui)
        args = ("test.ecopastebak", "test.cpbackup", "skip")
        options = {
            "progress": ANY,
            "lang": "en",
            "kinds": {"image", "files"},
            "favorites_only": True,
        }
        self.backend.export_backup.assert_called_once_with(*args, apply=False, **options)
        with patch.object(gui.messagebox, "askokcancel", side_effect=[False, True]) as ask:
            ui.commit.invoke()
            self.assertEqual(self.backend.export_backup.call_count, 1)
            self.assertIn("test.cpbackup", ask.call_args.args[1])
            self.assertIn("existing private", ask.call_args.args[1])
            self.assertEqual(ask.call_args.kwargs["default"], gui.messagebox.CANCEL)
            ui.commit.invoke()
        self.wait(ui)
        self.backend.export_backup.assert_called_with(*args, apply=True, **options)
        report = ui.text.get("1.0", "end")
        self.assertEqual(ui.heading["text"], "Next, import the file in CoPanda")
        self.assertEqual(report.strip(), "Backup summary")
        self.assertTrue(ui.commit.instate(["disabled"]))
        self.backend.detect_target.assert_not_called()
        self.backend.run.assert_not_called()

    def test_backup_choices_and_explicit_exposure_warning(self):
        ui = self.make()
        self.assertEqual(ui.modes, ("skip", "normal"))
        self.assertIn("未加密", ui.reminder["text"])
        ui.check.invoke()
        self.wait(ui)
        ui.combo.current(1)
        ui.combo.event_generate("<<ComboboxSelected>>")
        self.assertIn("明文", ui.note["text"])
        self.assertTrue(ui.commit.instate(["disabled"]))
        ui.language.invoke()
        self.assertEqual(ui.selection().mode, "normal")
        self.assertIn("plain text", ui.note["text"])
        ui.language.invoke()
        ui.check.invoke()
        self.wait(ui)
        with patch.object(gui.messagebox, "askokcancel", return_value=False) as ask:
            ui.commit.invoke()
        self.assertIn("明文", ask.call_args.args[1])
        self.assertIn("普通记录", ask.call_args.args[1])
        self.assertEqual(self.backend.export_backup.call_count, 2)
        self.backend.run.assert_not_called()
        self.backend.detect_target.assert_not_called()

    def test_switching_methods_separates_paths_and_resets_policy(self):
        ui = self.make()
        ui.target.set("mine.cpbackup")
        ui.combo.current(1)
        ui.check.invoke()
        self.wait(ui)
        self.assertEqual(ui.checked.mode, "normal")
        ui.direct_button.invoke()
        self.assertEqual(ui.selection().target, "example")
        self.assertEqual(ui.target_field.get(), "example")
        self.assertEqual(ui.selection().mode, "private")
        self.assertTrue(ui.commit.instate(["disabled"]))
        ui.target.set("custom folder")
        ui.combo.current(2)
        ui.check.invoke()
        self.wait(ui)
        self.assertTrue(ui.checked.direct)
        ui.backup_button.invoke()
        self.assertEqual(ui.selection().mode, "skip")
        self.assertEqual(ui.target_field.get(), "mine.cpbackup")
        self.assertTrue(ui.commit.instate(["disabled"]))
        ui.direct_button.invoke()
        self.assertEqual(ui.target_field.get(), "custom folder")
        self.backend.detect_target.assert_called_once_with()

    def test_output_name_and_dialog(self):
        ui = self.make()
        ui.source.set("")
        self.assertFalse(ui.output.get())
        self.assertTrue(ui.check.instate(["disabled"]))
        ui.source.set('"目录/backup 1.2.ecopastebak"')
        self.assertEqual(ui.selection().target, str(Path("目录") / "backup 1.2.cpbackup"))
        ui.check.invoke()
        self.wait(ui)
        with (
            patch.object(gui.filedialog, "asksaveasfilename", return_value="new.cpbackup") as save,
            patch.object(gui.os.path, "lexists", return_value=False),
        ):
            ui.target_button.invoke()
        self.assertEqual(save.call_args.kwargs["defaultextension"], ".cpbackup")
        self.assertEqual(save.call_args.kwargs["initialfile"], "backup 1.2.cpbackup")
        self.assertEqual(ui.target.get(), "new.cpbackup")
        self.assertTrue(ui.commit.instate(["disabled"]))
        with (
            patch.object(gui.filedialog, "asksaveasfilename", return_value="existing.cpbackup"),
            patch.object(gui.os.path, "lexists", return_value=True),
            patch.object(gui.messagebox, "showerror") as show,
        ):
            ui.target_button.invoke()
        show.assert_called_once()
        self.assertEqual(ui.target.get(), "new.cpbackup")
        self.backend.detect_target.assert_not_called()

    def test_every_filter_change_invalidates_preview(self):
        ui = self.make("en")
        ui.direct_button.invoke()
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
        self.backend.export_backup.side_effect = [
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
