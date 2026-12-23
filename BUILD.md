# Build and check the desktop applications

[Workflow](.github/workflows/release.yml) · [Third-party notices](licenses/README.md) · [Source](https://github.com/Starkxim/ecopaste-to-copanda)

Use a fresh Windows x64, Apple silicon or Intel Mac environment with **CPython 3.14.11**, Tcl/Tk and SQLite with FTS5. Install the matching packages in a clean virtual environment. On macOS use the python.org universal2 framework. On Windows use the x64 CPython installer. Run the commands below at the project root, using the virtual environment's Python.

```sh
python -m pip install --only-binary=:all: -r requirements-build.txt
python -m pip check
python -m unittest discover -v
python tools/collect_notices.py --output dist/THIRD-PARTY.txt
python tools/build_release.py Windows-x64
```

Replace the final argument with `macOS-arm64` or `macOS-x64` on the corresponding Mac. The script opens and closes the packaged GUI in both languages and checks synthetic import, filters, duplicate detection and SQLite integrity. A graphical session is required. The output is under `release/`. A macOS bundle has a local ad hoc signature. The project does not use an Apple Developer ID or a Windows publisher certificate.

The compatibility job checks out [CoPanda 3.15.0](https://github.com/rgdevment/CopyPaste/tree/ceaf889858b215765a0f4c3a17a2a9428e3ea101) in a separate directory. To reproduce, use a clean checkout of that revision, Rust stable (at least 1.98) and Python with SQLite 3.42+ and FTS5. Run `python tools/verify_copanda.py path/to/checkout`. This temporarily adds a Cargo integration test under the checkout and downloads the dependencies pinned by its lockfile. For each synthetic Windows and macOS backup, CoPanda’s Rust importer imports the same file twice into an empty history and twice into a separate history with existing data. The second import in each case must add and refuse zero items and leave the history size unchanged. The Python tests also check that an all-sensitive selection reports the skipped count in both languages and creates no file. Rust is only needed for this check. Desktop builds independently exercise their own packaged export, GUI and direct import.

For maintainers, **Actions → Build and release → Run workflow** runs clean native builds. Leave the tag empty for tests, or select `main` and specify a new version such as `v1.1.0` to publish after all jobs pass. Review `RELEASE.md`, prompt tag references and dependency notices first. The publish job attaches three ZIPs, a source archive of the tested commit and SHA-256 checksums. Do not reuse an existing tag. No real clipboard history belongs in a test.

The repository owner can also start a release by pushing to `main` with the entire head commit message set to `publish-release v1.1.0` (replace the version as needed). The tag must match the CLI version. The job rejects existing tags and waits for all native builds, tests with no skips, and the official importer check. Feature branches never publish.

## 中文构建说明

在全新的 Windows x64 或对应架构的 Mac 上用 Python 3.14.11 创建并启用虚拟环境。Mac 请使用 python.org 的 universal2 安装包。按上面的命令安装固定版本依赖、运行合成测试、收集声明、构建应用。最后一行的平台名称可选 `Windows-x64`、`macOS-arm64` 或 `macOS-x64`。构建时会实际打开再关闭两种语言的界面，需要图形会话。产物在 `release/`。

兼容性测试使用独立的 CoPanda 3.15.0 源码目录。在装有 Rust stable（至少 1.98）、SQLite 3.42+ 和 FTS5 的 Python 环境运行 `python tools/verify_copanda.py 上游源码目录`。脚本会临时加入一个 Cargo 测试并下载依赖，调用 CoPanda 官方导入器读取合成的 Windows 和 macOS 备份。每份备份分别在空库和已有历史的库中连续导入两次，要求第二次均新增 0 条、拒绝 0 条，历史记录总数不变。Python 测试还会检查当所选记录全为敏感项时，中英文模式都能报告跳过条数且不生成文件。使用桌面应用和 Python 转换时均无需安装 Rust。

维护者可在 Actions 里手动运行工作流。留空标签只做测试。发布时选择 `main` 并填入新版本标签。仓库所有者也可向 `main` 推送提交，将最后一条提交的完整消息写成 `publish-release v1.1.0`（按需替换版本号）。标签必须与命令行版本一致，不能重复使用。三个平台均需完整构建且测试无跳过，官方导入器测试也必须通过。功能分支不会发布。

发布前检查说明、提示词里的版本号和第三方声明。发布包包含三个应用压缩包、相同提交的源码和 SHA-256 校验清单。测试中禁止使用真实剪贴板数据。

