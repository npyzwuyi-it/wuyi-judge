# 快速开始

本页介绍如何安装 Wuyi-judge、准备目录、运行第一次评测，以及阅读评测结果。

## 1. 环境要求

| 组件 | 要求 |
|---|---|
| 操作系统 | 推荐 Windows 10/11；Python 代码也支持 Linux/macOS |
| Python（运行评测器） | Python 3.7 或更高版本；推荐 3.8+ |
| Tkinter | GUI 所需；Windows 标准 Python 安装程序已自带 |
| C++ 编译器 | `g++`（MinGW-w64），支持 `-std=c++14` |
| Python（选手程序） | 默认目标版本 3.7；也可回退使用其他 Python 3.x |
| 网络 | 任何阶段都不需要 |

评测器仅使用 Python 标准库。PyYAML 是可选的；没有它时会使用内置的 YAML 子集解析器。

验证工具是否可用：

```bash
python --version
g++ --version
python -c "import tkinter; print('tkinter ok')"
```

## 2. 启动 GUI

在 Windows 上：

```text
start_gui.bat
```

或在任意平台上：

```bash
python judge_gui.py
```

GUI 目前为中文界面。主要按钮：

| 按钮 | 含义 |
|---|---|
| 环境自检 | 环境检查 |
| 仅校验配置 | 仅校验配置 |
| 开始测评 | 开始评测 |
| 打开输出目录 | 打开输出目录 |

推荐的首次运行流程：

1. 选择配置文件、提交目录、数据目录和输出目录。
2. 点击 **环境自检**（Environment Check），确认 g++ 和 Python 可用。
3. 点击 **仅校验配置**（Validate Configuration），检查评测单元的数量。
4. 点击 **开始测评**（Start Judging）。
5. 查看 **成绩总览**（Summary）、**逐题结果**（Per-problem Results）和 **环境信息**（Environment）。

## 3. 从命令行启动

```bash
python judge.py \
  --config config.yaml \
  --submissions submissions \
  --data data \
  --output output
```

仅做环境检查：

```bash
python judge.py --config config.yaml --submissions submissions --data data --check-env
```

仅做配置与数据校验：

```bash
python judge.py --config config.yaml --submissions submissions --data data --dry-run
```

所有选项请参见 [命令行参考](cli.md)。

## 4. 目录结构

一个典型的工作目录：

```text
.
├─config.yaml
├─submissions/
├─data/
└─output/
```

### 4.1 提交文件

```text
submissions/
├─C language/              # Equivalent to C++; C++/ is also accepted
│  ├─ny-0001/
│  │      crystal.cpp
│  │      subway.cpp
│  └─ny-0002/
│         crystal.cpp
└─Python/
   ├─ny-0001/
   │      crystal.py
   │      subway.py
   └─ny-0002/
          crystal.py
```

规则：

- 每个准考证号对应一个目录。
- 每个题目一个源文件，文件名必须与题目的英文 `name` 完全一致（区分大小写）。
- C++ 扩展名为 `.cpp`。Python 扩展名为 `.py`。
- 只收集源文件。`.in`、`.out`、`.ans`、`.exe`、`.pyc`、`.obj`、`.zip` 等类似文件会被忽略并给出警告。
- 源文件不得超过 100 KiB（102400 字节）。更大的文件会被标记为 `InvalidFile`。
- 缺失的文件会被标记为 `Missing`；名称或扩展名无效的会被标记为 `InvalidFile`。该题计 0 分，且不会中断其他选手或其他题目。
- `C language` 和 `C++` 目录都会被扫描并合并。如果同一选手/题目在两处都存在，则以先找到的文件为准。

可接受的语言目录名不区分大小写：

- C++：`C language`、`C`、`C++`、`cpp`、`C Plus Plus`、`C/C++`
- Python：`Python`、`Python3`、`Py`、`Python 3`

### 4.2 测试数据

```text
data/
└─crystal/
   ├─1.in
   ├─1.out
   ├─2.in
   └─2.out
```

答案文件通常使用 `.out`。如果配置指向 `.ans`，评测器也会尝试 `.out`，反之亦然。

### 4.3 输出

```text
output/
├─result.csv
├─summary.csv
├─detail.json
├─report.md
├─env.json
├─logs/
└─compile_error/
```

列定义请参见 [输出文件](outputs.md)。

## 5. 最小配置

```yaml
workers: 4

python:
  target_version: "3.7"
  candidates: ["python3.7", "python", "py -3"]
  allow_version_mismatch: true
  require_exact_version: false

problems:
  - id: A
    name: crystal
    title: Crystal
    languages: [cpp, python]
    default_time_limit_ms: 1000
    default_memory_limit_mb: 256
    limits:
      python:
        time_limit_ms: 2500
        memory_limit_mb: 512
    testcases:
      - id: 1
        input: data/crystal/1.in
        answer: data/crystal/1.out
        score: 50
      - id: 2
        input: data/crystal/2.in
        answer: data/crystal/2.out
        score: 50
```

题目的 `name` 必须与源文件名一致：`crystal.cpp` 或 `crystal.py`。

各字段说明请参见 [配置参考](configuration.md)。

## 6. 首次评测检查清单

- [ ] `--check-env` 报告 g++ 和 Python 均可用。
- [ ] `--dry-run` 报告了预期的评测单元数量，且没有缺失文件。
- [ ] 选手源文件的文件名与题目的 `name` 完全一致。
- [ ] 测试数据的 `.in` 和 `.out` 文件存在且可读。
- [ ] 输出目录可写，并且有足够的可用空间。
- [ ] 评测完成后，`result.csv` 和 `summary.csv` 包含预期的行。

## 7. 后续步骤

