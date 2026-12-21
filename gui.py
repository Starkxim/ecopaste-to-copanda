# SPDX-License-Identifier: GPL-3.0-only
"""Windows entry point for the local EcoPaste migration wizard."""

import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


def launch(initial_source=""):
    import migrate

    try:
        from ctypes import windll

        windll.shcore.SetProcessDpiAwareness(1)
    except (ImportError, OSError, AttributeError):
        pass

    window = tk.Tk()
    window.withdraw()
    window.title("剪贴板迁移助手  ·  EcoPaste → CoPanda")
    scale = window.winfo_fpixels("1i") / 96

    def px(n):
        return round(n * scale)

    compact = window.winfo_screenheight() < px(740)
    gap = px(7 if compact else 11)
    pad = px(14 if compact else 20)
    bg, white, ink, dim = "#f1f5f8", "#ffffff", "#132e40", "#455f72"
    accent, error = "#00685f", "#ad3434"
    font = ("Microsoft YaHei UI", 10)
    small = (font[0], 9)
    bold = (*font, "bold")
    window.configure(bg=bg)
    window.option_add("*TCombobox*Listbox.font", font)
    style = ttk.Style(window)
    style.theme_use("clam")
    style.configure(".", font=font, foreground=ink, background=bg)
    style.configure("Card.TFrame", background=white)
    style.configure("TLabel", background=white)
    style.configure("Head.TLabel", background=bg, font=(font[0], 17, "bold"))
    style.configure("Guide.TLabel", background=bg, foreground=dim, font=small)
    style.configure("Note.TLabel", foreground=dim, font=small)
    style.configure(
        "TButton", padding=(px(10), px(5)), background="#e0eeef", borderwidth=0, foreground=accent
    )
    style.map(
        "TButton",
        background=[("disabled", "#e5ebef"), ("pressed", "#bddbdd"), ("active", "#cee7e6")],
        foreground=[("disabled", "#637786")],
    )
    style.configure("Go.TButton", font=bold, background=accent, foreground=white)
    style.map(
        "Go.TButton",
        background=[("disabled", "#dbe4e8"), ("pressed", "#00483f"), ("active", "#007b6d")],
        foreground=[("disabled", "#637786")],
    )
    for name in ("TEntry", "TCombobox"):
        style.configure(name, padding=px(5), bordercolor="#c8d6de", fieldbackground=white)
        style.map(
            name,
            fieldbackground=[("disabled", "#f2f5f7"), ("readonly", white)],
            bordercolor=[("focus", accent)],
        )
    style.configure(
        "TProgressbar", background=accent, borderwidth=0, troughcolor="#e2eaee", thickness=px(3)
    )

    policies = {
        "按私密记录导入": (
            "private",
            "按 CoPanda 的私密时限保留。列表可能显示明文，预检会列出保留期。",
        ),
        "遮住列表预览": ("mask", "用占位符显示，原文仍可粘贴。详情、数据库和备份中仍有明文。"),
        "按普通记录导入": ("normal", "正文可直接预览、搜索和粘贴。"),
        "跳过敏感记录": ("skip", "敏感记录仅保留在 EcoPaste 原备份中。"),
    }
    try:
        detected = migrate.detect_target()
    except (OSError, ValueError, RuntimeError):
        detected = ""
    source = tk.StringVar(value=initial_source)
    target = tk.StringVar(value=detected)
    policy = tk.StringVar(value=next(iter(policies)))

    def choose_backup():
        path = filedialog.askopenfilename(
            parent=window,
            title="选择未加密的 EcoPaste 备份",
            filetypes=[("EcoPaste 备份", "*.ecopastebak")],
        )
        if path:
            source.set(path)
            source_field.xview_moveto(1)

    def choose_folder():
        path = filedialog.askdirectory(
            parent=window, mustexist=True, title="选择含 history.db 的 CoPanda 数据目录"
        )
        if path:
            target.set(path)
            target_field.xview_moveto(1)

    window.columnconfigure(0, weight=1)
    window.rowconfigure(0, weight=1)
    body = ttk.Frame(window, padding=pad)
    body.grid(sticky="nsew")
    body.columnconfigure(0, weight=1)
    body.rowconfigure(3, weight=1)
    ttk.Label(body, text="EcoPaste → CoPanda", style="Head.TLabel").grid(
        row=0, column=0, sticky="w"
    )

    def about():
        messagebox.showinfo(
            "关于与许可证",
            "EcoPaste → CoPanda · 独立社区迁移工具\n"
            "Copyright © 2026 EcoPaste to CoPanda contributors\n"
            "部分逻辑改编自 CoPanda v3.15.0\n"
            "Copyright © 2026 Mario Hidalgo García (rgdevment) and contributors\n\n"
            "可按 GNU GPL 第 3 版的条款使用、修改及再分发。本程序不提供任何担保。\n"
            "完整条款见随附的 LICENSE 文件，来源及改动见 NOTICE.md。\n"
            "https://github.com/Starkxim/ecopaste-to-copanda",
            parent=window,
        )

    ttk.Button(body, text="关于与许可证", command=about).grid(row=0, column=0, sticky="e")
    guide = ttk.Label(
        body,
        style="Guide.TLabel",
        wraplength=px(650),
        text="数据仅在本机处理。先将 CoPanda 的历史保留期限设为永久，再从系统托盘退出。",
    )
    guide.grid(row=1, column=0, sticky="ew", pady=(px(3), gap))

    form = ttk.Frame(body, style="Card.TFrame", padding=(pad, gap))
    form.grid(row=2, column=0, sticky="ew")
    form.columnconfigure(1, weight=1)
    for index, caption in enumerate(("EcoPaste 备份", "CoPanda 目录", "敏感记录")):
        ttk.Label(form, text=caption).grid(row=index, column=0, sticky="w", padx=(0, pad))
    source_field = ttk.Entry(form, textvariable=source, width=16, font=font)
    target_field = ttk.Entry(form, textvariable=target, width=16, font=font)
    source_button = ttk.Button(form, text="选择文件…", command=choose_backup)
    target_button = ttk.Button(form, text="选择目录…", command=choose_folder)
    for index, (field, button) in enumerate(
        ((source_field, source_button), (target_field, target_button))
    ):
        field.grid(row=index, column=1, sticky="ew", pady=(0, gap))
        button.grid(row=index, column=2, sticky="ew", pady=(0, gap), padx=(gap, 0))
    combo = ttk.Combobox(
        form, textvariable=policy, values=list(policies), font=font, state="readonly", width=18
    )
    combo.grid(row=2, column=1, columnspan=2, sticky="ew")
    note = ttk.Label(form, style="Note.TLabel", wraplength=px(510))
    note.grid(row=3, column=1, columnspan=2, sticky="ew", pady=(px(4), 0))

    report = ttk.Frame(body, style="Card.TFrame", padding=(pad, gap))
    report.grid(row=3, column=0, sticky="nsew", pady=(gap, 0))
    report.columnconfigure(0, weight=1)
    report.rowconfigure(2, weight=1)
    heading = ttk.Label(report, font=bold)
    heading.grid(row=0, column=0, sticky="w")
    ttk.Label(report, text="可选中文字复制", style="Note.TLabel").grid(
        row=0, column=0, columnspan=2, sticky="e"
    )
    bar = ttk.Progressbar(report, mode="indeterminate")
    bar.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(px(6), px(4)))
    text = tk.Text(
        report,
        width=1,
        height=7 if compact else 10,
        bg=white,
        fg=ink,
        font=font,
        relief="flat",
        borderwidth=0,
        highlightthickness=0,
        wrap="char",
        spacing3=px(2),
        selectbackground=accent,
        selectforeground=white,
        cursor="xterm",
        exportselection=False,
    )
    scroll = ttk.Scrollbar(report, orient="vertical", command=text.yview)
    text.configure(yscrollcommand=scroll.set)
    text.grid(row=2, column=0, sticky="nsew")
    scroll.grid(row=2, column=1, sticky="ns")

    def show(title, content, color=ink):
        heading.configure(text=title, foreground=color)
        text.configure(state="normal")
        text.delete("1.0", "end")
        text.insert("1.0", content)
        text.yview_moveto(0)
        text.configure(state="disabled")

    def select_all(event):
        text.tag_add("sel", "1.0", "end-1c")
        return "break"

    text.bind("<Control-a>", select_all)
    footer = ttk.Frame(body)
    footer.grid(row=4, column=0, sticky="ew", pady=(gap, 0))
    footer.columnconfigure(0, weight=1)
    reminder = ttk.Label(
        footer,
        style="Guide.TLabel",
        wraplength=px(380),
        text="自动备份原有非私密记录。仅对可用路径保留文件粘贴。",
    )
    reminder.grid(row=0, column=0, sticky="ew", padx=(0, gap))
    check = ttk.Button(footer, text="开始预检", command=lambda: start(False))
    check.grid(row=0, column=1, padx=(0, gap))
    commit = ttk.Button(
        footer, text="迁移到 CoPanda…", style="Go.TButton", command=lambda: start(True)
    )
    commit.grid(row=0, column=2)

    def fit(event):
        event.widget.configure(wraplength=max(px(100), event.width - px(3)))

    for label in (guide, note, reminder):
        label.bind("<Configure>", fit)

    busy = False
    checked = None
    messages = queue.SimpleQueue()

    def inputs():
        return (
            source.get().strip().strip('"'),
            target.get().strip().strip('"'),
            policies[policy.get()][0],
        )

    def controls():
        state = "disabled" if busy else "normal"
        for widget in (source_field, target_field, source_button, target_button):
            widget.configure(state=state)
        combo.configure(state="disabled" if busy else "readonly")
        check.configure(state="normal" if not busy and all(inputs()) else "disabled")
        commit.configure(state="normal" if not busy and checked == inputs() else "disabled")

    def invalidate(*_):
        nonlocal checked
        checked = None
        note.configure(text=policies[policy.get()][1])
        show(
            "等待预检",
            "选择未加密的 .ecopastebak 文件，并核对包含 history.db 的数据目录。"
            "\n预检会统计可迁移的记录。确认迁移后才会写入 CoPanda。"
            "\n\n如果一组文件全部失效，只保留路径文字。部分失效时仍可粘贴有效文件，"
            "用纯文本粘贴可获得完整路径列表。",
            dim,
        )
        controls()

    def worker(args, apply):
        def progress(status):
            messages.put(("progress", status))

        try:
            result = migrate.run(*args, apply=apply, progress=progress)
        except migrate.MigrationError as exc:
            messages.put(("error", str(exc)))
        except Exception as exc:  # noqa: BLE001 - report the type only, never clipboard data
            messages.put(
                ("error", f"发生意外错误（{type(exc).__name__}），请检查文件和目录后重新预检。")
            )
        else:
            messages.put(("done", result))

    def poll(args, apply):
        nonlocal busy, checked
        stage = "迁移" if apply else "预检"
        latest = None
        for _ in range(500):
            try:
                kind, value = messages.get_nowait()
            except queue.Empty:
                break
            if kind == "progress":
                latest = value
                continue
            bar.stop()
            busy = False
            if kind == "error":
                show(stage + "未完成", value, error)
            elif apply:
                show("迁移完成", "请重新启动 CoPanda，查看导入的历史记录。\n\n" + value, accent)
            else:
                checked = args
                show("预检完成，请核对以下结果", value, accent)
            controls()
            return
        if latest:
            show("正在" + stage, latest, accent)
        window.after(80, poll, args, apply)

    def start(apply):
        nonlocal busy, checked
        args = inputs()
        if busy or not all(args):
            return
        if apply:
            if checked != args:
                return
            if not messagebox.askokcancel(
                "确认迁移",
                "请确认 CoPanda 已从系统托盘退出。\n\n"
                f"备份文件\n{args[0]}\n\n目标目录\n{args[1]}\n\n"
                f"敏感记录将按“{policy.get()}”处理。\n"
                "回滚备份排除已有的私密记录。点击“确定”开始合并。",
                parent=window,
                default=messagebox.CANCEL,
            ):
                return
        busy, checked = True, None
        controls()
        show("正在迁移" if apply else "正在预检", "正在准备，请稍候。", accent)
        bar.start(12)
        threading.Thread(target=worker, args=(args, apply)).start()
        window.after(80, poll, args, apply)

    def close():
        if busy:
            window.bell()
            return
        window.destroy()

    window.protocol("WM_DELETE_WINDOW", close)
    for variable in (source, target, policy):
        variable.trace_add("write", invalidate)
    invalidate()
    screen_w, screen_h = window.winfo_screenwidth(), window.winfo_screenheight()
    width = min(px(754), screen_w - px(32))
    height = min(px(638), screen_h - px(98))
    window.minsize(min(width, px(586)), min(height, px(470)))
    window.geometry(
        f"{width}x{height}+{(screen_w - width) // 2}+{max(0, (screen_h - height) // 2 - px(18))}"
    )
    window.deiconify()
    window.mainloop()
