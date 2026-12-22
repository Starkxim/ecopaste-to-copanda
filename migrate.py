# SPDX-License-Identifier: GPL-3.0-only
# CoPanda v3.15.0 storage conventions, Copyright © 2026 Mario Hidalgo García
# (rgdevment) and contributors. Adapted for Python import on 2026-12-21.
# See NOTICE.md for sources, modifications and credits.
"""Convert EcoPaste exports to CoPanda backups or explicitly merge into a live store."""

import json
import os
import re
import shutil
import sqlite3
import struct
import sys
import tempfile
import time
import tomllib
import uuid
import zipfile
from collections import Counter
from contextlib import ExitStack, closing, contextmanager
from datetime import datetime
from pathlib import Path

import backup_schema
from clip_formats import (
    IMAGE,
    MAC_IMAGE,
    MiB,
    MigrationError,
    check,
    digest,
    render,
    word_stems,
)
from language import ERRORS, current, default_lang
from language import localize as L

FORMATS = "SELECT format,size_bytes,inline_data,digest FROM item_formats WHERE item_id=?"
QUERY = """SELECT i.*,a.name AS app_name,g.name AS group_name,g.is_hidden AS group_hidden
           FROM clipboard_items AS i LEFT JOIN clipboard_apps AS a ON a.id=i.source_app_id
           LEFT JOIN clipboard_groups AS g ON g.id=i.group_id
           ORDER BY i.created_at, i.rowid"""
PRIVATE_FOR = {
    "seven-days": "7 天",
    "twelve-hours": "12 小时",
    "until-closed": "最长 12 小时",
    "like-history": "跟随普通历史保留期",
}
MODES = {"skip": "跳过", "mask": "预览遮挡", "private": "私密", "normal": "普通"}


def detect_target():
    if sys.platform == "darwin":
        bases = [Path.home() / "Library/Application Support/CopyPaste"]
    else:
        bases = [Path.home() / ".copanda"]
        if os.environ.get("LOCALAPPDATA"):
            bases.append(Path(os.environ["LOCALAPPDATA"]) / "CopyPaste")
    for base in bases:
        mark = base / "lives-in.txt"
        if mark.is_file():
            path = Path(mark.read_text(encoding="utf-8-sig").strip())
            if path.is_absolute():
                return str(path)
        if (base / "history.db").is_file():
            return str(base)
    return ""


def now_ms():
    return time.time_ns() // 1000000


def single(db, sql, args=()):
    return db.execute(sql, args).fetchone()[0]


def connect(path, write=False):
    return sqlite3.connect(
        path.resolve().as_uri() + ("?mode=rw" if write else "?mode=ro"),
        uri=True,
        timeout=8,
        isolation_level=None,
    )


def verified(db, fts=False):
    check(single(db, "PRAGMA integrity_check") == "ok", "数据库完整性校验失败。")
    check(not db.execute("PRAGMA foreign_key_check").fetchone(), "数据库关联校验失败。")
    if fts:
        db.execute("INSERT INTO items_fts(items_fts,rank) VALUES('integrity-check',1)")


def target_ok(db):
    check(
        single(db, "PRAGMA user_version") == 10,
        "仅支持 CoPanda 数据库版本 10（已验证 CoPanda 3.15.0），请核对软件版本。",
    )
    objects = {s for (s,) in db.execute("SELECT name FROM sqlite_master")}
    check(
        {
            "items",
            "item_formats",
            "item_meta",
            "pending_work",
            "items_fts",
            "items_ai",
            "items_ad",
            "items_au",
            "store_passes",
        }
        <= objects
        and "backup_note" not in objects,
        "请选择 CoPanda 正在使用的数据目录，不能选择备份文件。",
    )
    check(
        db.execute(
            "SELECT COUNT(*) FROM store_passes WHERE name='plain-text-alone-is-identity'"
        ).fetchone()[0],
        "CoPanda 的初始化尚未完成或版本不兼容。请先运行 3.15.0。",
    )
    verified(db)


