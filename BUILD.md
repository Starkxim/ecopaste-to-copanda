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

For maintainers, **Actions → Build and release → Run workflow** runs clean native builds. Leave the tag empty for tests, or select `main` and specify a new version such as `v1.0.0` to publish after all jobs pass. Review `RELEASE.md`, prompt tag references and dependency notices first. The publish job attaches three ZIPs, a source archive of the tested commit and SHA-256 checksums. Do not reuse an existing tag. No real clipboard history belongs in a test.

## 中文构建说明

在全新的 Windows x64 或对应架构的 Mac 上用 Python 3.14.11 创建并启用虚拟环境。Mac 请使用 python.org 的 universal2 安装包。按上面的命令安装固定版本依赖、运行合成测试、收集声明、构建应用。最后一行的平台名称可选 `Windows-x64`、`macOS-arm64` 或 `macOS-x64`。构建时会实际打开再关闭两种语言的界面，需要图形会话。产物在 `release/`。

维护者可在 Actions 里手动运行工作流。留空标签只做测试。在 main 填入新的版本标签并通过三平台构建后才会发布。发布前检查说明、提示词里的版本号和第三方声明，测试中禁止使用真实剪贴板数据。

