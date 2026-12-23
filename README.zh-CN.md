# EcoPaste → CoPanda

[English](README.md) · **简体中文** · [下载 v1.1.0](https://github.com/Starkxim/ecopaste-to-copanda/releases/tag/v1.1.0)

将 EcoPaste 导出包转换成 **`.cpbackup` 文件**，再由 [CoPanda](https://www.copanda.app/) 导入。v1.1.0 默认在 Windows 或 macOS 本机生成文件，整个转换过程无需打开 CoPanda 数据库。即使尚未安装 CoPanda，也可以先转换。

> **隐私提醒**　EcoPaste 导出包和生成的备份都未加密，请放在不会同步至云端的本地私有目录。只使用自己导出的可信备份。请勿将剪贴板正文、备份、个人路径或真实历史截图上传到问题区、AI 服务或代码仓库。

## 快速开始

1. 在 EcoPaste 导出**未加密**的 `.ecopastebak`。核实导入结果前，保留原始历史。
2. 打开转换工具，保留默认的**生成 .cpbackup 文件**，选择导出包。输出文件默认与导出包同目录、同名，只更换扩展名。可点击**另存为…**更改文件名或位置。已有文件不会被覆盖。
3. **文本、图片、文件组**可多选，默认全选。也可以进一步筛选为仅收藏或置顶。敏感记录和隐藏分组中的内容默认跳过。
4. 点击**开始预检**。核对数量和失效路径后，点击**生成备份…**并确认。更改选项后需要重新预检。向导默认跟随系统语言，可手动切换中英文。
5. 导入前先备份已有的 CoPanda 数据，核对容量和保留期。若要保留旧记录，建议将历史保留期设为**永久**。需要连同私密项一并备份时，先退出 CoPanda，另行复制整个数据目录，再重新启动。
6. 在 CoPanda 中打开 **设置 → 备份 → 选择文件…**，选取刚生成的 `.cpbackup`。核对导入报告，并逐类抽查记录。详见 [CoPanda 官方导入指南](https://www.copanda.app/docs/backup-and-migration/)。

**如果 CoPanda 已有历史记录**，请留意它会按内容去重。导入的普通记录若与已有私密记录内容相同，[CoPanda 可能将该私密记录转为普通记录](https://github.com/rgdevment/CopyPaste/blob/v3.15.0/crates/cp-store/src/backup.rs#L480-L489)。备份模式无法事先发现这种冲突。如有顾虑，请先在 EcoPaste 中核对所选内容。

## 三种使用方式

### 1. 下载应用

选择适合电脑的 v1.1.0 压缩包，完整解压后打开其中的程序，无需另装 Python。可用 [SHA-256 校验清单](https://github.com/Starkxim/ecopaste-to-copanda/releases/download/v1.1.0/SHA256SUMS.txt)核对文件。

| 系统 | 下载 | 打开 |
| --- | --- | --- |
| Windows x64 | [EcoPasteToCoPanda-Windows-x64.zip](https://github.com/Starkxim/ecopaste-to-copanda/releases/download/v1.1.0/EcoPasteToCoPanda-Windows-x64.zip) | `EcoPasteToCoPanda.exe` |
| Mac 搭载 Apple 芯片 | [EcoPasteToCoPanda-macOS-arm64.zip](https://github.com/Starkxim/ecopaste-to-copanda/releases/download/v1.1.0/EcoPasteToCoPanda-macOS-arm64.zip) | `EcoPasteToCoPanda.app` |
| Mac 搭载 Intel 处理器 | [EcoPasteToCoPanda-macOS-x64.zip](https://github.com/Starkxim/ecopaste-to-copanda/releases/download/v1.1.0/EcoPasteToCoPanda-macOS-x64.zip) | `EcoPasteToCoPanda.app` |

Windows 版没有发布者证书。macOS 应用使用临时签名（ad hoc），未经 Apple 公证。如果系统拦截应用，请保留系统安全设置。也可以审阅源码后按下方步骤运行。

### 2. 运行 Python 源码

下载并解压 [v1.1.0 源码](https://github.com/Starkxim/ecopaste-to-copanda/releases/download/v1.1.0/EcoPasteToCoPanda-source.zip)，或使用 Git 克隆 `v1.1.0` 标签。安装带 Tkinter 和 SQLite FTS5 的 [Python 3.14](https://www.python.org/downloads/)，在源码目录运行以下命令。安装依赖需要网络。

**Windows · PowerShell**

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

**macOS · 终端**

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
.venv/bin/python main.py
```

### 3. 使用本地 AI 编程代理

[完整中文提示词](AGENT.zh-CN.md) · [English prompt](AGENT.md)。可将下面的提示词发给能在本机运行终端的可信编程助手。

```text
请在新目录中克隆 https://github.com/Starkxim/ecopaste-to-copanda.git 的 v1.1.0 标签，遵循 AGENT.zh-CN.md。仅使用该正式标签，若无法获取请停止。先问我本机导出包、输出文件、内容类型、收藏筛选和敏感项策略。所有数据留在本机，先预检，只汇报统计和警告。等我明确确认后再生成 .cpbackup。由我手动导入，请勿访问我的 CoPanda 数据库。
```

## 命令行

使用上面创建的虚拟环境。macOS 请把 `.\.venv\Scripts\python.exe` 替换为 `.venv/bin/python`。传入源文件后默认只预检。核对结果后，再执行添加了 `--apply` 的第二条命令，生成 `sample.cpbackup`。

```powershell
.\.venv\Scripts\python.exe main.py "sample.ecopastebak" --lang zh
.\.venv\Scripts\python.exe main.py "sample.ecopastebak" --lang zh --apply
```

若要指定其他输出文件，且只选收藏或置顶的文本和图片，可先运行下列预检命令。核对后再追加 `--apply` 执行。

```powershell
.\.venv\Scripts\python.exe main.py "sample.ecopastebak" --output "selected.cpbackup" --kinds text,image --favorites-only --sensitive skip --lang zh
```

省略筛选参数会选择所有类型（`text,image,files`）。运行 `main.py --lang zh --help` 查看全部参数。

## 迁移内容

| 项目 | 处理方式 |
| --- | --- |
| 文本 | 使用系统原生纯文本格式，保留已有 HTML 或 RTF。富文本内容为空时回退为纯文本。 |
| 图片 | 校验并保存 PNG 原图，交给 CoPanda 生成预览。 |
| 文件和文件夹 | 导出包只含路径。仍有效的文件可粘贴。只要有路径失效，就额外保存全部路径文字。全部失效时仅保留文字。跨设备时请核对相同路径是否仍指向原文件。 |
| 记录信息 | 保留创建和更新时间、可识别的来源应用。组名和备注写入标签。收藏和置顶映射为固定，按私密方式导入的敏感项除外。粘贴次数按使用次数减一估算。分类和搜索可能与原生采集不同。 |
| CoPanda 导入 | CoPanda 将新记录合并到已有历史中。即使来源 ID 或标签不同，相同内容也可能只保留一条。预检统计的是准备写入备份的条数。实际新增、已存在或拒绝导入的数量以 CoPanda 的报告为准。 |

建议尽量在目标电脑上转换。不同系统的剪贴板格式有差异，同一路径在另一台电脑上可能失效或指向其他文件。生成缩略图和图片文字索引可能需要一些时间。

### 敏感记录和隐藏分组

[CoPanda 官方备份不包含私密记录](https://github.com/rgdevment/CopyPaste/issues/386#issuecomment-7967870376)，因此**通过 `.cpbackup` 导入无法保留私密属性**。转换工具默认跳过 EcoPaste 标记的敏感记录和隐藏分组中的内容，并报告跳过的条数。如果所选记录全部跳过，工具会显示数量，不生成文件。只有明确选择**按普通记录导入**（`normal`）时，这些内容才会以可见、可搜索的普通明文写入备份。

工具依据 EcoPaste 标记进行筛选，未标记的记录也可能含有敏感内容。两个应用的自动清理设置都不会清除导出的文件。

| 策略 | 适用模式 | 处理方式 |
| --- | --- | --- |
| `skip` | **备份默认**，直写也可用 | 跳过敏感记录和隐藏分组中的内容。 |
| `normal` | 两种模式 | 作为可见、可搜索的普通记录处理。仅在明确接受明文暴露风险时选择。 |
| `private` | **直写默认** | 从导入时起按 CoPanda 的私密时限保留，不固定，仍可能显示明文。私密时限不提供加密。 |
| `mask` | 仅直写 | 仅适用于文本，遮住列表预览。粘贴、详情、数据库和备份仍可能显示原文。 |

## 高级选项 · 直接写入数据库

仅在需要 v1.0 的原有行为时使用。此模式会修改正在使用的数据库。**旧脚本如需继续直写，必须加上 `--direct`。** 目录参数 `--target` 需与 `--direct` 配合使用。`--output` 仅用于备份模式。

1. 启动一次 CoPanda，核对保留期、私密时限和容量，再从系统托盘或菜单栏退出。另行备份整个数据目录。
2. 在向导中选择**直接写入数据库（高级）**，或传入 `--direct`。核对自动检测的目录，也可手动选择含 `history.db` 和 `config.toml` 的目录。
3. 先预检，再确认合并。重新打开 CoPanda 后核对记录。使用命令行时请替换示例目录，核对预检结果后再追加 `--apply`。

```powershell
.\.venv\Scripts\python.exe main.py "sample.ecopastebak" --direct --target "CoPanda" --sensitive private --lang zh
```

直写模式会跳过已迁入的 EcoPaste 记录 ID。相同文本、不同 ID 的记录可以共存。不会同步已迁入项的后续修改。彻底清除的记录再次导入时可能重新出现。

### 直写模式的恢复方法

工具会检查保留期和容量，在内存副本中试写，并在新增记录前建立回滚副本。提交 SQLite 事务前会检查记录、外键和全文索引。

**恢复回滚副本会丢失之后的变更，也无法恢复原有私密项。** 如需恢复这些私密项，请使用另行保存的完整目录备份。

1. 退出 CoPanda，将当前数据目录完整复制到另一位置。在其中找到对应的 `EcoPaste-Rollback/<时间戳和后缀>/`。只使用含 `complete.txt` 的副本。
2. 将当前数据目录顶层的 `history.db`、`history.db-wal`、`history.db-shm`、`history.db-journal`、`blobs`、`thumbs` 暂存到其他位置。不存在的项略过。保留原配置和回滚目录。
3. 从**同一份副本**复制 `history.db` 和 `blobs`（如有）回到当前数据目录顶层。重新启动 CoPanda 并核对历史记录。

## 兼容性与测试

- 支持未加密的 EcoPaste 备份格式 1 和 2。目标为 CoPanda 3.15.0，备份格式 1，SQLite 数据库版本 10。直写模式会拒绝其他数据库版本，请勿手动修改版本号强行导入。
- 兼容性测试用 CoPanda 官方导入器将同一份合成备份分别连续导入空库和已有历史的库，每种情况都要求第二次新增 0 条、拒绝 0 条。另有测试检查所选记录全为敏感项时的跳过数量和文件生成情况。
- 原有直写方式曾在 Windows 11 x64 上使用 EcoPaste 1.1.0 真实数据完成迁移。macOS 仍属实验性支持，Apple 芯片和 Intel 机型仅使用合成数据测试。
- 请为转换预留足够内存，并为附件和备份预留磁盘空间。源数据库上限为 1 GiB，单个剪贴板格式上限为 64 MiB。测试与打包方法见 [BUILD.md](BUILD.md)。

## 致谢与许可

感谢 [EcoPaste](https://github.com/ayangweb/EcoPaste) 和 [CoPanda](https://github.com/rgdevment/CopyPaste)。本项目由社区独立维护，部分存储和格式处理逻辑改编自 CoPanda。采用 [GPL-3.0-only](LICENSE)，不提供担保。详见[来源与改动说明](NOTICE.md)。