def load_eco(z, db):
    check(len(z.namelist()) == len(z.NameToInfo), "备份含重名文件，请重新导出。")
    check(
        "manifest.json" in z.NameToInfo
        and z.getinfo("manifest.json").file_size < MiB
        and not any(m.flag_bits & 1 for m in z.infolist()),
        "请使用未加密的 EcoPaste 原始备份包。",
    )
    manifest = json.loads(z.read("manifest.json"))
    check(
        manifest.get("encryption") == "none"
        and manifest.get("appName") == "EcoPaste"
        and (
            (
                manifest.get("formatVersion") == 1
                and manifest.get("platform") in ("windows", "macos")
            )
            or (manifest.get("formatVersion") == 2 and manifest.get("platform") in (None, "macos"))
        ),
        "需要未加密的 EcoPaste 备份（格式版本 1 或 2）。",
    )
    entry = "db/clipboard.db"
    check(
        entry in z.NameToInfo and z.getinfo(entry).file_size <= 1024 * MiB,
        "未找到 clipboard.db，或该库超过向导的 1 GiB 内存读取上限。",
    )
    check(
        not any(i.filename.startswith(entry + "-wal") and i.file_size for i in z.infolist()),
        "备份含未合并的数据库日志，请通过 EcoPaste 重新导出。",
    )
    data = bytearray(z.read(entry))
    check(data.startswith(b"SQLite format 3\0"), "源数据库不可识别。")
    data[18:20] = b"\1\1"  # In-memory duplicate of a standalone database cannot use WAL.
    db.deserialize(data)
    db.row_factory = sqlite3.Row
    db.executescript("PRAGMA trusted_schema=OFF; PRAGMA query_only=ON; PRAGMA temp_store=MEMORY;")
    check(single(db, "PRAGMA quick_check") == "ok", "源数据库完整性校验失败。")
    counts = Counter(dict(db.execute("SELECT kind,COUNT(*) FROM clipboard_items GROUP BY kind")))
    check(
        set(counts) <= {"text", "image", "files"}
        and sum(counts.values()) == manifest.get("itemCount")
        and all(counts[k] == manifest.get(k + "Count") for k in ["text", "image", "files"]),
        "备份清单与数据库记录数不一致，或有未知类型。",
    )
    columns = {c[1] for c in db.execute("PRAGMA table_info(clipboard_groups)")}
    has_hidden = "is_hidden" in columns
    check(has_hidden or manifest["formatVersion"] == 2, "源数据库不可识别。")
    return counts, QUERY if has_hidden else QUERY.replace("g.is_hidden", "0")


def blob_path(root, key):
    check(re.fullmatch("[0-9a-f]{64}", key), "CoPanda 附件摘要格式无效。")
    out = root / "blobs" / key[:2] / key[2:4] / key
    check(out.resolve().is_relative_to(root), "发现了指向数据目录之外的附件路径。")
    return out


def backup(db, root, progress):
    progress(
        L(
            "备份迁移前的 CoPanda 数据库及原有附件…",
            "Backing up existing non-private history and attachments…",
        )
    )
    # A short write reservation on the other connection keeps the snapshot consistent.
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
    dest = root / "EcoPaste-Rollback" / stamp
    check(dest.resolve().is_relative_to(root), "回滚备份目录不能重定向到其他位置。")
    dest.mkdir(mode=0o700, parents=True)
    if single(db, "SELECT count(*) FROM item_meta WHERE key='private'"):
        # Never let an expiring private row live indefinitely in another backup.
        with closing(sqlite3.connect(":memory:")) as temp:
            db.backup(temp)
            temp.executescript("""PRAGMA foreign_keys=ON;
                PRAGMA secure_delete=ON;
                PRAGMA temp_store=MEMORY;
                DELETE FROM items WHERE id IN (SELECT item_id FROM item_meta WHERE key='private');
                INSERT INTO items_fts(items_fts) VALUES('rebuild');""")
            temp.execute("VACUUM INTO ?", (str(dest / "history.db"),))
    else:
        with closing(sqlite3.connect(dest / "history.db")) as copy:
            db.backup(copy)
    with closing(sqlite3.connect(dest / "history.db")) as b:
        b.execute("PRAGMA journal_mode=DELETE")
        verified(b)
        for (key,) in b.execute(
            "SELECT DISTINCT digest FROM item_formats WHERE digest IS NOT NULL"
        ):
            original = blob_path(root, key)
            check(original.is_file(), "原 CoPanda 库已有缺失附件，请先核查，未写入。")
            copied = blob_path(dest, key)
            copied.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original, copied)
            check(digest(copied.read_bytes()) == key, "原 CoPanda 的附件备份校验失败。")
    (dest / "complete.txt").write_text(
        "Before EcoPaste import. Contains history.db and referenced blobs. Private items excluded.\n",
        encoding="utf-8",
    )
    return dest


