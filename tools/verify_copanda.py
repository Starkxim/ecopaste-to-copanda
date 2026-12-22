# SPDX-License-Identifier: GPL-3.0-only
"""Check CLI output with the official Rust importer in a clean CI checkout."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def fixtures(folder, mac=False):
    import clip_formats
    import migrate
    from test_mac import mac_export
    from test_migrate import pixel, write_export

    source = folder / "sample.ecopastebak"
    if mac:
        mac_export(source, 2)
    else:
        write_export(source)
    (folder / "pixel.png").write_bytes(pixel())
    for name, options in [("all", []), ("pins", ["--favorites-only"])]:
        output = folder / f"{name}.cpbackup"
        if mac:
            platform = SimpleNamespace(platform="darwin")
            with (
                patch.object(migrate, "sys", platform),
                patch.object(clip_formats, "sys", platform),
            ):
                migrate.export_backup(
                    source, output, apply=True, lang="en", favorites_only=bool(options)
                )
        else:
            subprocess.run(
                [sys.executable, "main.py", source, "--output", output, "--apply", *options],
                cwd=ROOT,
                check=True,
            )
        data = output.read_bytes()
        for encoding in ("utf-8", "utf-16le"):
            if "Synthetic secret".encode(encoding) in data:
                raise AssertionError("Sensitive text leaked into a default backup")


def verify(upstream):
    tests = upstream / "crates" / "cp-store" / "tests"
    tests.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="EcoPaste CI ") as temp:
        for name in ("native", "mac-v2"):
            directory = Path(temp) / name
            directory.mkdir()
            fixtures(directory, mac=name == "mac-v2")
        # Cargo discovers this temporary integration test without a manifest change.
        probe = tests / "copanda_roundtrip.rs"
        with probe.open("xb") as out:
            out.write(Path(__file__).with_name(probe.name).read_bytes())
        try:
            subprocess.run(
                ["cargo", "test", "--locked", "-p", "cp-store", "--test", probe.stem],
                cwd=upstream,
                env={**os.environ, "ECOPASTE_FIXTURES": temp},
                check=True,
            )
        finally:
            probe.unlink()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python tools/verify_copanda.py <CoPanda checkout>")
    verify(Path(sys.argv[1]).resolve(strict=True))
