# SPDX-License-Identifier: GPL-3.0-only
"""Local, bilingual EcoPaste to CoPanda migration wizard."""

import os
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, font, messagebox, ttk
from typing import NamedTuple

_BACKUP_MODES = ("skip", "normal")
_DIRECT_MODES = ("private", "mask", "normal", "skip")
_KINDS = ("text", "image", "files")
_MAC = sys.platform == "darwin"
_COLORS = {
    "background": "#f1f5f8",
    "card": "#ffffff",
    "ink": "#132e40",
    "dim": "#455f72",
    "accent": "#00685f",
    "error": "#ad3434",
}

# Keep both translations together. Stable keys, not localized captions, drive the backend.
_WORDS = {
    "title": ("剪贴板迁移助手", "Clipboard migration"),
    "language": ("English", "简体中文"),
    "about": ("关于与许可证", "About & license"),
    "license": (
        (
            "EcoPaste → CoPanda 1.1.0 · 独立社区迁移工具\n"
            "Copyright © 2026 EcoPaste to CoPanda contributors\n"
            "部分逻辑改编自 CoPanda v3.15.0\n"
            "Copyright © 2026 Mario Hidalgo García (rgdevment) and contributors\n\n"
            "可按 GNU GPL 第 3 版的条款使用、修改及再分发。本程序不提供任何担保。\n"
            "完整条款见随附的 LICENSE 文件，来源及改动见 NOTICE.md。\n"
            "https://github.com/Starkxim/ecopaste-to-copanda"
        ),
        (
            "EcoPaste → CoPanda 1.1.0 · Independent community tool\n"
            "Copyright © 2026 EcoPaste to CoPanda contributors\n"
            "Portions adapted from CoPanda v3.15.0\n"
            "Copyright © 2026 Mario Hidalgo García (rgdevment) and contributors\n\n"
            "You may use, change and redistribute this program under GNU GPL version 3 only. "
            "This program comes without warranty.\n"
            "See LICENSE for the full terms and NOTICE.md for credits and changes.\n"
            "https://github.com/Starkxim/ecopaste-to-copanda"
        ),
    ),
    "backup_guide": (
        "在本机转换，生成后到 CoPanda 的「设置 → 备份 → 选择文件…」导入。",
        "Convert locally, then import in CoPanda via Settings → Backup → Choose a file…",
    ),
    "guide": (
        "全程在本机处理。先将 CoPanda 的历史保留期限设为永久，再从{place}退出 CoPanda。",
        (
            "Everything stays on this device. Set CoPanda history to Forever, then quit "
            "CoPanda from the {place}."
        ),
    ),
    "tray": ("系统托盘", "system tray"),
    "menu": ("菜单栏", "menu bar"),
    "method": ("迁移方式", "Method"),
    "backup": ("生成 .cpbackup 文件", "Create a .cpbackup file"),
    "direct": ("直接写入数据库（高级）", "Direct write (advanced)"),
    "source": ("EcoPaste 备份", "EcoPaste backup"),
    "output": ("保存到", "Save to"),
    "target": ("CoPanda 目录", "CoPanda folder"),
    "pick_file": ("选择文件…", "Choose file…"),
    "pick_dir": ("选择目录…", "Choose folder…"),
    "pick_output": ("另存为…", "Save as…"),
    "output_title": ("选择 CoPanda 备份保存位置", "Save a CoPanda backup"),
    "backup_type": ("CoPanda 备份", "CoPanda backup"),
    "exists": ("文件已存在", "File already exists"),
    "no_overwrite": (
        "为了保留原文件，请换一个文件名或保存位置。",
        "Choose another name or location to keep the existing file intact.",
    ),
    "file_title": ("选择未加密的 EcoPaste 备份", "Choose an unencrypted EcoPaste backup"),
    "dir_title": (
        "选择含 history.db 的 CoPanda 数据目录",
        "Choose the CoPanda folder containing history.db",
    ),
    "include": ("迁移内容", "Include"),
    "text": ("文本", "Text"),
    "image": ("图片", "Images"),
    "files": ("文件组", "File groups"),
    "favorites": ("仅收藏或置顶", "Only favorites or pins"),
    "sensitive": ("敏感项与隐藏组", "Sensitive items"),
    "private": ("按私密记录导入", "Import as private"),
    "mask": ("遮住列表预览", "Hide list previews"),
    "normal": ("按普通记录导入", "Import as regular items"),
    "skip": ("跳过敏感项与隐藏组", "Skip these items"),
    "private_hint": (
        "按 CoPanda 的私密时限保留。列表可能显示明文，预检会列出保留期。",
        (
            "Includes hidden groups. Previews may show plain text. Check the private retention "
            "period in the preview below."
        ),
    ),
    "mask_hint": (
        "仅适用于文本。遮住预览后仍可粘贴，详情、数据库和备份中仍有明文。",
        (
            "Text only, including hidden groups. You can still paste the text. Details, the "
            "database and backups may show it."
        ),
    ),
    "normal_hint": (
        "敏感项和隐藏组的内容可直接预览、搜索和粘贴。",
        "Sensitive items and hidden groups will be visible, searchable and available to paste.",
    ),
    "skip_hint": (
        "敏感项和隐藏组仅保留在 EcoPaste 原备份中。",
        "Sensitive items and hidden groups stay in the EcoPaste backup only.",
    ),
    "expose": (
        "敏感项和隐藏组会以明文写入，导入后按普通记录保留，可搜索和预览。",
        "Sensitive and hidden clips will be stored in plain text and imported as searchable, regular items.",
    ),
    "copy": ("可选中文字复制", "Select text to copy"),
    "backup_reminder": (
        "生成的备份文件未加密，请妥善保管。",
        "The backup is unencrypted. Keep it private.",
    ),
    "reminder": (
        "自动备份 CoPanda 已有的非私密记录。仅可粘贴路径仍有效的文件。",
        "The rollback backup covers existing non-private items. Only available files can be pasted.",
    ),
    "check": ("开始预检", "Preview"),
    "apply": ("迁移到 CoPanda…", "Migrate to CoPanda…"),
    "create": ("生成备份…", "Create backup…"),
    "ready": ("等待预检", "Ready to preview"),
    "backup_help": (
        (
            "选择未加密的 .ecopastebak 文件，核对保存位置和迁移范围，然后点击「开始预检」。"
            "\n生成备份无需安装 CoPanda，不会写入现有历史，也不会覆盖已有文件。"
            "\n文件组只保存路径，不包含文件本身。\n\n"
            "导入前请完整备份 CoPanda 并检查历史保留期。导入相同内容时，"
            "CoPanda 可能将已有的私密记录转为普通记录。"
        ),
        (
            "Choose an unencrypted .ecopastebak file, check the destination and select Preview. "
            "You can create a backup without installing CoPanda. Existing files stay untouched. "
            "File groups include paths only.\n\n"
            "Before importing, make a full copy of your CoPanda data and check retention. "
            "Importing a matching clip can turn an existing private item into a regular one."
        ),
    ),
    "help": (
        (
            "选择未加密的 .ecopastebak 文件，并核对包含 history.db 的数据目录。"
            "\n预检会统计所选范围内的记录。确认迁移后才会写入 CoPanda。"
            "\n\n如果一组文件全部失效，只保留路径文字。部分失效时仍可粘贴有效文件，"
            "用纯文本粘贴可获得完整路径列表。"
        ),
        (
            "Choose an unencrypted .ecopastebak file and the CoPanda folder containing history.db. "
            "Preview the selected items before confirming the import.\n\n"
            "If any files are missing, the full path list is saved as plain text. "
            "You can still paste available files. If all are missing, only the paths are kept."
        ),
    ),
    "empty": ("请选择迁移内容", "Choose what to migrate"),
    "select": (
        "请至少选择一种内容。勾选“仅收藏或置顶”会进一步缩小所选范围。",
        "Select at least one type. The favorites or pins filter applies within the selected types.",
    ),
    "confirm": ("确认迁移", "Confirm migration"),
    "confirm_backup": ("生成未加密的备份？", "Create unencrypted backup?"),
    "backup_body": (
        (
            "EcoPaste 备份\n{source}\n\n保存到\n{target}\n\n"
            "迁移范围为{scope}。\n敏感项与隐藏组将按“{policy}”处理。\n\n"
            "备份文件未加密，请妥善保管。导入相同内容时，CoPanda 可能将已有的私密记录转为普通记录。"
        ),
        (
            "EcoPaste backup\n{source}\n\nSave to\n{target}\n\n"
            "Selected items\n{scope}\n\nSensitive items and hidden groups\n{policy}\n\n"
            "The file is unencrypted. Keep it private. Importing a matching clip can turn an "
            "existing private item into a regular one."
        ),
    ),
    "confirm_body": (
        (
            "请确认 CoPanda 已从{place}退出。\n\n"
            "备份文件\n{source}\n\n目标目录\n{target}\n\n"
            "将迁移{scope}。\n敏感项与隐藏组将按“{policy}”处理。\n"
            "回滚备份不含已有的私密记录。点击“确定”开始合并。"
        ),
        (
            "Make sure you have quit CoPanda from the {place}.\n\n"
            "Backup file\n{source}\n\nDestination\n{target}\n\n"
            "Selected items\n{scope}\n\nSensitive items and hidden groups\n{policy}\n\n"
            "The rollback backup excludes existing private items. Select OK to merge."
        ),
    ),
    "join": ("、", ", "),
    "limited": ("（仅收藏或置顶）", " (favorites or pinned items only)"),
    "wait": ("正在准备，请稍候。", "Preparing the selected items…"),
    "checking": ("正在预检", "Checking the selection…"),
    "writing": ("正在迁移", "Migrating…"),
    "creating": ("正在生成备份", "Creating backup…"),
    "check_error": ("预检未完成", "Preview failed"),
    "write_error": ("迁移未完成", "Migration did not finish"),
    "create_error": ("备份未生成", "Could not create backup"),
    "unexpected": (
        "发生意外错误（{error}），请检查文件和目录后重新预检。",
        "Unexpected error ({error}). Check the file and folder, then preview again.",
    ),
    "review": ("预检完成，请核对以下结果", "Review the preview"),
    "done": ("迁移完成", "Migration complete"),
    "created": ("备份已生成", "Backup created"),
    "next": (
        "请完整备份 CoPanda，检查历史保留期，然后到「设置 → 备份 → 选择文件…」导入生成的文件。",
        "Back up your CoPanda data, check retention, then import via Settings → Backup → Choose a file…",
    ),
    "restart": (
        "请重新启动 CoPanda，查看导入的历史记录。",
        "Restart CoPanda to see your imported history.",
    ),
}