def blob_put(root, key, data, made):
    dst = blob_path(root, key)
    if dst.exists():
        check(digest(dst.read_bytes()) == key, "同名附件已存在且校验失败，未覆盖。")
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dst.parent, delete=False, suffix=".partial") as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        if os.name == "nt":
            tmp.rename(dst)
        else:
            os.link(tmp, dst)
        made.append(dst)
    finally:
        tmp.unlink(missing_ok=True)
    check(digest(dst.read_bytes()) == key, "新附件落盘校验失败。")


def plan_source(eco, z, db, counts, mode, progress, query, kinds, favorites_only):
    stats, items, blobs = Counter(), [], {}
    total = sum(counts.values())
    for n, r in enumerate(eco.execute(query), 1):
        if n % 40 == 0 or n in (1, total):
            progress(
                L("校验记录并转换 剪贴板格式…", "Converting clipboard formats…")
                + f"  {n} / {total}"
            )
        check(re.fullmatch("[a-zA-Z0-9_-]{1,128}", r["id"] or ""), "发现异常的源记录标识。")
        if r["kind"] not in kinds or (favorites_only and not (r["is_favorite"] or r["is_pinned"])):
            stats["filtered"] += 1
            continue
        if r["is_sensitive"] or r["group_hidden"]:
            stats["sensitive"] += 1
            if mode == "skip":
                stats["skipped"] += 1
                continue
        if db is not None:
            found = db.execute(
                "SELECT deleted_at FROM items WHERE uuid=?", ("eco-" + r["id"],)
            ).fetchone()
            if found:
                stats["deleted" if found[0] is not None else "prior"] += 1
                continue
        fields, fmts, meta, jobs = render(r, z, mode, stats)
        packed = {}
        for name, data in fmts.items():
            size = len(data)
            stats["bytes"] += size
            if name in (IMAGE, MAC_IMAGE) or size > 65536:
                key = digest(data)
                # Re-read larger PNGs from the ZIP during commit, to bound memory.
                blobs[key] = (
                    "resources/clipboard-images/origin/" + key[:2] + "/" + key + ".png"
                    if name in (IMAGE, MAC_IMAGE)
                    else data
                )
                packed[name] = (size, None, key)
            else:
                packed[name] = (size, data, None)
        items.append((fields, packed, meta, jobs))
    check(
        len(items) + stats["prior"] + stats["deleted"] + stats["skipped"] + stats["filtered"]
        == total,
        "记录数核对失败。",
    )
    return items, blobs, stats


def insert_and_verify(db, items, at):
    before = single(db, "SELECT COUNT(*) FROM items")
    for fields, packed, meta, jobs in items:
        vals = dict(fields, updated_at=at)
        cols = ",".join(vals)
        values = ",".join("?" for _ in vals)
        i = db.execute(
            f"INSERT INTO items ({cols}) VALUES ({values})", tuple(vals.values())
        ).lastrowid
        db.executemany(
            "INSERT INTO item_formats(item_id,format,size_bytes,inline_data,digest) VALUES (?,?,?,?,?)",
            [(i, k, *v) for k, v in packed.items()],
        )
        actual_meta = {k: (str(at) if k == "private" else v) for k, v in meta.items()}
        db.executemany(
            "INSERT INTO item_meta(item_id,key,value) VALUES (?,?,?)",
            [(i, k, v) for k, v in actual_meta.items()],
        )
        db.executemany("INSERT INTO pending_work(item_id,job) VALUES (?,?)", [(i, j) for j in jobs])
        check(
            db.execute(f"SELECT {cols} FROM items WHERE id=?", (i,)).fetchone()
            == tuple(vals.values())
            and {k: (size, data, h) for k, size, data, h in db.execute(FORMATS, (i,))} == packed
            and dict(db.execute("SELECT key,value FROM item_meta WHERE item_id=?", (i,)))
            == actual_meta,
            "逐条回读校验失败。",
        )
    check(single(db, "SELECT COUNT(*) FROM items") == before + len(items), "目标数量校验失败。")
    verified(db, True)


