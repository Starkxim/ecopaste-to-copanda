# Third-party notices for packaged builds

The [project license](../LICENSE) and [upstream credits](../NOTICE.md) apply to the importer. The third-party texts here retain their original terms. Some entries cover only one platform, development tools or optional components.

## Build a release

Use the official CPython 3.14 interpreter and the wheel versions pinned in [requirements-build.txt](../requirements-build.txt). Run the following command from the repository root in the build environment.

~~~sh
python tools/collect_notices.py --output dist/THIRD-PARTY.txt
~~~

The script runs offline, checks the dependency versions and produces one UTF-8 file for the release archive. Ship it alongside the importer, the project license and the project notice. Make the matching source and build scripts available from the same release. Keep the notices with any redistributed copies.

## Origin of the notices

| File | Coverage |
| --- | --- |
| [cpython-license.txt](cpython-license.txt) | [Official CPython 3.14.11 license](https://github.com/python/cpython/blob/v3.14.11/LICENSE). Used when the interpreter or framework has no plain-text license. |
| [windows-runtime.txt](windows-runtime.txt) | Additional conditions from the official Windows CPython distribution. Used only if the Windows installation's license omits that section. |
| [runtime-components.txt](runtime-components.txt) | [CPython's acknowledgements](https://github.com/python/cpython/blob/v3.14.11/Doc/license.rst), [Windows dependencies](https://github.com/python/cpython/blob/v3.14.11/PCbuild/get_externals.bat), [macOS build recipes](https://github.com/python/cpython/blob/v3.14.11/Mac/BuildScript/build-installer.py) and the upstream texts identified in the file. Includes Tcl and Tk separately. Their respective licenses match between 8.6.17 and 9.0.5. |
| [python-packages.txt](python-packages.txt) | License texts and archive hashes from the PyPI source distributions of blake3, xxhash, snowballstemmer and PyInstaller. Includes the C xxHash library and its dispatch files, the [bootloader exception](https://pyinstaller.org/en/stable/license.html), runtime hooks and the bootloader's zlib. |
| [rust-components.txt](rust-components.txt) | Rust standard library, [blake3-py 1.0.12](https://github.com/oconnor663/blake3-py/blob/1.0.12/Cargo.lock) and selected dependencies from the [Rust 1.100.1 library lockfile](https://github.com/rust-lang/rust/blob/20ddd01716a87c0fcf06ae4752d85a4abc15bcdf/library/Cargo.lock). Registry archives were checked against the lockfile checksums. |

The CPython 3.14 PyPI wheels of blake3 1.0.12 for Windows AMD64, macOS Intel and macOS Apple Silicon were checked for the Rust compiler revision. Their embedded identifiers matched Rust 1.100.1. The notice set covers all 31 third-party packages in the wrapper's source lockfile and additional library dependencies. It includes build-only crates so that separate notices do not depend on platform-specific feature selection.

## Review before changing the build

* Update these texts and the collector version checks together when the interpreter, packages or their bundled libraries change. Compare package source distributions with their checksums on PyPI, and Rust registry archives with the matching Cargo lockfiles. Check the actual wheel versions and native extensions as well.
* Inspect PyInstaller's binary inventory on each platform. Use a clean installation and build path. Keep local application files and unrelated DLLs out of the archive. Windows 10 and later include the [Universal C Runtime](https://learn.microsoft.com/en-us/cpp/windows/universal-crt-deployment). Check [Microsoft redistribution terms](https://learn.microsoft.com/en-us/cpp/windows/redistributing-visual-cpp-files) for any additional Microsoft runtimes.
* On macOS use the python.org universal2 distribution, including its own Tcl/Tk libraries. Check the libraries embedded in the app. Do not package macOS system frameworks or local Homebrew dependencies by accident.
* Keep build manifests containing local paths outside the public archive. The generated notice uses only component names, versions and platform information.
