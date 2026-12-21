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
            "EcoPaste → CoPanda 离线迁移。默认只预检。",
            "Offline EcoPaste → CoPanda migration. Preview by default.",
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
    parser.add_argument(
        "--target",
        help=msg(
            "CoPanda 数据目录，默认自动定位", "CoPanda data folder (auto-detected if omitted)"
        ),
    )
    parser.add_argument(
        "--sensitive",
        choices=("private", "mask", "normal", "skip"),
        default="private",
        help=msg(
            "敏感项和隐藏组处理方式，默认 private", "Sensitive and hidden items (default: private)"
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
        help=msg("备份原有非私密记录并执行合并", "Back up non-private history and merge"),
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
    if not opts.source and any(
        x in argv for x in ("--target", "--apply", "--kinds", "--favorites-only", "--sensitive")
    ):
        parser.error(msg("需要提供备份路径。", "Provide a backup path."))
    if not opts.source or (len(argv) == 1 and not sys.stdout):
        import gui

        gui.launch(opts.source or "", lang=lang)
        return 0
    try:
        report = migrate.run(
            opts.source,
            opts.target or migrate.detect_target(),
            opts.sensitive,
            apply=opts.apply,
            lang=lang,
            kinds=set(opts.kinds.split(",")),
            favorites_only=opts.favorites_only,
        )
    except migrate.MigrationError as exc:
        print(str(exc))
        return 1
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