def check_limits(db, config, items, stats):
    days = config.get("keeps-days", 30)
    if days:
        old = sum(
            1
            for f, *_ in items
            if not f["pinned"] and f["modified_at"] <= now_ms() - days * 86400000
        )
        check(
            not old,
            L(
                f"当前只保留 {days} 天，{old} 条旧记录会被自动清理。请先在 CoPanda 设置中改为永久保留，再预检。",
                f"The {days}-day retention policy would remove {old} items. Choose Forever in CoPanda and preview again.",
            ),
        )
    quota = config.get("images-quota-mb", 5120)
    used = single(
        db,
        """SELECT coalesce(sum(f.size_bytes),0) FROM item_formats f JOIN items i
                    ON i.id=f.item_id WHERE i.deleted_at IS NULL
                    AND (f.digest IS NOT NULL OR f.inline_data IS NOT NULL)""",
    )
    check(
        not quota or used + stats["bytes"] <= quota * MiB,
        "迁移后的历史将超出容量限制。请先在 CoPanda 中调大容量或改为不限。",
    )
    if stats["private"]:
        check(config.get("private-for", "twelve-hours") in PRIVATE_FOR, "未知私密记录保留期。")


def summary(counts, stats, added, old, mode, cfg, apply, dest, at):
    s = stats
    if current.get() == "en":
        title = "Migration complete" if apply else "Preview passed"
        lines = [
            f"{title} · {sum(counts.values())} source items ({counts['text']} text, {counts['image']} images, {counts['files']} file groups).",
            f"CoPanda: {old} original, {added} {'added' if apply else 'to add'}, {old + added} total.",
            f"Filtered out: {s['filtered']}. Already imported: {s['prior']}. Deleted IDs: {s['deleted']}. Skipped sensitive: {s['skipped']}.",
            f"HTML: {s['html']}. RTF: {s['rtf']}. Plain-text fallbacks: {s['plain_fallback']}.",
            f"Available paths: {s['accessible']}/{s['paths']}. File groups: {s['drops']} ({s['partial']} partial). Paths only: {s['path_text']}.",
            f"Sensitive or hidden in selection: {s['sensitive']}. Policy: {mode}.",
        ]
        if s["private"]:
            span = cfg.get("private-for", "twelve-hours")
            duration = {
                "seven-days": "7 days",
                "twelve-hours": "12 hours",
                "until-closed": "up to 12 hours",
                "like-history": "same as regular history",
            }[span]
            lines.append(f"Private items: {s['private']}. Retention: {duration}.")
        if dest:
            lines.append("Recovery copy (non-private history only):\n" + str(dest))
        elif not added:
            lines.append("No new items. No history changes.")
        elif not apply:
            lines.append(
                "No history changes. Applying creates an EcoPaste-Rollback snapshot without private entries."
            )
        return "\n".join(lines)
    title = "迁移完成" if apply else "副本验证通过"
    how = "已新增" if apply else "预计新增"
    lines = [
        f"{title}  ·  EcoPaste 共 {sum(counts.values())} 条，文本 {counts['text']}，图片 {counts['image']}，文件组 {counts['files']}。",
        f"CoPanda 原有 {old} 条，{how} {added} 条，合计 {old + added} 条。",
        f"未选中 {s['filtered']} 条，已迁移过 {s['prior']} 条，曾删除 {s['deleted']} 条，主动跳过 {s['skipped']} 条。",
        f"新增富文本 HTML {s['html']} 条，RTF {s['rtf']} 条。富文本为空转纯文本 {s['plain_fallback']} 条。",
        f"可用路径 {s['accessible']}/{s['paths']} 个。可粘贴文件 {s['drops']} 组（部分可用 {s['partial']} 组），仅路径文字 {s['path_text']} 组。",
    ]
    status = f"共 {s['sensitive']} 条敏感或隐藏记录。处理方式为{MODES[mode]}。"
    if s["private"]:
        span = cfg.get("private-for", "twelve-hours")
        status += f"新增私密 {s['private']} 条，保留期为{PRIVATE_FOR[span]}。"
        if apply and span == "seven-days":
            status += (
                "到期时间约为 "
                + datetime.fromtimestamp(at / 1000 + 604800).strftime("%Y-%m-%d %H:%M")
                + "。"
            )
    lines.append(status)
    if dest:
        lines.append("回滚副本保存在\n" + str(dest))
    elif not added:
        lines.append("无新增记录，未写入目标库。")
    elif not apply:
        lines.append(
            "未写入目标库。正式迁移会在目标目录的 EcoPaste-Rollback 文件夹内建立回滚副本。"
        )
    return "\n".join(lines)


