# SPDX-License-Identifier: GPL-3.0-only
"""Localize status messages in the thread performing the migration."""

import ctypes
import locale
import subprocess
import sys
from contextvars import ContextVar

current = ContextVar("migration_language", default="en")


def default_lang():
    try:
        if sys.platform == "win32":
            return (
                "zh" if (ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF) == 4 else "en"
            )
        name = locale.getlocale()[0] or ""
        if sys.platform == "darwin":
            result = subprocess.run(
                ["/usr/bin/defaults", "read", "-g", "AppleLanguages"],
                capture_output=True,
                text=True,
                timeout=2,
                check=False,
            )
            if result.returncode == 0 and result.stdout.strip():
                name = result.stdout.strip().lstrip('( \r\n\t"')
        return "zh" if name.lower().startswith("zh") else "en"
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired):
        return "en"


def localize(zh, en):
    return zh if current.get() == "zh" else en


# Errors are intentionally content-free. Never show text from untrusted records.
ERRORS = {
    "记录时间缺少时区。": "A timestamp is missing its time zone.",
    "有一条记录缺少纯文本，或正文含有内嵌空字符，已停止。": "Missing plain text or an embedded NUL in an item.",
    "富文本没有对应的纯文本，未进行不完整的导入。": "Rich text has no plain-text fallback. Import stopped.",
    "发现不支持的图片文件名。": "Unrecognized image name in backup.",
    "导出包中缺少原图，请重新导出。": "Image missing. Export the EcoPaste backup again.",
    "有原图超过 CoPanda 单个格式的 64 MiB 限制。": "An image exceeds CoPanda's 64 MiB limit.",
    "图片格式或原图摘要校验失败。": "Image format or digest check failed.",
    "文件列表无效。": "Invalid file list.",
    "未知的剪贴板类型，请检查导出版本。": "Unsupported item type. Check your export version.",
    "含需要遮挡的非文字记录，请改用私密模式或跳过。": "Masking is for text only. Use private or skip for other items.",
    "未设置敏感项处理方式。": "Choose a sensitive item policy.",
    "有记录超出 CoPanda 单个格式的 64 MiB 上限。": "A payload exceeds CoPanda's 64 MiB per-format limit.",
    "数据库完整性校验失败。": "Database integrity check failed.",
    "数据库关联校验失败。": "Database foreign key check failed.",
    "仅支持 CoPanda 数据库版本 10（已验证 CoPanda 3.15.0），请核对软件版本。": "Requires CoPanda schema 10 (CoPanda 3.15.0). Check your version.",
    "请选择 CoPanda 正在使用的数据目录，不能选择备份文件。": "Select the active CoPanda directory instead of a backup.",
    "CoPanda 的初始化尚未完成或版本不兼容。请先运行 3.15.0。": "Start CoPanda 3.15.0 once to finish database initialization.",
    "备份含重名文件，请重新导出。": "Duplicate archive entries. Export again.",
    "请使用未加密的 EcoPaste 原始备份包。": "Choose an unencrypted EcoPaste backup.",
    "需要未加密的 EcoPaste 备份（格式版本 1 或 2）。": "Choose an unencrypted EcoPaste backup (format 1 or 2).",
    "未找到 clipboard.db，或该库超过向导的 1 GiB 内存读取上限。": "Missing clipboard.db or database exceeds 1 GiB.",
    "备份含未合并的数据库日志，请通过 EcoPaste 重新导出。": "Backup contains an unmerged WAL. Export again in EcoPaste.",
    "源数据库不可识别。": "Unrecognized source database.",
    "源数据库完整性校验失败。": "Source database failed its integrity check.",
    "备份清单与数据库记录数不一致，或有未知类型。": "Manifest counts differ from the database or an unknown type is present.",
    "CoPanda 附件摘要格式无效。": "Invalid CoPanda blob digest.",
    "发现了指向数据目录之外的附件路径。": "An attachment path points outside the data folder.",
    "回滚备份目录不能重定向到其他位置。": "Recovery directory points outside the data folder.",
    "原 CoPanda 库已有缺失附件，请先核查，未写入。": "An existing CoPanda attachment is missing. No items imported.",
    "原 CoPanda 的附件备份校验失败。": "Failed to verify an existing attachment in the recovery copy.",
    "同名附件已存在且校验失败，未覆盖。": "An existing attachment failed verification. It was left untouched.",
    "新附件落盘校验失败。": "A newly written attachment failed verification.",
    "发现异常的源记录标识。": "Invalid source item identifier.",
    "记录数核对失败。": "Item counts did not match.",
    "逐条回读校验失败。": "An imported record failed read-back verification.",
    "目标数量校验失败。": "Unexpected destination item count.",
    "迁移后的历史将超出容量限制。请先在 CoPanda 中调大容量或改为不限。": "Increase or remove the CoPanda history size limit before importing.",
    "未知私密记录保留期。": "Unknown private item retention setting.",
    "请选择敏感记录处理方式。": "Select a policy for sensitive records.",
    "还未选择备份和目标目录。": "Select a backup and destination folder.",
    "CoPanda 目录应当包含 history.db 和 config.toml，请先启动一次 CoPanda。": "Start CoPanda once and choose its folder containing history.db and config.toml.",
    "请选择未加密的 .ecopastebak 文件。": "Select an unencrypted .ecopastebak file.",
    "磁盘空间不足，请为回滚备份和新增内容腾出空间。": "Insufficient space for the recovery copy and new records.",
    "设置刚刚变动，请重新预检。": "CoPanda settings changed. Run the preview again.",
}
