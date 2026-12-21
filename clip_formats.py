# SPDX-License-Identifier: GPL-3.0-only
# Portions adapted from CoPanda v3.15.0 (cp-core, cp-win, cp-mac).
# Copyright © 2026 Mario Hidalgo García (rgdevment) and contributors.
# 2026-12-21: adapted fingerprinting, Unicode token boundaries and native
# clipboard representations to Python for EcoPaste exports. See NOTICE.md.
"""Windows and macOS clipboard representations for CoPanda 3.15 (schema 10)."""

import ctypes
import os
import re
import struct
import sys
import unicodedata as ud
from datetime import datetime
from functools import lru_cache
from urllib.parse import quote

from blake3 import blake3
from snowballstemmer.english_stemmer import EnglishStemmer
from snowballstemmer.spanish_stemmer import SpanishStemmer
from xxhash import xxh3_64_intdigest

from language import localize

MiB = 1 << 20
WIDE = "CF_UNICODETEXT"
HTML = "HTML Format"
RTF = "Rich Text Format"
IMAGE = "image/png"
DROP = "CF_HDROP"
EFFECT = "Preferred DropEffect"
MAC_TEXT = "public.utf8-plain-text"
MAC_HTML = "public.html"
MAC_RTF = "public.rtf"
MAC_IMAGE = "public.png"
MAC_FILES = "public.file-url"


class MigrationError(Exception):
    pass


def check(condition, message):
    if not condition:
        raise MigrationError(message)


def stamp(iso):
    dt = datetime.fromisoformat(iso)
    check(dt.tzinfo is not None, "记录时间缺少时区。")
    return int(dt.timestamp() * 1000)


def digest(b):
    return blake3(b).hexdigest()