def execute(source, target, mode, apply, progress, kinds, favorites_only):
    check(mode in MODES, "请选择敏感记录处理方式。")
    check(source and target, "还未选择备份和目标目录。")
    root = Path(target).resolve()
    path = root / "history.db"
    conf = root / "config.toml"
    check(
        path.is_file() and conf.is_file() and path.resolve().parent == root,
        "CoPanda 目录应当包含 history.db 和 config.toml，请先启动一次 CoPanda。",
    )
    check(
        Path(source).is_file() and zipfile.is_zipfile(source), "请选择未加密的 .ecopastebak 文件。"
    )
    progress(L("只读核验导出清单、源库和目标库…", "Checking the manifest, source and destination…"))
    with ExitStack() as stack:
        z = stack.enter_context(zipfile.ZipFile(source))
        eco = stack.enter_context(closing(sqlite3.connect(":memory:")))
        counts, query = load_eco(z, eco)
        reader = stack.enter_context(closing(connect(path)))
        target_ok(reader)
        config = tomllib.loads(conf.read_text(encoding="utf-8-sig"))
        old = single(reader, "SELECT count(*) FROM items WHERE deleted_at IS NULL")
        items, blobs, stats = plan_source(
            eco, z, reader, counts, mode, progress, query, kinds, favorites_only
        )
        at = now_ms()
        dest = None
        if items:
            check_limits(reader, config, items, stats)
            progress(
                L(
                    "在数据库副本中试写，逐条校验记录、格式和全文索引…",
                    "Rehearsing the merge on an in-memory copy and verifying the search index…",
                )
            )
            with closing(sqlite3.connect(":memory:", isolation_level=None)) as test:
                reader.backup(test)
                test.executescript("PRAGMA foreign_keys=ON; PRAGMA temp_store=MEMORY; BEGIN;")
                insert_and_verify(test, items, at)
                test.rollback()
        if apply and items:
            size = single(
                reader, "SELECT page_count*page_size FROM pragma_page_count(),pragma_page_size()"
            )
            to_save = single(
                reader,
                "SELECT COALESCE(SUM(size_bytes),0) FROM item_formats WHERE digest IS NOT NULL",
            )
            check(
                shutil.disk_usage(root).free > size * 2 + to_save + stats["bytes"] * 2 + 32 * MiB,
                "磁盘空间不足，请为回滚备份和新增内容腾出空间。",
            )
            db = stack.enter_context(closing(connect(path, True)))
            db.executescript(
                "PRAGMA foreign_keys=ON; PRAGMA synchronous=FULL; PRAGMA temp_store=MEMORY; BEGIN IMMEDIATE;"
            )
            made = []
            try:
                old = single(db, "SELECT count(*) FROM items WHERE deleted_at IS NULL")
                check(
                    tomllib.loads(conf.read_text(encoding="utf-8-sig")) == config,
                    "设置刚刚变动，请重新预检。",
                )
                check_limits(db, config, items, stats)
                dest = backup(reader, root, progress)
                for n, (key, ref) in enumerate(blobs.items(), 1):
                    if n % 10 == 0 or n in (1, len(blobs)):
                        progress(
                            L("写入并回读校验附件…", "Writing and verifying attachments…")
                            + f"  {n} / {len(blobs)}"
                        )
                    blob_put(root, key, z.read(ref) if isinstance(ref, str) else ref, made)
                progress(
                    L(
                        "合并记录并检查全文索引、附件以及数据库完整性…",
                        "Merging items and verifying the database and search index…",
                    )
                )
                at = now_ms()
                insert_and_verify(db, items, at)
                db.commit()
            except BaseException:
                if db.in_transaction:
                    for p in made:
                        try:
                            if not reader.execute(
                                "SELECT 1 FROM item_formats WHERE digest=? LIMIT 1", (p.name,)
                            ).fetchone():
                                p.unlink(missing_ok=True)
                        except (OSError, sqlite3.Error):
                            pass
                    db.rollback()
                raise
        return summary(counts, stats, len(items), old, mode, config, apply, dest, at)


