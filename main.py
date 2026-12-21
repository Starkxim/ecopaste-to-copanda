# SPDX-License-Identifier: GPL-3.0-only
import sys


def main():
    if len(sys.argv) == 1 or (
        len(sys.argv) == 2 and sys.argv[1].lower().endswith(".ecopastebak") and not sys.stdout
    ):
        from gui import launch

        launch(sys.argv[1] if len(sys.argv) > 1 else "")
        return 0
    import argparse

    from migrate import MigrationError, detect_target, run

    parser = argparse.ArgumentParser(
        description="EcoPaste v1 (Windows) to CoPanda DB v10. Defaults to dry run.",
        epilog="GPL-3.0-only. No warranty. See LICENSE for redistribution terms and NOTICE.md for credits.",
    )
    parser.add_argument("source", help="Unencrypted .ecopastebak export")
    parser.add_argument(
        "--target", default=None, help="CoPanda data directory (auto-detected if omitted)"
    )
    parser.add_argument(
        "--sensitive",
        choices=("private", "mask", "normal", "skip"),
        default="private",
        help="Handling of sensitive items and hidden groups (default: private)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Back up existing non-private history and merge new items",
    )
    args = parser.parse_args()
    if sys.stdout:
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        report = run(args.source, args.target or detect_target(), args.sensitive, apply=args.apply)
    except MigrationError as e:
        print(str(e))
        return 1
    print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