- [配置参考](configuration.md) — 所有字段，包括按语言区分的限制。
- [评测规则](evaluation.md) — 状态、计分和 Python 检测。
- [GUI 指南](gui.md) — 详细的界面操作说明。
- [FAQ](faq.md) — 常见错误，例如缺少 `g++` 或 Python。

---

<!-- English version -->

# Getting Started

This page describes how to install Wuyi-judge, prepare directories, run a first evaluation, and read the results.

## 1. Requirements

| Component | Requirement |
|---|---|
| Operating system | Windows 10/11 recommended; Linux/macOS are supported by the Python code |
| Python (runs the judge) | Python 3.7 or newer; 3.8+ recommended |
| Tkinter | Required for the GUI; included in the standard Windows Python installer |
| C++ compiler | `g++` (MinGW-w64) with `-std=c++14` support |
| Python (contestant programs) | Target version 3.7 by default; other Python 3.x can be used as a fallback |
| Network | Not required at any stage |

The judge uses only the Python standard library. PyYAML is optional; without it, a built-in YAML subset parser is used.

Verify the tools:

```bash
python --version
g++ --version
python -c "import tkinter; print('tkinter ok')"
```

## 2. Launch the GUI

On Windows:

```text
start_gui.bat
```

Or from any platform:

```bash
python judge_gui.py
```

The GUI is currently labeled in Chinese. Main buttons:

| Button | Meaning |
|---|---|
| 环境自检 | Environment check |
| 仅校验配置 | Validate configuration only |
| 开始测评 | Start judging |
| 打开输出目录 | Open the output directory |

Recommended first-run sequence:

1. Select the configuration file, submissions directory, data directory, and output directory.
2. Click **环境自检** (Environment Check) and confirm that g++ and Python are usable.
3. Click **仅校验配置** (Validate Configuration) and check the number of evaluation units.
4. Click **开始测评** (Start Judging).
5. Inspect **成绩总览** (Summary), **逐题结果** (Per-problem Results), and **环境信息** (Environment).

## 3. Launch from the CLI

```bash
python judge.py \
  --config config.yaml \
  --submissions submissions \
  --data data \
  --output output
```

Environment check only:

```bash
python judge.py --config config.yaml --submissions submissions --data data --check-env
```

Configuration and data validation only:

```bash
python judge.py --config config.yaml --submissions submissions --data data --dry-run
```

See [CLI reference](cli.md) for all options.

## 4. Directory layout

A typical working directory:

```text
.
├─config.yaml
├─submissions/
├─data/
└─output/
```

### 4.1 Submissions

```text
submissions/
├─C language/              # Equivalent to C++; C++/ is also accepted
│  ├─ny-0001/
│  │      crystal.cpp
│  │      subway.cpp
│  └─ny-0002/
│         crystal.cpp
└─Python/
   ├─ny-0001/
   │      crystal.py
   │      subway.py
   └─ny-0002/
          crystal.py
```

Rules:

- One directory per admission ticket number.
- One source file per problem, named exactly after the problem's English `name` (case-sensitive).
- C++ extension: `.cpp`. Python extension: `.py`.
- Only source files are collected. `.in`, `.out`, `.ans`, `.exe`, `.pyc`, `.obj`, `.zip`, and similar files are ignored with a warning.
- A source file must not exceed 100 KiB (102400 bytes). Larger files are marked `InvalidFile`.
- Missing files are marked `Missing`; invalid names or extensions are marked `InvalidFile`. The problem scores 0 without interrupting other contestants or problems.
- Both `C language` and `C++` directories are scanned and merged. If the same contestant/problem exists in both, the first file found wins.

Accepted language directory names are case-insensitive:

- C++: `C language`, `C`, `C++`, `cpp`, `C Plus Plus`, `C/C++`
- Python: `Python`, `Python3`, `Py`, `Python 3`

### 4.2 Test data

```text
data/
└─crystal/
   ├─1.in
   ├─1.out
   ├─2.in
   └─2.out
```

Answer files normally use `.out`. If the configuration points to `.ans`, the judge also tries `.out`, and vice versa.

### 4.3 Output

```text
output/
├─result.csv
├─summary.csv
├─detail.json
├─report.md
├─env.json
├─logs/
└─compile_error/
```

See [Output files](outputs.md) for column definitions.

## 5. Minimal configuration

```yaml
workers: 4

python:
  target_version: "3.7"
  candidates: ["python3.7", "python", "py -3"]
  allow_version_mismatch: true
  require_exact_version: false

problems:
  - id: A
    name: crystal
    title: Crystal
    languages: [cpp, python]
    default_time_limit_ms: 1000
    default_memory_limit_mb: 256
    limits:
      python:
        time_limit_ms: 2500
        memory_limit_mb: 512
    testcases:
      - id: 1
        input: data/crystal/1.in
        answer: data/crystal/1.out
        score: 50
      - id: 2
        input: data/crystal/2.in
        answer: data/crystal/2.out
        score: 50
```

The problem `name` must match the source file name: `crystal.cpp` or `crystal.py`.

For every field, see [Configuration reference](configuration.md).

## 6. First evaluation checklist

- [ ] `--check-env` reports g++ and Python as available.
- [ ] `--dry-run` reports the expected evaluation units and no missing files.
- [ ] Contestant source files are named exactly after the problem `name`.
- [ ] Test data `.in` and `.out` files exist and are readable.
- [ ] The output directory is writable and has enough free space.
- [ ] After judging, `result.csv` and `summary.csv` contain the expected rows.

## 7. Next steps

- [Configuration reference](configuration.md) — all fields, including per-language limits.
- [Evaluation rules](evaluation.md) — statuses, scoring, and Python detection.
- [GUI guide](gui.md) — detailed interface walkthrough.
- [FAQ](faq.md) — common errors such as missing `g++` or Python.