def _new_destination(source, output):
    src = Path(source)
    dest = src.with_suffix(".cpbackup") if output is None else Path(output)
    check(
        dest.suffix.lower() == ".cpbackup"
        and dest.parent.is_dir()
        and not (os.name == "nt" and os.path.isreserved(dest)),
        L(
            "请在已有目录中指定新的 .cpbackup 文件。",
            "Choose a new .cpbackup file in an existing folder.",
        ),
    )
    check(
        not os.path.lexists(dest),
        L("输出文件已存在。请换一个文件名。", "Output already exists. Choose another file name."),
    )
    return dest.absolute()


@contextmanager
def _staged_output(dest):
    # Stay on the output volume. Never open the chosen path for writing. A competing
    # creator must win even if it arrives after the preview or while we are exporting.
    with tempfile.TemporaryDirectory(prefix=".ecopaste-", dir=dest.parent) as folder:
        pending = Path(folder) / "backup.partial"
        pending.touch(mode=0o600, exist_ok=False)
        yield pending
        try:
            if os.name == "nt":
                pending.rename(dest)  # Windows rename fails if the destination exists.
            else:
                os.link(pending, dest)  # POSIX rename could overwrite the destination.
        except FileExistsError as exc:
            raise MigrationError(
                L(
                    "输出文件已存在。请换一个文件名。",
                    "Output already exists. Choose another file name.",
                )
            ) from exc


def _verify_package(db, expected, blobs):
    verified(db)
    check(
        dict(db.execute("SELECT key,value FROM backup_note")) == expected
        and single(db, "PRAGMA user_version") == int(expected["schema"])
        and single(db, "SELECT count(*) FROM items") == int(expected["items"])
        and not db.execute("SELECT 1 FROM item_meta WHERE key='private' LIMIT 1").fetchone()
        and not db.execute("SELECT 1 FROM items WHERE deleted_at IS NOT NULL LIMIT 1").fetchone(),
        L("备份清单校验失败。", "Backup manifest verification failed."),
    )
    bad_blob = L("备份中的附件校验失败。", "Backup attachment verification failed.")
    check(single(db, "SELECT count(*) FROM backup_blobs") == len(blobs), bad_blob)
    check(
        not db.execute("""
            SELECT 1 FROM item_formats f LEFT JOIN backup_blobs b ON b.digest=f.digest
            WHERE (f.digest IS NOT NULL AND (b.bytes IS NULL OR length(b.bytes)<>f.size_bytes))
               OR (f.digest IS NULL AND (f.inline_data IS NULL OR length(f.inline_data)<>f.size_bytes))
            LIMIT 1
        """).fetchone(),
        bad_blob,
    )
    for key, data in db.execute("SELECT digest,bytes FROM backup_blobs"):
        check(key in blobs and digest(data) == key, bad_blob)


