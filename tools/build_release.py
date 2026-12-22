# SPDX-License-Identifier: GPL-3.0-only
"""Build with the current runner's native architecture, then exercise the product."""

import ast
import os
import platform
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
NAME = "EcoPasteToCoPanda"
MAC = sys.platform == "darwin"


def call(*args, timeout=300, **kw):
    subprocess.run(list(map(str, args)), check=True, timeout=timeout, **kw)


def smoke(binary):
    from test_migrate import TARGET, write_export

    for lang in ("en", "zh"):
        call(binary, "--smoke-ui", "--lang", lang, timeout=60)
    with tempfile.TemporaryDirectory(prefix="Migration 测试 ") as folder:
        root = Path(folder)
        src = root / "example.ecopastebak"
        write_export(src)
        output = src.with_suffix(".cpbackup")
        call(binary, src, "--lang", "zh")
        assert not output.exists()
        call(binary, src, "--apply", "--lang", "en")
        assert output.is_file() and not (root / "history.db").exists()
        with closing(sqlite3.connect(output.as_uri() + "?mode=ro", uri=True)) as db:
            note = dict(db.execute("SELECT key,value FROM backup_note"))
            assert note["format"] == "1" and note["schema"] == "10"
            assert note["platform"] == ("macos" if MAC else "windows")
            assert note["items"] == "4"
            assert db.execute("SELECT count(*) FROM backup_blobs").fetchone() == (1,)
            assert db.execute("SELECT 1 FROM items WHERE uuid='eco-limited'").fetchone() is None
            assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        (root / "config.toml").write_text("keeps-days = 0\n", encoding="utf8")
        with closing(sqlite3.connect(root / "history.db")) as db:
            db.executescript(TARGET)
        for opts, expected in [
            ((), 0),
            (("--apply", "--favorites-only"), 1),
            (("--apply",), 5),
            (("--apply",), 5),
        ]:
            call(binary, src, "--direct", "--target", root, "--lang", "en", *opts, timeout=90)
            with closing(sqlite3.connect(root / "history.db")) as db:
                actual = db.execute(
                    "SELECT count(*) FROM items WHERE uuid LIKE 'eco-%'"
                ).fetchone()[0]
                assert actual == expected, (actual, expected)
                assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
                if expected == 5:
                    text = "public.utf8-plain-text" if MAC else "CF_UNICODETEXT"
                    count = db.execute(
                        """SELECT count(*) FROM items JOIN item_formats
                        ON id=item_id WHERE format=? AND uuid LIKE 'eco-%'""",
                        (text,),
                    ).fetchone()[0]
                    assert count == 4, count
                    assert len(list((root / "blobs").glob("*/*/*"))) == 1
    print("Native app passed both UI launches, .cpbackup preview/export and direct merge/repeat.")


def audit_windows():
    pkg = ast.literal_eval((ROOT / "build" / NAME / "PKG-00.toc").read_text(encoding="utf8"))
    trusted = [Path(x).resolve() for x in (sys.prefix, sys.base_prefix)]
    for name, source, kind in pkg[2]:
        if kind not in ("BINARY", "EXTENSION"):
            continue
        if Path(name).name.lower().startswith(("api-ms-win-", "ucrtbase.")):
            raise RuntimeError(f"Unexpected UCRT payload: {name}")
        if not any(Path(source).resolve().is_relative_to(base) for base in trusted):
            raise RuntimeError(f"Unreviewed Windows library origin: {name}")
    print("All native Windows dependencies came from the Python installation.")


def build(target):
    os.chdir(ROOT)
    arch = platform.machine().lower()
    expected = "macOS-arm64" if MAC and arch == "arm64" else "macOS-x64" if MAC else "Windows-x64"
    if (
        sys.platform not in ("darwin", "win32")
        or expected != target
        or arch not in ("amd64", "arm64", "x86_64")
    ):
        raise SystemExit(f"Build this target on a matching native runner: {target}, {arch}")
    out = ROOT / "release"
    out.mkdir(exist_ok=True)
    dist = ROOT / "dist"
    notices = dist / "THIRD-PARTY.txt"
    assert notices.stat().st_size > 100000
    args = (
        [
            "--onedir",
            "--osx-bundle-identifier",
            "io.github.starkxim.ecopaste-to-copanda",
            "--target-architecture",
            arch,
        ]
        if MAC
        else ["--onefile"]
    )
    env = os.environ.copy()
    if not MAC:
        env["PATH"] = os.pathsep.join(
            map(
                str,
                [
                    sys.prefix,
                    Path(sys.prefix) / "Scripts",
                    sys.base_prefix,
                    Path(sys.base_prefix) / "DLLs",
                    Path(env["SYSTEMROOT"]) / "System32",
                    env["SYSTEMROOT"],
                ],
            )
        )
    call(
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--noupx",
        "--name",
        NAME,
        *args,
        "main.py",
        env=env,
    )
    archive = out / (NAME + "-" + target + ".zip")
    with tempfile.TemporaryDirectory() as folder:
        stage = Path(folder) / NAME
        stage.mkdir()
        for doc in [
            "LICENSE",
            "NOTICE.md",
            "BUILD.md",
            "README.md",
            "README.zh-CN.md",
            "AGENT.md",
            "AGENT.zh-CN.md",
        ]:
            shutil.copyfile(ROOT / doc, stage / doc)
        shutil.copyfile(notices, stage / notices.name)
        if MAC:
            app = stage / (NAME + ".app")
            call("ditto", dist / app.name, app)
            call("codesign", "--force", "--deep", "--sign", "-", app)
            call("codesign", "--verify", "--deep", "--strict", "--verbose", app)
            exe = app / "Contents" / "MacOS" / NAME
            call("file", exe)
            smoke(exe)
            call("ditto", "-c", "-k", "--keepParent", stage, archive)
        else:
            audit_windows()
            exe = stage / (NAME + ".exe")
            shutil.copy2(dist / exe.name, exe)
            smoke(exe)
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
                for f in stage.iterdir():
                    z.write(f, NAME + "/" + f.name)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert z.read(NAME + "/THIRD-PARTY.txt") == notices.read_bytes()
    print("Verified", archive.name, archive.stat().st_size)


if __name__ == "__main__":
    build(sys.argv[1])
