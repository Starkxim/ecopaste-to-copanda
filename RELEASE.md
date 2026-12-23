## Create a CoPanda backup · 生成 CoPanda 备份

**v1.1.0** converts an unencrypted EcoPaste export to a new **`.cpbackup`** by default. Preview, confirm file creation, then import it yourself in **CoPanda → Settings → Backup → Choose a file…**. Conversion works without CoPanda installed and leaves its database untouched.

**v1.1.0** 默认将未加密的 EcoPaste 导出包转换为新的 **`.cpbackup`**。先预检，再确认生成文件。最后由你在 **CoPanda → 设置 → 备份 → 选择文件…** 中手动导入。转换时无需安装 CoPanda，也不会访问它的数据库。

## Download · 下载

| Computer / 电脑 | Choose this ZIP / 选择压缩包 |
| --- | --- |
| Windows x64 | [EcoPasteToCoPanda-Windows-x64.zip](https://github.com/Starkxim/ecopaste-to-copanda/releases/download/v1.1.0/EcoPasteToCoPanda-Windows-x64.zip) |
| Apple silicon Mac (M series) | [EcoPasteToCoPanda-macOS-arm64.zip](https://github.com/Starkxim/ecopaste-to-copanda/releases/download/v1.1.0/EcoPasteToCoPanda-macOS-arm64.zip) |
| Intel Mac | [EcoPasteToCoPanda-macOS-x64.zip](https://github.com/Starkxim/ecopaste-to-copanda/releases/download/v1.1.0/EcoPasteToCoPanda-macOS-x64.zip) |

Extract the whole ZIP and open the EXE or app. Python is included. Windows builds have no publisher certificate. Mac builds use ad hoc signatures without Apple notarization. [English guide](https://github.com/Starkxim/ecopaste-to-copanda/blob/v1.1.0/README.md) · [Agent prompt](https://github.com/Starkxim/ecopaste-to-copanda/blob/v1.1.0/AGENT.md)

完整解压 ZIP 后打开 EXE 或应用，无需另装 Python。Windows 版没有发布者证书，Mac 版使用临时签名，未经 Apple 公证。[中文指南](https://github.com/Starkxim/ecopaste-to-copanda/blob/v1.1.0/README.zh-CN.md) · [Agent 提示词](https://github.com/Starkxim/ecopaste-to-copanda/blob/v1.1.0/AGENT.zh-CN.md)

## Before importing · 导入前

- Keep both unencrypted files private. CoPanda excludes private items from backups, so `.cpbackup` cannot preserve private status. The converter skips sensitive items and hidden groups by default and reports the count. If all selected items are skipped, it creates no file. Choose `normal` only if you want those items included as regular, searchable plain text.
- Back up CoPanda separately and check retention and capacity. CoPanda deduplicates by content. A matching regular item can turn an existing private item into a regular one.
- **Updating scripts?** Preview first. `--apply` now creates a file. Use `--output` for a custom filename. The original database write is an advanced option requiring `--direct`. Quit CoPanda before a direct write.

- 妥善保管两个未加密的文件。CoPanda 官方备份不包含私密记录，`.cpbackup` 无法保留私密属性。工具默认跳过敏感项和隐藏分组中的内容并报告条数。若所选记录全部跳过，则不生成文件。只有接受这些内容作为可搜索的普通明文保存时，才选择 `normal`。
- 单独备份 CoPanda，并核对保留期和容量。CoPanda 按内容去重，导入的普通记录可能让已有的同内容私密记录转为普通记录。
- **旧脚本请注意**　请先预检。`--apply` 现在默认生成文件，`--output` 可指定文件名。原有直写方式移至高级选项，命令行需加 `--direct`。直写前请退出 CoPanda。

**Compatibility · 兼容范围**　EcoPaste 1.x / 2.0 (unencrypted formats 1 and 2) → CoPanda 3.15.0 (backup format 1, schema 10). Mac support is experimental with synthetic data only. 支持 EcoPaste 备份格式 1 和 2（未加密），目标为 CoPanda 备份格式 1、数据库版本 10。Mac 为实验性支持，仅使用合成数据测试。

Each app archive includes license notices. [Source ZIP](https://github.com/Starkxim/ecopaste-to-copanda/releases/download/v1.1.0/EcoPasteToCoPanda-source.zip) · [SHA-256 checksums](https://github.com/Starkxim/ecopaste-to-copanda/releases/download/v1.1.0/SHA256SUMS.txt)

应用包内附许可声明。[同版本源码](https://github.com/Starkxim/ecopaste-to-copanda/releases/download/v1.1.0/EcoPasteToCoPanda-source.zip) · [SHA-256 校验清单](https://github.com/Starkxim/ecopaste-to-copanda/releases/download/v1.1.0/SHA256SUMS.txt)
