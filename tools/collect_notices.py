"""Build THIRD-PARTY.txt offline from the release environment and reviewed notices.

Run this with the same Python interpreter used for the PyInstaller build.
"""

# SPDX-License-Identifier: GPL-3.0-only

import argparse
import platform
import sqlite3
import ssl
import sys
import sysconfig
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LICENSES = ROOT / "licenses"
PINS = {
    "blake3": "1.0.12",
    "xxhash": "4.1.0",
    "snowballstemmer": "3.2.1",
    "PyInstaller": "6.22.3",
}


def read(name: str) -> str:
    return (LICENSES / name).read_text(encoding="utf-8-sig").strip()


def python_license(base: Path, stdlib: Path) -> str:
    """Handle python.org Windows installs, framework Pythons and venvs."""
    for folder in (base, stdlib, base / "lib" / "python3.14"):
        for filename in ("LICENSE.txt", "LICENSE"):
            path = folder / filename
            if path.is_file():
                terms = path.read_text(encoding="utf-8-sig")
                if "PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2" in terms:
                    return terms.strip()
    # Some distributions put only an RTF license in /Applications on macOS.
    return read("cpython-license.txt")


def collect() -> str:
    if sys.implementation.name != "cpython" or sys.version_info[:2] != (3, 14):
        raise SystemExit("Review the CPython notices before changing interpreter series.")
    for name, required in PINS.items():
        found = metadata.version(name)
        if found != required:
            raise SystemExit(
                f"Expected {name} {required}, found {found}. Review licenses before updating."
            )

    # Importing the bindings does not open any windows or read the clipboard.
    import _tkinter

    import xxhash

    if xxhash.XXHASH_VERSION != "0.8.4":
        raise SystemExit("Review the bundled xxHash C library notices after this change.")
    if {_tkinter.TCL_VERSION, _tkinter.TK_VERSION} - {"8.6", "9.0"}:
        raise SystemExit("Review Tcl and Tk terms for this runtime.")

    terms = python_license(Path(sys.base_prefix), Path(sysconfig.get_path("stdlib")))
    if sys.platform == "win32" and "Additional Conditions for this Windows binary build" not in terms:
        terms += "\n\n" + read("windows-runtime.txt")
    package_versions = "\n".join(f"{k} {v}" for k, v in PINS.items())
    heading = f"""EcoPaste to CoPanda | Third-party notices

For project copyright, modifications, source and license information,
see NOTICE.md and LICENSE in this release. Third-party components retain
their own terms. All product names belong to their respective owners.
This independent importer is not endorsed by the upstream projects.

Build information
-----------------
{platform.system()} {platform.machine()}
CPython {platform.python_version()}
Tcl {_tkinter.TCL_VERSION} / Tk {_tkinter.TK_VERSION}
SQLite {sqlite3.sqlite_version}
{ssl.OPENSSL_VERSION}
{package_versions}
xxHash C {xxhash.XXHASH_VERSION}

The sections below include notices for runtime components, build tools
and their dependencies. Some may be absent from this platform's binary.
No changes were made to the CPython sources. PyInstaller collected the
runtime, frozen modules and native dependencies for this distribution."""
    sections = [
        heading,
        terms,
        read("runtime-components.txt"),
        read("python-packages.txt"),
        read("rust-components.txt"),
    ]
    return ("\n\n" + "=" * 72 + "\n\n").join(sections) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "dist" / "THIRD-PARTY.txt")
    output = parser.parse_args().output
    notices = collect()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(notices, encoding="utf-8", newline="\n")
    print(f"Wrote {output.name} with {len(notices.encode('utf-8')):,} bytes")


if __name__ == "__main__":
    main()
