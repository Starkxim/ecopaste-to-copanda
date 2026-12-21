# EcoPaste → CoPanda

[English](README.md) · **简体中文** · [最新版本](https://github.com/Starkxim/ecopaste-to-copanda/releases/latest)

在 Windows 和 macOS 上将选定的 EcoPaste 历史合并到 [CoPanda](https://www.copanda.app/)，保留已有记录。中英文向导和命令行都在本机运行，可以先预检再写入。

> **独立社区工具，会直接写入 CoPanda 数据库。** 只使用可信来源的工具和自己导出的备份。请勿将剪贴板备份、数据库、个人路径或真实历史截图上传到问题区、AI 服务或代码仓库。反馈问题请使用模拟数据。

## 准备工作

1. 在 EcoPaste 中导出**未加密**的 `.ecopastebak`，妥善保存原始数据。
2. 启动一次 CoPanda，核对数据目录、私密记录时限和容量上限。建议将历史保留期设为**永久**，以免旧记录过期。然后从系统托盘或菜单栏退出 CoPanda。
3. 在 CoPanda 退出后，另行备份整个数据目录。**自动回滚副本不含原有私密记录。** 所有副本都应当作敏感数据保管。

## 三种使用方式

### 1. 下载应用

从[发布页](https://github.com/Starkxim/ecopaste-to-copanda/releases/latest)选择对应的 ZIP，完整解压后打开其中的程序。无需另装 Python。

| 系统 | 下载 | 打开 |
| --- | --- | --- |
| Windows x64 | [便携版 ZIP](https://github.com/Starkxim/ecopaste-to-copanda/releases/latest/download/EcoPasteToCoPanda-Windows-x64.zip) | `EcoPasteToCoPanda.exe` |
| Mac 搭载 Apple 芯片 | [arm64 版 ZIP](https://github.com/Starkxim/ecopaste-to-copanda/releases/latest/download/EcoPasteToCoPanda-macOS-arm64.zip) | `EcoPasteToCoPanda.app` |
| Mac 搭载 Intel 处理器 | [x64 版 ZIP](https://github.com/Starkxim/ecopaste-to-copanda/releases/latest/download/EcoPasteToCoPanda-macOS-x64.zip) | `EcoPasteToCoPanda.app` |

macOS 应用使用本机临时签名（ad hoc），未经 Apple 公证。如果系统拦截应用，请保留系统安全设置。也可以审阅源码后按下方步骤运行。

### 2. 运行 Python 源码

通过 **Code → Download ZIP** 下载并解压本仓库，或使用 Git 克隆。安装带 Tkinter 和 SQLite FTS5 的 [Python 3.14](https://www.python.org/downloads/)，在源码目录运行以下命令。安装依赖需要网络。

**Windows · PowerShell**

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

**macOS · 终端**

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

### 3. 使用本地 AI 编程代理

[中文代理指南](AGENT.zh-CN.md) · [English guide](AGENT.md)。可向能访问本机文件的可信代理提供以下提示词。不要在对话中粘贴剪贴板正文。

> 请克隆 https://github.com/Starkxim/ecopaste-to-copanda 并遵循 AGENT.zh-CN.md。先问我使用哪个本地备份、目标目录、内容类型、收藏筛选和敏感项策略。所有数据留在本机。先预检，只汇报统计和警告，等我明确确认后再写入。

## 预检与合并

1. 向导默认跟随系统语言，可点击语言按钮切换。选择备份文件，核对 CoPanda 目录中是否含 `history.db` 和 `config.toml`。
2. **文本、图片、文件组**可独立多选，默认全选。勾选**仅收藏或置顶**会进一步缩小范围。选择敏感项处理方式。
3. 点击**开始预检**，核对记录数量、跳过项、路径可用情况和保留时限。更改选项后需要重新预检。
4. 点击**迁移到 CoPanda…** 并确认。完成后重新打开 CoPanda，抽查各类记录。生成缩略图和图片文字索引可能需要一些时间。多台电脑可以分别在本机执行。

### 命令行

使用上面创建的虚拟环境，替换示例路径。第一条命令只预检，核对结果后再执行第二条。macOS 请把 `.\.venv\Scripts\python.exe` 替换为 `.venv/bin/python`。

```powershell
.\.venv\Scripts\python.exe main.py "sample.ecopastebak" --target "CoPanda" --kinds text,image --favorites-only --sensitive private --lang zh
.\.venv\Scripts\python.exe main.py "sample.ecopastebak" --target "CoPanda" --kinds text,image --favorites-only --sensitive private --lang zh --apply
```

省略 `--target` 可自动定位数据目录。省略两项筛选参数会选择所有类型（`text,image,files`）。运行 `main.py --lang zh --help` 查看参数。

## 迁移内容

| 项目 | 处理方式 |
| --- | --- |
| 文本 | 使用系统原生纯文本格式，保留已有 HTML 或 RTF。富文本内容为空时回退为纯文本。 |
| 图片 | 校验并保存 PNG 原图，交给 CoPanda 生成预览。 |
| 文件和文件夹 | 导出包只含路径。仍有效的文件可粘贴。只要有路径失效，就额外保存全部路径文字。全部失效时仅保留文字。跨设备时请核对相同路径是否仍指向原文件。 |
| 记录信息 | 保留创建和更新时间、可识别的来源应用。组名和备注写入标签。收藏和置顶映射为固定，按私密方式导入的敏感项除外。粘贴次数按使用次数减一估算。分类和搜索可能与原生采集不同。 |
| 重复导入 | 跳过已迁入的 EcoPaste 记录 ID。相同文本、不同 ID 的记录可以共存。不会同步已迁入项的后续修改。彻底清除的记录再次导入时可能重新出现。 |

### 敏感记录和隐藏分组

| 策略 | 处理方式 |
| --- | --- |
| `private`（默认） | 从导入时起按 CoPanda 的私密时限保留，不固定，仍可能显示明文。**私密时限不提供加密。** |
| `skip` | 跳过这些记录，不写入目标库。 |
| `mask` | 仅适用于文本，遮住列表预览。粘贴、详情、数据库和备份仍可能显示原文。 |
| `normal` | 作为普通记录导入，可直接预览和搜索。 |

CoPanda 的自动清理设置不会影响原始导出包。

## 兼容性与测试

| 环境 | 测试范围 |
| --- | --- |
| Windows 11 x64 | 使用 EcoPaste 1.1.0 真实数据完成迁移，备份格式 1。 |
| macOS，Apple 芯片和 Intel | EcoPaste 1.x 和 2.0，备份格式 1 和 2。仅使用合成数据和原生构建测试。 |
| CoPanda | 3.15.0，SQLite 数据库版本 10。其他数据库版本会被拒绝，请勿手动改版本号强行导入。 |

请为内存试写、附件和备份预留足够内存与磁盘空间。源数据库上限为 1 GiB，单个剪贴板格式上限为 64 MiB。测试与打包方法见 [BUILD.md](BUILD.md)。

## 备份与恢复

工具会检查保留期和容量，在内存副本中试写，并在新增记录前建立回滚副本。提交 SQLite 事务前会检查记录、外键和全文索引。

**恢复回滚副本会丢失之后的变更，也无法恢复原有私密项。** 如需恢复这些私密项，请使用另行保存的完整目录备份。

1. 退出 CoPanda，将当前数据目录完整复制到另一位置。在其中找到对应的 `EcoPaste-Rollback/<时间戳和后缀>/`。只使用含 `complete.txt` 的副本。
2. 将当前数据目录顶层的 `history.db`、`history.db-wal`、`history.db-shm`、`history.db-journal`、`blobs`、`thumbs` 暂存到其他位置。不存在的项略过。保留原配置和回滚目录。
3. 从**同一份副本**复制 `history.db` 和 `blobs`（如有）回到当前数据目录顶层。重新启动 CoPanda 并核对历史记录。

## 致谢与许可

感谢 [EcoPaste](https://github.com/ayangweb/EcoPaste) 和 [CoPanda](https://github.com/rgdevment/CopyPaste)。本项目由社区独立维护，部分存储和格式处理逻辑改编自 CoPanda。采用 [GPL-3.0-only](LICENSE)，不提供担保。详见[来源与改动说明](NOTICE.md)。