def _write_package(db, z, items, blobs, progress):
    at = now_ms()
    note = {
        "format": str(backup_schema.FORMAT),
        "schema": str(backup_schema.SCHEMA),
        "written_at": str(at),
        "items": str(len(items)),
        "platform": "macos" if sys.platform == "darwin" else "windows",
    }
    db.executescript(backup_schema.DDL)
    passes = ("provenance-left-out-of-identity", "plain-text-alone-is-identity")
    db.executemany("INSERT INTO store_passes VALUES (?,?)", [(p, at) for p in passes])
    insert_and_verify(db, items, at)
    db.executemany("INSERT INTO backup_note VALUES (?,?)", note.items())
    for n, (key, ref) in enumerate(blobs.items(), 1):
        if n % 10 == 0 or n in (1, len(blobs)):
            progress(L("写入附件", "Writing attachments") + f"  {n} / {len(blobs)}")
        data = z.read(ref) if isinstance(ref, str) else ref
        check(digest(data) == key, L("附件内容已改变。", "An attachment has changed."))
        db.execute("INSERT INTO backup_blobs VALUES (?,?)", (key, data))
    db.commit()
    return note


def _export(source, output, mode, apply, progress, kinds, favorites_only):
    check(
        mode in ("skip", "normal"),
        L("备份仅支持跳过敏感项或按普通记录导出。", "Backups only support skip or normal."),
    )
    check(
        source and Path(source).is_file() and zipfile.is_zipfile(source),
        "请选择未加密的 .ecopastebak 文件。",
    )
    dest = _new_destination(source, output)
    progress(L("正在核验 EcoPaste 导出包…", "Checking the EcoPaste export…"))
    with zipfile.ZipFile(source) as z:
        with closing(sqlite3.connect(":memory:")) as eco:
            counts, query = load_eco(z, eco)
            items, blobs, stats = plan_source(
                eco, z, None, counts, mode, progress, query, kinds, favorites_only
            )
        check(
            items,
            L(
                f"筛选后没有可导出的记录，已跳过 {stats['skipped']} 条敏感或隐藏项。未创建文件。",
                f"No items selected. Skipped {stats['skipped']} sensitive or hidden items. No file created.",
            ),
        )
        progress(
            L(
                "正在验证记录、附件清单和搜索索引…",
                "Verifying items, attachment references and search index…",
            )
        )
        if apply:
            with _staged_output(dest) as pending:
                with closing(connect(pending, True)) as db:
                    note = _write_package(db, z, items, blobs, progress)
                progress(L("回读校验备份文件…", "Reading back and verifying the backup…"))
                with closing(connect(pending)) as db:
                    _verify_package(db, note, blobs)
        else:
            # Rehearse the same row writes and FTS checks in memory. Images were
            # already hashed while planning. Keep only references during preview.
            with closing(sqlite3.connect(":memory:")) as db:
                db.executescript(backup_schema.DDL)
                insert_and_verify(db, items, now_ms())
                db.rollback()
    return _export_report(dest, counts, stats, items, mode, apply)


