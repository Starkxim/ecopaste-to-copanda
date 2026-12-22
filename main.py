# SPDX-License-Identifier: GPL-3.0-only
"""Bilingual CLI and windowed entry point."""

import argparse
import sys

from language import default_lang


def main(args=None):
    import migrate

    argv = list(sys.argv[1:] if args is None else args)
    if sys.platform == "darwin" and getattr(sys, "frozen", False):
        argv = [arg for arg in argv if not arg.startswith("-psn_")]
    early = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    early.add_argument("--lang", choices=("en", "zh"), default=default_lang())
    lang = early.parse_known_args(argv)[0].lang

    def msg(zh, en):
        return zh if lang == "zh" else en

    parser = argparse.ArgumentParser(
        allow_abbrev=False,
        parents=[early],
        add_help=False,
        description=msg(
            "离线转换为 .cpbackup。默认只预检，确认后用 --apply 生成文件。",
            "Convert to .cpbackup offline. Preview first, then use --apply to create the file.",
        ),
        epilog=msg(
            "GPL-3.0-only，无担保。许可和署名见 LICENSE 与 NOTICE.md。",
            "GPL-3.0-only. No warranty. See LICENSE and NOTICE.md.",
        ),
    )
    parser.add_argument("-h", "--help", action="help", help=msg("查看帮助", "Show help"))
    parser.add_argument(
        "source", nargs="?", help=msg("未加密的 .ecopastebak 文件", "Unencrypted .ecopastebak file")
    )
    parser.add_argument("--version", action="version", version="EcoPaste to CoPanda 1.1.0")
    parser.add_argument(
        "--output",
        metavar="FILE",
        help=msg(
            "新建未加密的 .cpbackup，默认在源文件旁，不覆盖文件",
            "New unencrypted .cpbackup beside the source by default. Never overwrites.",
        ),
    )
    parser.add_argument(
        "--direct",
        action="store_true",
        help=msg(
            "高级选项，直接合并到已退出的 CoPanda",
            "Advanced option. Merge directly into the store after quitting CoPanda.",
        ),
    )
    parser.add_argument(
        "--target",
        metavar="DIR",
        help=msg(
            "仅限 --direct，CoPanda 数据目录，默认自动定位",
            "CoPanda folder for --direct only (auto-detected if omitted)",
        ),
    )
    parser.add_argument(
        "--sensitive",
        choices=("private", "mask", "normal", "skip"),
        help=msg(
            "备份默认 skip，normal 会明文导出。私密 private（默认）和 mask 仅限直写",
            "Backup defaults to skip. normal includes sensitive items in plain text. "
            "Only --direct accepts private (its default) or mask.",
        ),
    )
    parser.add_argument(
        "--kinds",
        default="text,image,files",
        metavar="text,image,files",
        help=msg("选择类型，逗号分隔，默认全部", "Comma-separated types (default: all)"),
    )
    parser.add_argument(
        "--favorites-only",
        action="store_true",
        help=msg("仅导入已收藏或置顶的项", "Only favorites or pinned items"),
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help=msg(
            "创建新文件，或配合 --direct 直接合并", "Create the file or commit a --direct merge"
        ),
    )
    parser.add_argument("--smoke-ui", action="store_true", help=argparse.SUPPRESS)
    opts = parser.parse_args(argv)
    if opts.smoke_ui:
        # Used only by the build runner to verify bundled Tk and both layouts.
        import tkinter as tk

        import gui

        original = tk.Tk.mainloop

        def short_loop(win, *args):
            win.after(250, win.destroy)
            original(win, *args)

        tk.Tk.mainloop = short_loop
        gui.launch(lang=lang)
        return 0
    if opts.direct and opts.output is not None:
        parser.error(
            msg("--direct 不能与 --output 同用。", "Do not combine --direct with --output.")
        )
    if not opts.direct and opts.target is not None:
        parser.error(msg("--target 需要明确指定 --direct。", "--target requires --direct."))
    if not opts.direct and opts.sensitive in ("private", "mask"):
        parser.error(msg("备份仅支持 skip 和 normal。", "Backups only support skip or normal."))
    if not opts.source and any(
        x.split("=", 1)[0]
        in (
            "--direct",
            "--output",
            "--target",
            "--apply",
            "--kinds",
            "--favorites-only",
            "--sensitive",
        )
        for x in argv
    ):
        parser.error(msg("需要提供备份路径。", "Provide a backup path."))
    if not opts.source or (len(argv) == 1 and not sys.stdout):
        import gui

        gui.launch(opts.source or "", lang=lang)
        return 0
    try:
        options = {
            "apply": opts.apply,
            "lang": lang,
            "kinds": set(opts.kinds.split(",")),
            "favorites_only": opts.favorites_only,
        }
        if opts.direct:
            report = migrate.run(
                opts.source,
                opts.target if opts.target is not None else migrate.detect_target(),
                opts.sensitive or "private",
                **options,
            )
        else:
            report = migrate.export_backup(
                opts.source, opts.output, opts.sensitive or "skip", **options
            )
    except migrate.MigrationError as exc:
        print(str(exc))
        return 1
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
