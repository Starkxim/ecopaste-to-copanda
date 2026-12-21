# EcoPaste → CoPanda

把 Windows 上的 EcoPaste 历史记录合并到 [CoPanda](https://www.copanda.app/)，保留已有记录。支持文本、富文本、图片和文件路径，提供中文向导和命令行。迁移过程在本机完成。

[下载 CoPanda](https://github.com/rgdevment/CopyPaste/releases) · [CoPanda 源码](https://github.com/rgdevment/CopyPaste) · [EcoPaste 源码](https://github.com/ayangweb/EcoPaste) · [English quick start](#english-quick-start)

> **独立社区工具，直接写入 CoPanda 数据库。** 请先备份，使用自己导出的可信文件，退出 CoPanda 后再写入。请勿将剪贴板备份、原图、个人路径或数据库上传到 GitHub。

## 兼容范围

| 环境 | 已验证的版本或条件 |
| --- | --- |
| 系统 | Windows 11 x64，Python 3.14，含 Tkinter 和 SQLite FTS5 |
| EcoPaste | Windows 1.1.0，未加密的 `.ecopastebak`，备份格式 1 |
| CoPanda | Windows 3.15.0，数据库版本 10，需完成首次启动 |

遇到其他数据库版本时，程序会停止。不要手动修改版本号。单个剪贴板格式上限为 64 MiB，源 SQLite 文件上限为 1 GiB。预检会复制数据库到内存，请预留足够内存和磁盘空间。

## 从源码启动

1. 在 EcoPaste 中导出未加密的备份，妥善保存原库。
2. 启动 CoPanda，确认数据目录和私密记录时限。为避免旧记录过期，建议历史保留期设为永久、容量设为足够大，然后从托盘退出。
3. 从 **Code → Download ZIP** 下载本仓库并解压。安装 [Python 3.14 x64](https://www.python.org/downloads/windows/) 后，在解压目录打开 PowerShell，执行下面三条命令。

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

4. 选择备份文件，核对自动定位的目标目录。该目录应含 `history.db` 和 `config.toml`。确认敏感项处理方式，点击 **开始预检**。
5. 核对预计新增条数、文件可用情况和保留时限，点击 **迁移到 CoPanda** 并确认。完成后打开 CoPanda，等待后台生成缩略图和图片文字索引。

在多台电脑上使用时，每台都可以单独导出并在本机迁移。安装依赖需要网络，运行迁移工具无需连接服务。

## 会迁移什么

| 项目 | 处理方式 |
| --- | --- |
| 文本和富文本 | 使用 Windows Unicode 文本格式，附加 HTML 或 RTF。空富文本回退为纯文本。 |
| 图片 | 校验并保存 PNG 原图，交给 CoPanda 生成预览。 |
| 文件和文件夹 | 导出包只存路径。保留本机固定磁盘上仍存在的项。路径部分失效时附加全部路径文字，全部失效时仅保留文字。 |
| 记录信息 | 保留创建与更新时间、可识别的来源应用。收藏和置顶映射为固定，组名和备注写入标签。使用次数减一作为近似粘贴次数。 |
| 重复导入 | 按 EcoPaste 记录 ID 跳过已迁入的项，保留同文不同格式或不同来源 ID 的记录。不会同步已迁入项的后续修改。 |

文件名相同不代表还是同一个文件，跨设备迁移时请核对路径。搜索分词和自动分类可能与 CoPanda 原生采集有差异。

### 敏感记录和隐藏分组

- `private` 为默认选项。从导入时起按 CoPanda 当前私密时限处理，不固定。私密项仍可能以明文显示，**私密时限不提供加密**。
- `skip` 跳过这些记录。若不希望把敏感内容写入目标库，请选此项。
- `mask` 仅适用于文本，遮挡列表预览。原文仍可粘贴，也会保存在数据库和备份中。
- `normal` 作为普通记录导入，正文可以预览和搜索。

原始备份里的明文不受 CoPanda 自动清理影响。若旧记录已从目标库彻底清除，重新导入旧备份可能再次写入这些记录。

## 命令行

替换示例路径。第一条只在副本中试写，第二条使用 `--apply` 备份并合并。

```powershell
.\.venv\Scripts\python.exe main.py "D:\Backups\sample.ecopastebak" --target "D:\CoPanda" --sensitive private
.\.venv\Scripts\python.exe main.py "D:\Backups\sample.ecopastebak" --target "D:\CoPanda" --sensitive private --apply
```

## 备份与恢复

写入前先检查历史保留期与容量，并在内存副本中试写。每次有新增时，把原有非私密记录和对应附件备份到目标目录的 `EcoPaste-Rollback\<时间与随机后缀>\`。包含 `complete.txt` 的副本才可用于恢复。正式写入使用 SQLite 事务，提交前检查记录、外键和全文索引。

**回滚会丢失迁移后的新增记录，自动备份也不含原有私密项。** 如需完整恢复这些内容，先退出 CoPanda，单独保存整个原始目录。

1. 从托盘退出 CoPanda，将当前数据目录完整复制到另一位置。
2. 把目标目录顶层的 `history.db`、同名的 `-wal`、`-shm`、`-journal` 文件，以及 `blobs` 和 `thumbs` 目录移到单独的暂存位置。不存在的项略过。保留原配置和回滚目录。
3. 从同一份回滚副本复制 `history.db` 和 `blobs`（如有）回到目标目录顶层。启动 CoPanda 并核对。旧副本也含有私人内容，请妥善保管。

## 测试与本地构建

测试会在临时目录生成样例数据库、文件路径和单像素 PNG，不需要自己的剪贴板历史。运行测试只需要上面的运行依赖。

```powershell
.\.venv\Scripts\python.exe -m unittest -v
```

本仓库仅发布源码。需要自用的 Windows 程序时，可以在干净的 Windows 环境中按以下步骤构建。

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller==6.22.3
.\.venv\Scripts\python.exe -m PyInstaller --clean --onefile --windowed --noupx --name EcoPasteToCoPanda main.py
```

产物在 `dist` 目录。对外分发前请核对打包清单、运行库和第三方许可，并提供对应源码。详见 [NOTICE.md](NOTICE.md)。

## English quick start

This independent Windows utility merges an unencrypted EcoPaste v1 export into CoPanda without replacing existing history. Tested with EcoPaste 1.1.0 and CoPanda 3.15.0 (SQLite schema 10). The GUI is in Chinese.

1. Keep a separate backup of both applications. Use only trusted local exports. Check CoPanda’s retention settings, then quit it from the tray.
2. Run the three Python setup commands above, or use `python main.py --help` in the virtual environment. The CLI defaults to a dry run. Review the counts before adding `--apply`.
3. Restart CoPanda. Missing files become path text. Private records follow CoPanda’s retention settings and may be readable in plain text. Use `--sensitive skip` to leave them out.
4. The automatic snapshot in `EcoPaste-Rollback` excludes pre-existing private entries. Keep your separate backup until you have verified the result.

Please use synthetic examples when reporting issues. Never attach clipboard databases, exports or screenshots of real history.

## 许可与致谢

感谢 [EcoPaste](https://github.com/ayangweb/EcoPaste) 和 [CoPanda](https://www.copanda.app/) 的开源工作。本项目由社区独立维护，部分兼容逻辑改编自 CoPanda。采用 [GPL-3.0-only](LICENSE)，不提供担保。[来源与改动说明](NOTICE.md)。