def _export_report(dest, counts, s, items, mode, apply):
    chosen = Counter(
        "files" if fields["file_count"] else "image" if fields["kind"] == "image" else "text"
        for fields, *_ in items
    )
    title = (
        L("备份已创建", "Backup created")
        if apply
        else L("预检通过，未创建文件", "Preview passed. No file created")
    )
    lines = [
        f"{title}\n{dest}",
        L(
            f"源记录 {sum(counts.values())} 条，选入备份 {len(items)} 条，固定 {sum(f['pinned'] for f, *_ in items)} 条。",
            f"Source items: {sum(counts.values())}. In backup: {len(items)}. Pinned: {sum(f['pinned'] for f, *_ in items)}.",
        ),
        L(
            f"文本 {chosen['text']}，图片 {chosen['image']}，文件组 {chosen['files']}。仅保留路径文字 {s['path_text']} 组。",
            f"Text: {chosen['text']}. Images: {chosen['image']}. File groups: {chosen['files']}. Paths saved as text only: {s['path_text']}.",
        ),
        L(
            f"筛掉 {s['filtered']} 条，范围内敏感或隐藏项 {s['sensitive']} 条，已跳过 {s['skipped']} 条。可用路径 {s['accessible']}/{s['paths']}。",
            f"Filtered out: {s['filtered']}. Sensitive or hidden: {s['sensitive']}. Skipped: {s['skipped']}. Available paths: {s['accessible']}/{s['paths']}.",
        ),
    ]
    if mode == "normal" and s["sensitive"]:
        lines.append(
            L(
                "警告：敏感或隐藏内容按普通明文记录保存。",
                "Warning! Sensitive or hidden items are included as regular, readable entries.",
            )
        )
    lines.extend(
        [
            L(
                "备份未加密。请妥善保管，导入前检查历史保留期和容量。",
                "Unencrypted. Keep the file private. Check retention and capacity before importing.",
            ),
            L(
                "CoPanda 按内容去重，同内容的已有私密记录可能变成普通记录。",
                "CoPanda may merge duplicates and make matching private items regular.",
            ),
        ]
    )
    if apply:
        lines.insert(
            1,
            L(
                "请先备份 CoPanda，再到「设置 → 备份 → 选择文件…」导入。",
                "Back up CoPanda first, then import via Settings → Backup → Choose a file…",
            ),
        )
    return "\n".join(lines)


KINDS = frozenset({"text", "image", "files"})


def run(
    source,
    target,
    mode="private",
    apply=False,
    progress=lambda message: None,
    *,
    lang=None,
    kinds=None,
    favorites_only=False,
):
    """Advanced, backwards-compatible API for direct imports only."""
    return _checked(execute, source, target, mode, apply, progress, lang, kinds, favorites_only)


def export_backup(
    source,
    output=None,
    mode="skip",
    apply=False,
    progress=lambda message: None,
    *,
    lang=None,
    kinds=None,
    favorites_only=False,
):
    """Preview or create a new .cpbackup without locating or opening any installed store."""
    return _checked(_export, source, output, mode, apply, progress, lang, kinds, favorites_only)


def _checked(action, source, target, mode, apply, progress, lang, kinds, favorites_only):
    token = current.set(lang or default_lang())
    try:
        selected = KINDS if kinds is None else frozenset(kinds)
        check(
            selected and selected <= KINDS,
            L("请至少选择一种有效的记录类型。", "Select at least one valid item type."),
        )
        return action(source, target, mode, apply, progress, selected, favorites_only)
    except MigrationError as e:
        if current.get() == "en" and str(e) in ERRORS:
            raise MigrationError(ERRORS[str(e)]) from e
        raise
    except (
        zipfile.BadZipFile,
        struct.error,
        KeyError,
        ValueError,
        UnicodeError,
        RuntimeError,
        TypeError,
        AttributeError,
        OverflowError,
    ) as e:
        raise MigrationError(
            L(
                "无法解析导出包或配置。错误类型为 ",
                "Cannot read the backup or configuration. Error type: ",
            )
            + type(e).__name__
        ) from e
    except sqlite3.Error as e:
        if action is _export:
            raise MigrationError(
                L(
                    "备份生成或校验失败。错误代码为 ",
                    "Backup creation or validation failed. Error: ",
                )
                + getattr(e, "sqlite_errorname", type(e).__name__)
            ) from e
        raise MigrationError(
            L(
                "数据库校验或写入失败。请确认版本，退出 CoPanda 后重试。错误代码为 ",
                "Database check or write failed. Check versions and quit CoPanda before retrying. Error: ",
            )
            + getattr(e, "sqlite_errorname", type(e).__name__)
        ) from e
    except OSError as e:
        raise MigrationError(
            L(
                "文件读写失败，请检查权限、文件路径和磁盘空间。系统错误代码为 ",
                "Check file permissions, paths and free space. OS error: ",
            )
            + str(getattr(e, "winerror", e.errno))
        ) from e
    finally:
        current.reset(token)
        word_stems.cache_clear()