def _word(key, lang):
    return _WORDS[key][0 if lang == "zh" else 1]


def _suggested_path(source):
    """Suggest a sibling filename without probing CoPanda or the filesystem."""
    try:
        return str(Path(source.strip().strip('"')).with_suffix(".cpbackup"))
    except ValueError:
        return ""


class _Selection(NamedTuple):
    source: str
    target: str
    mode: str
    lang: str
    kinds: frozenset[str]
    favorites_only: bool
    direct: bool


def _worker(backend, selected, apply, messages):
    """Only the main thread touches Tk. Do not put raw exception data into the report."""

    def progress(status):
        messages.put(("progress", status))

    try:
        migrate = backend.run if selected.direct else backend.export_backup
        result = migrate(
            selected.source,
            selected.target,
            selected.mode,
            apply=apply,
            progress=progress,
            lang=selected.lang,
            kinds=set(selected.kinds),
            favorites_only=selected.favorites_only,
        )
    except backend.MigrationError as exc:
        messages.put(("error", str(exc)))
    except Exception as exc:  # noqa: BLE001 - redact clipboard data
        messages.put(("error", _word("unexpected", selected.lang).format(error=type(exc).__name__)))
    else:
        messages.put(("done", result))


class _Wizard:
    def __init__(self, window, backend, initial_source="", lang=None):
        self.window = window
        self.backend = backend
        self.lang = lang or backend.default_lang()
        self.busy = False
        self.checked = None
        self.messages = queue.SimpleQueue()
        self.direct = tk.BooleanVar(window, False)
        self.source = tk.StringVar(window, initial_source)
        self.suggestion = _suggested_path(initial_source)
        self.output = tk.StringVar(window, self.suggestion)
        self.folder = tk.StringVar(window)
        self.detected = False
        self.kinds = {key: tk.BooleanVar(window, True) for key in _KINDS}
        self.favorites = tk.BooleanVar(window, False)
        self.scale = 1.0 if _MAC else max(1.0, window.winfo_fpixels("1i") / 96)
        self.compact = window.winfo_screenheight() < self.px(820)
        self.gap = self.px(6 if self.compact else 11)
        self.pad = self.px(12 if self.compact else 20)
        self._style()
        self._layout()
        self._localize()
        self.source.trace_add("write", self._source_changed)
        self.direct.trace_add("write", self._method_changed)
        for var in (self.output, self.folder, *self.kinds.values(), self.favorites):
            var.trace_add("write", self.invalidate)
        window.protocol("WM_DELETE_WINDOW", self.close)
        sw, sh = window.winfo_screenwidth(), window.winfo_screenheight()
        width = min(self.px(850), sw - self.px(32))
        height = min(self.px(735), sh - self.px(98))
        window.minsize(min(width, self.px(680)), min(height, self.px(600)))
        window.geometry(
            f"{width}x{height}+{(sw - width) // 2}+{max(0, (sh - height) // 2 - self.px(18))}"
        )

    def tr(self, key):
        return _word(key, self.lang)

    @property
    def target(self):
        return self.folder if self.direct.get() else self.output

    @property
    def modes(self):
        return _DIRECT_MODES if self.direct.get() else _BACKUP_MODES

    def _source_changed(self, *_):
        suggestion = _suggested_path(self.source.get())
        if not self.output.get() or self.output.get() == self.suggestion:
            self.output.set(suggestion)
            if not self.direct.get():
                self.target_field.xview_moveto(1)
        self.suggestion = suggestion
        self.invalidate()

    def _method_changed(self, *_):
        self.target_field.configure(textvariable=self.target)
        self._localize(reset_policy=True)
        if self.direct.get() and not self.detected:
            self.detected = True
            try:
                self.folder.set(self.backend.detect_target() or "")
            except (OSError, ValueError, RuntimeError):
                self.folder.set("")
        self.target_field.xview_moveto(1)

    def px(self, n):
        return round(n * self.scale)

    def _style(self):
        px = self.px
        colors = _COLORS
        bg, card, ink, dim = (colors[k] for k in ("background", "card", "ink", "dim"))
        accent = colors["accent"]
        style = ttk.Style(self.window)
        style.theme_use("clam")
        default = font.nametofont("TkDefaultFont", root=self.window)
        size = max(13 if _MAC else 10, default.actual("size")) - int(self.compact)
        self.font = default.copy()
        self.font.configure(size=size)
        self.small = default.copy()
        self.small.configure(size=size - 1)
        self.bold = self.font.copy()
        self.bold.configure(weight="bold")
        self.title = self.bold.copy()
        self.title.configure(size=size + 7)
        self.window.configure(bg=bg)
        self.window.option_add("*TCombobox*Listbox.font", self.font)
        self.window.option_add("*TCombobox*Listbox.foreground", ink)
        self.window.option_add("*TCombobox*Listbox.background", card)
        style.configure(".", font=self.font, foreground=ink, background=bg)
        style.configure("Card.TFrame", background=card)
        style.configure("TLabel", background=card)
        style.configure("Head.TLabel", background=bg, font=self.title)
        style.configure("Guide.TLabel", background=bg, foreground=dim, font=self.small)
        style.configure("Note.TLabel", foreground=dim, font=self.small)
        style.configure("TRadiobutton", background=card, indicatorsize=px(14), padding=px(2))
        style.map(
            "TRadiobutton",
            foreground=[("disabled", "#637786"), ("selected", accent)],
            background=[("active", "#e0eeef")],
        )
        style.configure("TCheckbutton", background=card, indicatorsize=px(14), padding=px(2))
        style.map("TCheckbutton", background=[("active", "#e0eeef")])
        style.configure(
            "TButton",
            padding=(px(10), px(5)),
            background="#e0eeef",
            borderwidth=0,
            foreground=accent,
        )
        style.map(
            "TButton",
            background=[("disabled", "#e5ebef"), ("pressed", "#bddbdd"), ("active", "#cee7e6")],
            foreground=[("disabled", "#637786")],
        )
        style.configure("Go.TButton", font=self.bold, background=accent, foreground=card)
        style.map(
            "Go.TButton",
            background=[("disabled", "#dbe4e8"), ("pressed", "#00483f"), ("active", "#007b6d")],
            foreground=[("disabled", "#637786")],
        )
        for name in ("TEntry", "TCombobox"):
            style.configure(
                name,
                padding=px(5),
                bordercolor="#c8d6de",
                fieldbackground=card,
                insertcolor=ink,
                foreground=ink,
            )
            style.map(
                name,
                fieldbackground=[("disabled", "#f2f5f7"), ("readonly", card)],
                bordercolor=[("focus", accent)],
            )
        style.configure(
            "TProgressbar", background=accent, borderwidth=0, troughcolor="#e2eaee", thickness=px(3)
        )

    def _layout(self):
        window = self.window
        px, gap, pad = self.px, self.gap, self.pad
        window.columnconfigure(0, weight=1)
        window.rowconfigure(0, weight=1)
        body = ttk.Frame(window, padding=pad)
        body.grid(sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(3, weight=1)
        head = ttk.Frame(body)
        head.grid(row=0, column=0, sticky="ew")
        head.columnconfigure(0, weight=1)
        ttk.Label(head, text="EcoPaste → CoPanda", style="Head.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        self.language = ttk.Button(head, command=self.switch)
        self.language.grid(row=0, column=1, padx=(gap, gap))
        self.about = ttk.Button(head, command=self.credits)
        self.about.grid(row=0, column=2)
        self.guide = ttk.Label(body, style="Guide.TLabel", width=1, wraplength=px(740))
        self.guide.grid(row=1, column=0, sticky="ew", pady=(px(4), gap))

        form = ttk.Frame(body, style="Card.TFrame", padding=(pad, gap))
        form.grid(row=2, column=0, sticky="ew")
        form.columnconfigure(1, weight=1)
        self.captions = {}
        for index, key in enumerate(("method", "source", "target", "include", "sensitive")):
            label = ttk.Label(form)
            label.grid(
                row=index, column=0, sticky="w", padx=(0, pad), pady=(0, gap if index < 4 else 0)
            )
            self.captions[key] = label
        methods = ttk.Frame(form, style="Card.TFrame")
        methods.grid(row=0, column=1, columnspan=2, sticky="ew", pady=(0, gap))
        self.backup_button = ttk.Radiobutton(methods, variable=self.direct, value=0)
        self.backup_button.grid(row=0, column=0, padx=(0, pad), sticky="w")
        self.direct_button = ttk.Radiobutton(methods, variable=self.direct, value=1)
        self.direct_button.grid(row=0, column=1, sticky="w")
        self.source_field = ttk.Entry(form, textvariable=self.source, width=16, font=self.font)
        self.target_field = ttk.Entry(form, textvariable=self.target, width=16, font=self.font)
        self.source_button = ttk.Button(form, command=self.choose_backup)
        self.target_button = ttk.Button(form, command=self.choose_target)
        for i, (field, button) in enumerate(
            ((self.source_field, self.source_button), (self.target_field, self.target_button)),
            start=1,
        ):
            field.grid(row=i, column=1, sticky="ew", pady=(0, gap))
            button.grid(row=i, column=2, sticky="ew", pady=(0, gap), padx=(gap, 0))

        choices = ttk.Frame(form, style="Card.TFrame")
        choices.grid(row=3, column=1, columnspan=2, sticky="ew", pady=(0, gap))
        choices.columnconfigure(3, weight=1)
        self.boxes = {}
        for i, (key, variable) in enumerate(self.kinds.items()):
            box = ttk.Checkbutton(choices, variable=variable)
            box.grid(row=0, column=i, sticky="w", padx=(0, gap))
            self.boxes[key] = box
        self.only = ttk.Checkbutton(choices, variable=self.favorites)
        self.only.grid(row=0, column=3, sticky="e")
        self.combo = ttk.Combobox(form, font=self.font, state="readonly", width=18)
        self.combo.grid(row=4, column=1, columnspan=2, sticky="ew")
        self.combo.bind("<<ComboboxSelected>>", self.invalidate)
        self.note = ttk.Label(form, style="Note.TLabel", width=1, wraplength=px(510))
        self.note.grid(row=5, column=1, columnspan=2, sticky="ew", pady=(px(4), 0))

        report = ttk.Frame(body, style="Card.TFrame", padding=(pad, gap))
        report.grid(row=3, column=0, sticky="nsew", pady=(gap, 0))
        report.columnconfigure(0, weight=1)
        report.rowconfigure(2, weight=1)
        self.heading = ttk.Label(report, font=self.bold)
        self.heading.grid(row=0, column=0, sticky="w")
        self.copy_hint = ttk.Label(report, style="Note.TLabel")
        self.copy_hint.grid(row=0, column=0, columnspan=2, sticky="e")
        self.bar = ttk.Progressbar(report, mode="indeterminate")
        self.bar.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(px(6), px(4)))
        self.text = tk.Text(
            report,
            width=1,
            height=5,
            bg=_COLORS["card"],
            fg=_COLORS["ink"],
            font=self.font,
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            spacing3=px(2),
            selectbackground=_COLORS["accent"],
            selectforeground=_COLORS["card"],
            cursor="xterm",
            exportselection=False,
        )
        scroll = ttk.Scrollbar(report, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=scroll.set)
        self.text.grid(row=2, column=0, sticky="nsew")
        scroll.grid(row=2, column=1, sticky="ns")
        self.text.bind("<Command-a>" if _MAC else "<Control-a>", self._select_all)
        footer = ttk.Frame(body)
        footer.grid(row=4, column=0, sticky="ew", pady=(gap, 0))
        footer.columnconfigure(0, weight=1)
        self.reminder = ttk.Label(footer, style="Guide.TLabel", width=1, wraplength=px(380))
        self.reminder.grid(row=0, column=0, sticky="ew", padx=(0, gap))
        self.check = ttk.Button(footer, command=lambda: self.start(False))
        self.check.grid(row=0, column=1, padx=(0, gap))
        self.commit = ttk.Button(footer, style="Go.TButton", command=lambda: self.start(True))
        self.commit.grid(row=0, column=2)
        for label in (self.guide, self.note, self.reminder):
            label.bind("<Configure>", self._fit)
        self.captions.update(
            self.boxes,
            language=self.language,
            about=self.about,
            backup=self.backup_button,
            direct=self.direct_button,
            pick_file=self.source_button,
            favorites=self.only,
            copy=self.copy_hint,
            check=self.check,
        )

    def _fit(self, event):
        event.widget.configure(wraplength=max(self.px(100), event.width - self.px(3)))

    def _select_all(self, _event):
        self.text.tag_add("sel", "1.0", "end-1c")
        return "break"

    def _localize(self, reset_policy=False):
        direct = self.direct.get()
        self.window.title("EcoPaste → CoPanda  ·  " + self.tr("title"))
        for key, widget in self.captions.items():
            widget.configure(text=self.tr(key))
        self.captions["target"].configure(text=self.tr("target" if direct else "output"))
        self.target_button.configure(text=self.tr("pick_dir" if direct else "pick_output"))
        self.reminder.configure(text=self.tr("reminder" if direct else "backup_reminder"))
        self.commit.configure(text=self.tr("apply" if direct else "create"))
        self.guide.configure(
            text=self.tr("guide").format(place=self.tr("menu" if _MAC else "tray"))
            if direct
            else self.tr("backup_guide")
        )
        mode_index = 0 if reset_policy else max(0, self.combo.current())
        self.combo.configure(values=[self.tr(mode) for mode in self.modes])
        self.combo.current(mode_index)
        self.text.configure(wrap="word" if self.lang == "en" else "char")
        self.invalidate()

    def switch(self):
        if not self.busy:
            self.lang = "en" if self.lang == "zh" else "zh"
            self._localize()

    def credits(self):
        messagebox.showinfo(self.tr("about"), self.tr("license"), parent=self.window)

    def choose_backup(self):
        path = filedialog.askopenfilename(
            parent=self.window,
            title=self.tr("file_title"),
            filetypes=[(self.tr("source"), "*.ecopastebak")],
        )
        if path:
            self.source.set(path)
            self.source_field.xview_moveto(1)

    def choose_target(self):
        if self.direct.get():
            path = filedialog.askdirectory(
                parent=self.window, mustexist=True, title=self.tr("dir_title")
            )
        else:
            name = Path(self.selection().target or "EcoPaste.cpbackup")
            options = {}
            if not _MAC:
                options["confirmoverwrite"] = False
            if name.is_absolute():
                options["initialdir"] = str(name.parent)
            path = filedialog.asksaveasfilename(
                parent=self.window,
                title=self.tr("output_title"),
                initialfile=name.name,
                defaultextension=".cpbackup",
                filetypes=[(self.tr("backup_type"), "*.cpbackup")],
                **options,
            )
            if path and os.path.lexists(path):
                messagebox.showerror(self.tr("exists"), self.tr("no_overwrite"), parent=self.window)
                return
        if path:
            self.target.set(path)
            self.target_field.xview_moveto(1)

    def show(self, title, content, color="ink"):
        self.heading.configure(text=self.tr(title), foreground=_COLORS[color])
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", content)
        self.text.yview_moveto(0)
        self.text.configure(state="disabled")

    def selection(self):
        return _Selection(
            self.source.get().strip().strip('"'),
            self.target.get().strip().strip('"'),
            self.modes[max(0, self.combo.current())],
            self.lang,
            frozenset(key for key, variable in self.kinds.items() if variable.get()),
            self.favorites.get(),
            self.direct.get(),
        )

    def controls(self):
        selected = self.selection()
        ready = selected.source and selected.target and selected.kinds
        state = "disabled" if self.busy else "normal"
        for widget in (
            self.backup_button,
            self.direct_button,
            self.source_field,
            self.target_field,
            self.source_button,
            self.target_button,
            self.language,
            self.about,
            *self.boxes.values(),
            self.only,
        ):
            widget.configure(state=state)
        self.combo.configure(state="disabled" if self.busy else "readonly")
        self.check.configure(state="normal" if not self.busy and ready else "disabled")
        self.commit.configure(
            state="normal" if not self.busy and self.checked == selected else "disabled"
        )

    def invalidate(self, *_):
        self.checked = None
        selected = self.selection()
        expose = not selected.direct and selected.mode == "normal"
        self.note.configure(
            text=self.tr("expose" if expose else selected.mode + "_hint"),
            foreground=_COLORS["error" if expose else "dim"],
        )
        if selected.kinds:
            self.show("ready", self.tr("help" if selected.direct else "backup_help"), "dim")
        else:
            self.show("empty", self.tr("select"), "error")
        self.controls()

    def confirm(self, selected):
        scope = self.tr("join").join(self.tr(key) for key in _KINDS if key in selected.kinds)
        if selected.favorites_only:
            scope += self.tr("limited")
        body = self.tr("confirm_body" if selected.direct else "backup_body").format(
            place=self.tr("menu" if _MAC else "tray"),
            source=selected.source,
            target=selected.target,
            scope=scope,
            policy=self.tr(selected.mode),
        )
        if not selected.direct and selected.mode == "normal":
            body += "\n\n" + self.tr("expose")
        return messagebox.askokcancel(
            self.tr("confirm" if selected.direct else "confirm_backup"),
            body,
            parent=self.window,
            icon=messagebox.WARNING,
            default=messagebox.CANCEL,
        )

    def start(self, apply):
        selected = self.selection()
        if self.busy or not (selected.source and selected.target and selected.kinds):
            return
        if apply and (self.checked != selected or not self.confirm(selected)):
            return
        self.busy, self.checked = True, None
        self.controls()
        self.action = ("writing" if selected.direct else "creating") if apply else "checking"
        self.show(self.action, self.tr("wait"), "accent")
        self.bar.start(12)
        threading.Thread(
            target=_worker, args=(self.backend, selected, apply, self.messages)
        ).start()
        self.window.after(80, self.poll, selected, apply)

    def poll(self, selected, apply):
        latest = None
        for _ in range(500):
            try:
                kind, value = self.messages.get_nowait()
            except queue.Empty:
                break
            if kind == "progress":
                latest = value
                continue
            self.bar.stop()
            self.busy = False
            if kind == "error":
                err = "write_error" if selected.direct else "create_error"
                self.show(err if apply else "check_error", value, "error")
            elif apply and not selected.direct:
                self.show("created", self.tr("next") + "\n\n" + value, "accent")
            elif apply:
                self.show("done", self.tr("restart") + "\n\n" + value, "accent")
            else:
                self.checked = selected
                self.show("review", value, "accent")
            self.controls()
            return
        if latest:
            self.show(self.action, latest, "accent")
        self.window.after(80, self.poll, selected, apply)

    def close(self):
        if self.busy:
            self.window.bell()
        else:
            self.window.destroy()


def launch(initial_source="", lang=None):
    import migrate

    if sys.platform == "win32":
        try:
            from ctypes import windll

            windll.shcore.SetProcessDpiAwareness(1)
        except (ImportError, OSError, AttributeError):
            pass
    window = tk.Tk()
    window.withdraw()
    _Wizard(window, migrate, initial_source, lang)
    window.deiconify()
    window.mainloop()