def fingerprint(formats):
    if WIDE in formats and DROP not in formats:
        mix = b"CF_UNICODETEXT\0" + formats[WIDE][:-2] + b"\0"
    elif MAC_TEXT in formats and MAC_FILES not in formats:
        mix = MAC_TEXT.encode() + b"\0" + formats[MAC_TEXT] + b"\0"
    else:
        mix = b"".join(
            k.encode() + b"\0" + (v[:-2] if k == WIDE else v) + b"\0"
            for k, v in sorted(formats.items())
        )
    n = len(mix)
    if n > 256 * 1024:
        starts = ((n - 4096) * i // 15 for i in range(16))
        mix = struct.pack("<Q", n) + b"".join(mix[i : i + 4096] for i in starts)
    return ctypes.c_int64(xxh3_64_intdigest(mix)).value


def unicode_clip(text):
    check(text and "\0" not in text, "有一条记录缺少纯文本，或正文含有内嵌空字符，已停止。")
    if sys.platform == "darwin":
        return text.encode("utf-8")
    return (text + "\0").encode("utf-16le")


def html_clip(text):
    body = text.replace("\0", "").encode("utf-8")
    start, end = b"<!--StartFragment-->", b"<!--EndFragment-->"
    if body.startswith(b"Version:") and b"<" in body:
        body = body[body.index(b"<") :]
    if sys.platform == "darwin":
        return body
    if start not in body or body.find(end) < body.find(start) + len(start):
        body = b"<html><body>" + start + body + end + b"</body></html>"
    template = (
        b"Version:1.0\r\nStartHTML:%010d\r\nEndHTML:%010d\r\n"
        b"StartFragment:%010d\r\nEndFragment:%010d\r\n"
    )
    offset = len(template % (0, 0, 0, 0))
    left = body.index(start) + len(start)
    right = body.index(end, left)
    header = template % (offset, offset + len(body), offset + left, offset + right)
    return header + body + b"\0"


# Approximate CoPanda's Latin word stems and follow its CJK token boundaries.
LIG = str.maketrans({"ß": "ss", "æ": "ae", "œ": "oe", "ø": "o", "ł": "l", "đ": "d", "þ": "th"})
MARK = re.compile("[\u0300-\u036f\u1ab0-\u1aff\u20d0-\u20ff]")
UNIT = re.compile(
    "[\u1100-\u115f\u3005-\u3007\u303b\u3041-\u3096\u309d-\u309f"
    "\u30a1-\u30fa\u30fc-\u30ff\u3131-\u318e\u31f0-\u31ff\u3400-\u4dbf"
    "\u4e00-\u9fff\ua960-\ua97f\uac00-\ud7a3\uf900-\ufaff\U00020000-\U000323af]"
    "[\u1160-\u11ff\u3099\u309a\ud7b0-\ud7ff]*"
)
STEMMERS = (EnglishStemmer(), SpanishStemmer())


def fold(s):
    return MARK.sub("", ud.normalize("NFKD", s)).lower().translate(LIG)


def searchable(s):
    text = fold(s)
    parts = []
    off = 0
    for m in UNIT.finditer(text):
        if m.start() > off:
            parts.append(text[off : m.start()])
        if parts and not parts[-1][-1].isspace():
            parts.append(" ")
        unit = m.group()
        parts.append(ud.normalize("NFD" if "\u1100" <= unit[0] <= "\u115f" else "NFC", unit))
        off = m.end()
        if off < len(text) and not text[off].isspace():
            parts.append(" ")
    parts.append(text[off:])
    return "".join(parts)


@lru_cache(maxsize=4096)
def word_stems(word):
    return tuple({fold(s.stemWord(w)) for w in {word, fold(word)}} for s in STEMMERS)


def stems(s):
    words = re.findall(r"[^\W_]+", ud.normalize("NFC", s).lower())
    en, es = set(), set()
    for word in words:
        if 3 <= len(word) <= 128 and word.isalpha() and max(word) <= "\u024f":
            a, b = word_stems(word)
            en.update(a)
            es.update(b)
    return " ".join(sorted(en)), " ".join(sorted(es))


def classify(plain, sub):
    if sub in ("url", "email", "color"):
        return "link" if sub == "url" else sub
    simple = plain.strip()
    if re.fullmatch(r"(?i)https?://[^\s]+", simple):
        return "link"
    if re.fullmatch(r"[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}", simple):
        return "email"
    if re.fullmatch(r"(?i)[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}", simple):
        return "uuid"
    if len(simple) > 1 and simple.startswith(("{", "[")) and simple.endswith(("}", "]")):
        import json

        try:
            json.loads(simple)
            return "json"
        except (ValueError, RecursionError):
            pass
    return "text"


def available(path):
    if sys.platform == "darwin":
        # Do not turn Windows paths, URL strings or network paths into local file URLs.
        if (
            not path.startswith("/")
            or path.startswith(("//", "/net/", "/Network/"))
            or "\0" in path
            or ".." in path.split("/")
        ):
            return False
        return os.path.isfile(path) or os.path.isdir(path)
    if not re.match(r"^[A-Za-z]:[\\/]", path) or "\0" in path or ":" in path[2:]:
        return False
    if ctypes.windll.kernel32.GetDriveTypeW(path[:2] + "\\") != 3:
        return False  # avoid probing network or offline drives
    return os.path.exists(path)


def mac_file_format(paths):
    """CoPanda gathers the pasteboard's file URLs in order, one URL per line."""
    urls = []
    for path in paths:
        url = "file://" + quote(path, safe="/")
        if os.path.isdir(path) and not url.endswith("/"):
            url += "/"
        urls.append(url)
    # The first item determines the card kind, even in a mixed selection.
    if urls[0].endswith("/"):
        kind, jobs = "folder", ["folder"]
    else:
        name = paths[0].rsplit("/", 1)[-1]
        ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
        if ext in ("mp3", "m4a", "aac", "wav", "aiff", "aif", "flac", "ogg", "opus", "wma"):
            kind, jobs = "audio", ["thumb", "media"]
        elif ext in ("mp4", "mov", "m4v", "avi", "mkv", "webm", "wmv", "mpg", "mpeg", "flv"):
            kind, jobs = "video", ["thumb", "media"]
        elif ext in (
            "png",
            "jpg",
            "jpeg",
            "gif",
            "webp",
            "heic",
            "heif",
            "tiff",
            "tif",
            "bmp",
            "svg",
            "avif",
            "ico",
        ):
            kind, jobs = "image", ["thumb", "ocr", "media"]
        else:
            kind, jobs = "file", []
    return kind, jobs, "\n".join(urls).encode("utf-8")


def render(row, archive, mode, count):
    mac = sys.platform == "darwin"
    text_format = MAC_TEXT if mac else WIDE
    item_type = row["kind"]
    sub = row["sub_kind"]
    raw = row["content"]
    fmts, meta, jobs = {}, {}, []
    label = []
    nfiles = None
    ocr = None
    if row["group_name"]:
        label.append("[" + row["group_name"] + "]")
    if row["note"]:
        label.append(row["note"])
    if row["is_favorite"]:
        meta["eco-favorite"] = "1"
    if row["is_pinned"]:
        meta["eco-pinned"] = "1"
    if item_type == "text":
        rich = sub in ("html", "rtf")
        plain = row["search_text"] if rich else raw
        check(plain is not None, "富文本没有对应的纯文本，未进行不完整的导入。")
        plain = plain.rstrip("\0")
        kind = classify(plain, sub)
        preview = search = plain
        fmts[text_format] = unicode_clip(plain)
        if rich:
            if not raw.replace("\0", "").strip():
                count["plain_fallback"] += 1
            elif sub == "html":
                fmts[MAC_HTML if mac else HTML] = html_clip(raw)
                count["html"] += 1
            else:
                fmts[MAC_RTF if mac else RTF] = raw.rstrip("\0").encode("utf8") + (
                    b"" if mac else b"\0"
                )
                count["rtf"] += 1
    elif item_type == "image":
        check(re.fullmatch("[0-9a-f]{64}[.]png", raw), "发现不支持的图片文件名。")
        name = "resources/clipboard-images/origin/" + raw[:2] + "/" + raw
        check(name in archive.NameToInfo, "导出包中缺少原图，请重新导出。")
        check(
            archive.getinfo(name).file_size <= 64 * MiB,
            "有原图超过 CoPanda 单个格式的 64 MiB 限制。",
        )
        png = archive.read(name)
        check(
            png.startswith(b"\x89PNG\r\n\x1a\n") and digest(png) == raw[:-4],
            "图片格式或原图摘要校验失败。",
        )
        w, h = struct.unpack(">II", png[16:24])
        meta.update({"pixels-wide": str(w), "pixels-high": str(h)})
        fmts[MAC_IMAGE if mac else IMAGE] = png
        kind = "image"
        preview = search = ""
        ocr = row["search_text"] or None
        jobs = ["thumb", "media"]
        if not ocr:
            jobs.append("ocr")
    elif item_type == "files":
        paths = [p for p in raw.replace("\r\n", "\n").split("\n") if p]
        check(paths and all("\0" not in p for p in paths), "文件列表无效。")
        valid = [p for p in paths if available(p)]
        count["paths"] += len(paths)
        count["accessible"] += len(valid)
        search = "\n".join(paths)
        if valid:
            if mac:
                kind, jobs, fmts[MAC_FILES] = mac_file_format(valid)
            else:
                kind = "folder" if all(os.path.isdir(p) for p in valid) else "file"
                fmts[DROP] = struct.pack("<5I", 20, 0, 0, 0, 1) + (
                    "\0".join(valid) + "\0\0"
                ).encode("utf-16le")
                fmts[EFFECT] = struct.pack("<I", 1)
                jobs = ["thumb"]
            nfiles = len(valid)
            preview = "\n".join(valid)
            count["drops"] += 1
        else:
            preview = search
            kind = "text"
        if len(valid) != len(paths):
            fmts[text_format] = unicode_clip(search)
            if valid:
                label.append(
                    localize(
                        f"仅 {len(valid)}/{len(paths)} 项可用，纯文本含全部路径",
                        f"{len(valid)} of {len(paths)} available. Plain text includes all paths.",
                    )
                )
                count["partial"] += 1
            else:
                label.append(
                    localize(
                        "原路径不可用 · 已保留路径文字", "Paths unavailable · Paths saved as text"
                    )
                )
                count["path_text"] += 1
    else:
        raise MigrationError("未知的剪贴板类型，请检查导出版本。")
    if row["is_sensitive"] or row["group_hidden"]:
        if mode == "mask":
            check(item_type == "text", "含需要遮挡的非文字记录，请改用私密模式或跳过。")
            preview = search = localize("••••  EcoPaste 敏感文本", "••••  Sensitive EcoPaste text")
            label = []
            kind = "text"
        elif mode == "private":
            meta["private"] = "0"  # filled at transaction time
            count["private"] += 1
        elif mode != "normal":
            raise MigrationError("未设置敏感项处理方式。")
    check(
        all(0 < len(b) <= 64 * MiB for b in fmts.values()),
        "有记录超出 CoPanda 单个格式的 64 MiB 上限。",
    )
    app = row["app_name"] or None
    label = " · ".join(label) or None
    created = stamp(row["created_at"])
    modified = max(created, stamp(row["updated_at"]))
    head = preview.encode()[:65536].decode("utf8", "ignore")
    english, spanish = stems("\n".join((head, label or "", ocr or "")))
    fields = {
        "uuid": "eco-" + row["id"],
        "kind": kind,
        "preview_text": head,
        "app_source": app,
        "label": label,
        "created_at": created,
        "modified_at": modified,
        "paste_count": max(0, row["use_count"] - 1),
        "pinned": int(bool(row["is_pinned"] or row["is_favorite"]) and "private" not in meta),
        "content_hash": fingerprint(fmts),
        "search_text": searchable(search),
        "search_label": searchable(label or ""),
        "search_app": fold(app or ""),
        "search_ocr": searchable(ocr or ""),
        "ocr_text": ocr,
        "search_stems_en": english,
        "search_stems_es": spanish,
        "file_count": nfiles,
    }
    return fields, fmts, meta, jobs
