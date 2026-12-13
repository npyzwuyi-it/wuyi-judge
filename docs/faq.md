# 常见问题

## 如何启动图形界面？

在 Windows 上，双击 `start_gui.bat`，或运行：

```bash
python judge_gui.py
```

图形界面需要 Tkinter，它随官方 Windows/macOS Python 安装程序一起提供。如果看到 `No module named tkinter`，请重新安装 Python 并启用 Tcl/Tk 选项。

## 控制台或 CSV 显示中文乱码

- CSV 文件以带 BOM 的 UTF-8 写入，因此 Excel 可以正确打开。如果将其导入其他工具，请选择 UTF-8。
- 在 Windows 上，请在支持 UTF-8 的终端中运行 CLI，或将输出重定向到文件。
- `report.md`、`detail.json` 和 `env.json` 始终为 UTF-8。

## 每个 C++ 提交都得到 CE

检查 `g++` 是否可用：

```bash
python judge.py --config config.yaml --check-env
```

```text
g++ --version
```

如果 `g++` 缺失，请安装 MinGW-w64 并将其 `bin` 目录添加到 `PATH`。`output/compile_error/<key>.txt` 中的编译日志包含确切的错误（例如 `g++: not found`）。

## Python 提交得到 `NoInterpreter`

未找到可用的 Python 解释器。可选方案：

1. 安装 Python 3.7 并确保 `python3.7` 或 `python` 在 `PATH` 中。
2. 显式指定解释器：`--python "C:/Python37/python.exe"`。
3. 将配置中的 `python.candidates` 改为机器上可用的命令。

## 报告称 Python 版本与目标不匹配

评测器优先精确匹配 `python.target_version`（默认 `3.7`）。如果未找到：

- 使用 `allow_version_mismatch: true`（默认）时，回退到其他 Python 3.x，并在 `env.json` / `report.md` 中记录 `exact_match: false`、`version_mismatch: true` 和警告备注。
- 使用 `require_exact_version: true`（或 `allow_version_mismatch: false`）时，Python 提交变为 `NoInterpreter`。

`env.json` 列出所探测的候选以及每个候选失败的原因，这是了解评测器实际发现了什么的最快方式。

## 提交被报告为 `Missing`

在预期路径未找到该文件：

```text
submissions/<language>/<contestant>/<problem English name>.<ext>
```

检查：

- 语言文件夹为 `C language`、`C++` 或 `Python`（接受不区分大小写的别名）。
- 选手文件夹与准考证号完全匹配（`ny-0001`）。
- 文件名与配置中题目的 `name` 匹配（`crystal.cpp`、`crystal.py`）。
- C++ 使用 `.cpp` / `.cc` / `.cxx`；Python 使用 `.py` / `.pyw`。

## 提交被报告为 `InvalidFile`

- 文件大于 100 KB（`FileTooLarge`）。
- 文件无法读取。
- 扩展名与语言文件夹不匹配（例如 `C++` 文件夹内的 `.py` 文件）。

运行 `--dry-run` 可在正式测评前列出这些问题。

## "Answer file not found" 或所有测例都因数据错误失败

答案使用 `.out` 扩展名。评测器从以下位置解析每个测例：

1. 配置中的 `input` / `answer` 路径（相对于配置文件），或
2. `data/<problem name>/<test case id>.in` 和 `.out`。

如果缺少 `.out` 文件，为兼容性会接受 `.ans` 作为回退。使用 `--dry-run` 查看解析后的路径，使用 `--check-env` 确认数据目录。

## 输出看起来相同却得到 WA

- 默认的 `ignore_trailing_space` 比较器会忽略隐藏的行尾空格，但输出中的额外空行、大小写差异或程序写入的 UTF-8 BOM 仍会导致 WA。
- 字节顺序标记：如果选手程序写入 BOM，第一个 token 就会不同。请让他们写入纯 UTF-8。
- 仅在需要逐字节精确输出时使用 `strict`。

## 程序瞬间结束却得到 TLE

Python 时间限制包含解释器启动时间。冷启动可能需要 100–300 ms，导入大型模块会消耗更多。设置针对 Python 的限制：

```yaml
problems:
  - name: crystal
    limits:
      python:
        time_limit_ms: 3000
```

## 正确的 Python 程序得到 MLE

Windows 上的峰值内存是整个进程的峰值工作集，其中包含 Python 解释器本身（几十 MB）。为 Python 设置更大的内存限制：

```yaml
    limits:
      python:
        memory_limit_mb: 512
```

## 几乎不输出内容的程序得到 OLE

`OLE` 表示 stdout 超过 `output_limit_bytes`。检查程序是否在循环中打印调试输出，或无限循环是否产生输出。仅在题目确实需要更多输出时才提高 `output_limit_bytes`。

## CE 提示编译器不可用

`C++ 编译器不可用` 来自 `envcheck`。安装 `g++` 并确认 `--check-env` 报告 `available: true`。C++ 提交不会被静默跳过；它们会得到 CE，以便结果表完整。

## 图形界面显示进度但看起来卡住

测评在后台线程中运行；窗口保持响应。非常大的测例可能需要一段时间。使用 `--workers` / 工作线程设置更改并行度，并观察日志面板中的单元进度。

## 如何保留临时构建目录以便调试？

```bash
python judge.py ... --keep-temp
```

保留目录的路径会打印在 `report.md` 中。否则临时目录会在运行后删除。

## 退出码

| 代码 | 含义 |
|---|---|
| `0` | 测评完成，环境正常 |
| `2` | 配置、筛选、目录或数据路径错误 |
| `3` | 测评完成但部分单元出现系统级故障 |
| `4` | `--check-env` 发现环境问题 |

## `--dry-run` 以退出码 2 结束

`--dry-run` 仍会解析配置和数据路径。缺少数据文件时退出码为 2，表示测试数据尚未就位；放置 `.in` / `.out` 文件或修正路径。

## 相关

- [快速开始](getting-started.md)
- [配置参考](configuration.md)
- [测评规则](evaluation.md)
- [输出文件](outputs.md)

---

<!-- English version -->

# FAQ and troubleshooting

## How do I start the GUI?

On Windows, double-click `start_gui.bat`, or run:

```bash
python judge_gui.py
```

The GUI requires Tkinter, which ships with the official Windows/macOS Python installers. If you see `No module named tkinter`, reinstall Python with the Tcl/Tk option enabled.

## The console or CSV shows garbled Chinese characters

- CSV files are written as UTF-8 with a BOM, so Excel opens them correctly. If you import them into another tool, select UTF-8.
- On Windows, run the CLI in a terminal that supports UTF-8, or redirect output to a file.
- `report.md`, `detail.json`, and `env.json` are always UTF-8.

## Every C++ submission gets CE

Check whether `g++` is available:

```bash
python judge.py --config config.yaml --check-env
```

```text
g++ --version
```

If `g++` is missing, install MinGW-w64 and add its `bin` directory to `PATH`. The compile log in `output/compile_error/<key>.txt` contains the exact error (for example `g++: not found`).

## Python submissions get `NoInterpreter`

No usable Python interpreter was found. Options:

1. Install Python 3.7 and make sure `python3.7` or `python` is on `PATH`.
2. Point to an interpreter explicitly: `--python "C:/Python37/python.exe"`.
3. Change `python.candidates` in the configuration to the commands available on the machine.

## The report says the Python version does not match the target

The judge prefers an exact match for `python.target_version` (default `3.7`). If none is found:

- With `allow_version_mismatch: true` (default), it falls back to another Python 3.x and records `exact_match: false`, `version_mismatch: true`, and warning notes in `env.json` / `report.md`.
- With `require_exact_version: true` (or `allow_version_mismatch: false`), Python submissions become `NoInterpreter`.

`env.json` lists the probed candidates and why each failed, which is the quickest way to see what the judge actually found.

## A submission is reported as `Missing`

The file was not found at the expected path:

```text
submissions/<language>/<contestant>/<problem English name>.<ext>
```

Check:

- The language folder is `C language`, `C++`, or `Python` (case-insensitive aliases are accepted).
- The contestant folder matches the ticket number exactly (`ny-0001`).
- The file name matches the problem's `name` in the configuration (`crystal.cpp`, `crystal.py`).
- C++ uses `.cpp` / `.cc` / `.cxx`; Python uses `.py` / `.pyw`.

## A submission is reported as `InvalidFile`

- The file is larger than 100 KB (`FileTooLarge`).
- The file cannot be read.
- The extension does not match the language folder (for example a `.py` file inside `C++`).

Run `--dry-run` to list these before the real evaluation.

## "Answer file not found" or all test cases fail with a data error

Answers use the `.out` extension. The judge resolves each test case from:

1. the `input` / `answer` paths in the configuration (relative to the configuration file), or
2. `data/<problem name>/<test case id>.in` and `.out`.

If a `.out` file is missing, `.ans` is accepted as a fallback for compatibility. Use `--dry-run` to see resolved paths, and `--check-env` to confirm the data directory.

## WA even though the output looks identical

- Hidden trailing spaces are ignored by the default `ignore_trailing_space` checker, but extra blank lines inside the output, differences in case, or a UTF-8 BOM written by the program will still cause WA.
- Byte order marks: if the contestant program writes a BOM, the first token differs. Ask them to write plain UTF-8.
- Use `strict` only when byte-exact output is required.

## The program finishes instantly but gets TLE

Python time limits include interpreter startup. A cold start can take 100–300 ms, and importing large modules costs more. Set a Python-specific limit:

```yaml
problems:
  - name: crystal
    limits:
      python:
        time_limit_ms: 3000
```

## A correct Python program gets MLE

Peak memory on Windows is the peak working set of the whole process, which includes the Python interpreter itself (tens of MB). Give Python a larger memory limit:

```yaml
    limits:
      python:
        memory_limit_mb: 512
```

## OLE on a program that prints almost nothing

`OLE` means stdout exceeded `output_limit_bytes`. Check whether the program prints debugging output in a loop, or whether an infinite loop produces output. Raise `output_limit_bytes` only if the problem legitimately needs more output.

## CE says the compiler is unavailable

`C++ 编译器不可用` comes from `envcheck`. Install `g++` and confirm `--check-env` reports `available: true`. C++ submissions are not silently skipped; they receive CE so the result table is complete.

## The GUI shows progress but appears frozen

Evaluation runs in a background thread; the window stays responsive. Very large test cases can take a while. Use `--workers` / the worker setting to change parallelism, and watch the log panel for per-unit progress.

## How do I keep the temporary build directories for debugging?

```bash
python judge.py ... --keep-temp
```

The path of the retained directory is printed in `report.md`. Otherwise temporary directories are removed after the run.

## Exit codes

| Code | Meaning |
|---|---|
| `0` | Evaluation completed, environment OK |
| `2` | Configuration, filter, directory, or data-path error |
| `3` | Evaluation finished but some units had system-level failures |
| `4` | `--check-env` found environment problems |

## `--dry-run` exits with code 2

`--dry-run` still resolves configuration and data paths. Exit code 2 with a missing data file means the test data is not in place yet; place the `.in` / `.out` files or fix the paths.

## Related

- [Getting started](getting-started.md)
- [Configuration reference](configuration.md)
- [Evaluation rules](evaluation.md)
- [Output files](outputs.md)
