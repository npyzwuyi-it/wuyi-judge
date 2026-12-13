# Wuyi-judge

Wuyi-judge 是一个离线、配置驱动的编程题测评机，面向 信息学OI 比赛。读取评卷组按准考证号收集的 C++ / Python 源文件，按题目配置和测试点独立运行，统一输出成绩、用时、测试点状态和错误摘要。

An offline, configuration-driven judge for C++14 / Python programming contests. Standard input/output only — no `freopen` injection, no network access.

## 简介

比赛结束后，评卷组将选手源文件按「语言 / 准考证号 / 题目英文名」整理到提交目录。测评机读取该目录，按题目配置逐测试点启动独立进程，把测试点输入接到 stdin、捕获 stdout/stderr，施加时限、内存和输出限制，比较答案并计分。每个测试点可以单独设置分值、时限、内存和比较方式，C++ 与 Python 也可以使用不同的限制。

主要特点：

- **标准输入输出**：不修改选手代码，不要求、不注入 `freopen`；`cin/cout`、`scanf/printf`、`input/print`、`sys.stdin/sys.stdout` 均可正常评测。
- **测试点独立计分**：每个测试点独立进程、独立临时目录、独立限制；分值可不同。
- **按语言设置限制**：题目或测试点级 `limits` 可分别设置 C++ / Python 的时限与内存。
- **Python 版本探测**：自动探测本机解释器，优先精确匹配目标 3.7；支持版本回退、拒绝回退和手动覆盖。
- **图形界面 + 命令行**：支持全量/过滤、并行评测、`--dry-run`、`--check-env`。
- **统一报告**：`result.csv`、`summary.csv`、`detail.json`、`report.md`、`env.json`，以及编译/运行日志。
- **离线安全**：不访问网络、不安装依赖、不执行选手提交中的无关文件。

## 环境要求

| 组件 | 要求 |
|---|---|
| Python（运行测评机） | 3.7+，建议 3.8+ |
| C++ 编译器 | `g++`（MinGW-w64），支持 `-std=c++14` |
| Python（被测程序） | 目标 3.7，可回退到其他 Python 3.x |
| 网络 | 不需要 |

测评机自身只依赖 Python 标准库；PyYAML 可选，未安装时使用内置 YAML 子集解析器。

## 快速开始

### 图形界面

Windows 下双击：

```text
start_gui.bat
```

或：

```bash
python judge_gui.py
```

在界面中选择配置、提交、数据和输出目录，先点「环境自检」，再点「开始测评」。

### 命令行

```bash
python judge.py \
  --config config.yaml \
  --submissions submissions \
  --data data \
  --output output
```

只评测某个选手的某道 Python 题：

```bash
python judge.py --config config.yaml --submissions submissions --data data \
  --language python --contestant ny-0001 --problem crystal
```

### 环境自检

```bash
python judge.py --config config.yaml --submissions submissions --data data --check-env
```

会检查 C++ 编译器、Python 解释器及版本匹配、目录、磁盘空间和配置合法性，不运行选手程序。

## 目录结构

<img width="1053" height="276" alt="adcb1f3f-19c7-405a-a404-ed5ae7faab3b" src="https://github.com/user-attachments/assets/4e1fa24e-c1b9-46ef-9de6-0c250be2dc3c" />

```text
.
├─judge.py                 # 命令行入口
├─judge_gui.py             # 图形界面入口
├─start_gui.bat            # Windows 启动脚本
├─noijudge/
│  ├─config.py             # 配置加载、校验、路径解析
│  ├─discover.py           # 提交扫描与评测单元生成
│  ├─envcheck.py           # g++ / Python 解释器探测
│  ├─runner.py             # 编译、运行、超时/内存/输出限制
│  ├─compare.py            # 输出比较器
│  ├─engine.py             # 单题评测与状态汇总
│  ├─report.py             # CSV / JSON / Markdown 报告
│  ├─cli.py                # 命令行参数与流程
│  ├─gui.py                # Tkinter 图形界面
│  ├─yamlmini.py           # 内置 YAML 子集解析器
│  └─util.py               # 通用工具
├─examples/                # 示例配置、提交与数据
├─screenshots/             # 界面截图
├─docs/                    # 详细文档（英文）
│  ├─README.md
│  ├─getting-started.md
│  ├─configuration.md
│  ├─evaluation.md
│  ├─cli.md
│  ├─gui.md
│  ├─outputs.md
│  ├─development.md
│  ├─faq.md
│  └─zh-CN/                # 中文文档
│     ├─manual.md          # 详细操作手册
│     └─guide.md           # 项目文档（分目录版）
└─README.zh-CN.md           # 中文 README
```

## 提交目录

```text
submissions/
├─C language/              # 等价于 C++，也可命名为 C++
│  └─ny-0001/
│        crystal.cpp
│        subway.cpp
└─Python/
   └─ny-0001/
         crystal.py
         subway.py
```

- 每个准考证号一个目录，每题一个源文件。
- 文件名必须等于题目英文名 `name`，大小写敏感。
- C++ 使用 `.cpp`，Python 使用 `.py`。
- 只收集源文件；`.in`、`.out`、`.exe`、`.pyc` 等忽略并记录警告。
- 单文件不超过 100 KiB；超过记 `InvalidFile`。
- 缺题记 `Missing`，该题 0 分，不影响其他选手和题目。
- `C language` 与 `C++` 两个目录会自动合并。

## 数据目录

```text
data/
└─<题目英文名>/
   ├─1.in
   ├─1.out
   ├─2.in
   └─2.out
```

答案文件使用 `.out`；配置为 `.ans` 时也会自动尝试 `.out`。

## 配置示例

```yaml
workers: 4

python:
  target_version: "3.7"
  candidates: ["python3.7", "python3", "python", "py -3.7", "py -3"]
  allow_version_mismatch: true
  require_exact_version: false

problems:
  - id: A
    name: crystal
    title: 水晶
    languages: [cpp, python]
    default_time_limit_ms: 1000
    default_memory_limit_mb: 256
    checker: ignore_trailing_space
    limits:
      python:
        time_limit_ms: 2500
        memory_limit_mb: 512
    testcases:
      - id: 1
        input: data/crystal/1.in
        answer: data/crystal/1.out
        score: 10
      - id: 2
        input: data/crystal/2.in
        answer: data/crystal/2.out
        score: 20
      - id: 3
        input: data/crystal/3.in
        answer: data/crystal/3.out
        score: 20
        time_limit_ms: 1500
      - id: 4
        input: data/crystal/4.in
        answer: data/crystal/4.out
        score: 50
        memory_limit_mb: 512
```

测试点级 `limits` 还可继续覆盖：

```yaml
      - id: 5
        input: data/crystal/5.in
        answer: data/crystal/5.out
        score: 10
        limits:
          python:
            time_limit_ms: 3000
```

按语言解析限制的优先级：

1. 测试点 `limits.<语言>`
2. 测试点显式写出的 `time_limit_ms` / `memory_limit_mb`
3. 题目 `limits.<语言>`
4. 题目 `default_time_limit_ms` / `default_memory_limit_mb`

## 评测状态

<img width="1731" height="165" alt="a38e66e0-9cb9-4df6-9418-e9cfc76178dd" src="https://github.com/user-attachments/assets/e6aa4616-452e-4861-a1b2-4b53c643fc4b" />

| 状态 | 含义 |
|---|---|
| `AC` | 答案正确 |
| `WA` | 答案错误 |
| `TLE` | 超时 |
| `MLE` | 超内存 |
| `RE` | 运行时错误、非 0 退出码、崩溃或异常 |
| `CE` | 编译错误；Python 语法错误也记 CE |
| `OLE` | 输出超限 |
| `Missing` | 缺源文件 |
| `InvalidFile` | 文件名、扩展名或大小不合规 |
| `NoInterpreter` | 无可用 Python 解释器 |
| `Skipped` | 因前序失败或前置条件跳过 |

仅 `AC` 获得该测试点分值；题得分等于各测试点得分之和。题目状态按严重程度汇总：

```text
CE > Missing/InvalidFile/NoInterpreter > TLE/MLE/RE/OLE > WA > AC
```

## Python 解释器

测评机按候选列表依次执行：

```text
<候选> -c "import sys; print(tuple(sys.version_info[:3])); print(sys.executable)"
```

优先选择版本等于 `target_version` 的解释器；找不到精确匹配时：

- `require_exact_version: true`：拒绝评测 Python 题；
- 否则 `allow_version_mismatch: true`：回退到其他 Python 3.x，并在报告中标注 `version_mismatch`；
- 完全没有解释器：Python 题记 `NoInterpreter`，C++ 继续评测。

手动指定优先于自动探测：

```bash
python judge.py ... --python "C:/Python37/python.exe"
```

报告会记录目标版本、实际版本、解释器路径、是否精确匹配、是否回退和候选列表。

## 输出文件

```text
output/
├─result.csv        # 每选手每题一行
├─summary.csv       # 每选手一行，含排名
├─detail.json       # 每个测试点详情
├─report.md         # 环境、配置、排名、题目统计、错误汇总
├─env.json          # 编译器与 Python 探测结果
├─logs/             # 编译/运行日志
└─compile_error/    # 编译错误完整日志
```

`result.csv` 会输出缺题行（得分 0、状态 `Missing`）；`summary.csv` 按总分降序、总用时升序排名。

## 开发说明

无构建步骤、无第三方运行时依赖。修改后可直接运行：

```bash
python -m compileall -q noijudge judge.py judge_gui.py
python judge_gui.py
```

模块职责：

| 模块 | 职责 |
|---|---|
| `config.py` | 配置解析、字段校验、按语言限制解析、数据路径解析 |
| `discover.py` | 语言/选手/题目扫描、文件大小与命名检查 |
| `envcheck.py` | g++、Python 候选解释器探测 |
| `runner.py` | 编译、启动独立进程、限制与进程组清理 |
| `compare.py` | 忽略行末空格/严格比较 |
| `engine.py` | 单题测试点评测、状态与分数汇总 |
| `report.py` | 五类报告与日志生成 |
| `cli.py` / `gui.py` | 命令行与图形界面 |

## 文档

- [英文文档索引](docs/README.md)：英文版详细文档（`docs/`）。

## 安全与离线

- 评测过程不访问网络。
- 不安装 Python 包，不修改系统环境。
- 只读取提交目录中的源文件，不执行无关文件。
- 每个测试点使用独立临时目录，超限时杀进程组。
- 建议在比赛专用机器或隔离环境中运行。

## 许可证

本仓库尚未附带 `LICENSE` 文件。正式开源前请根据比赛或组织要求补充许可证（例如 MIT、Apache-2.0）。

## 贡献

<table>
  <tbody>
    <tr>
      <td align="center" valign="top" width="11.11%"><a href="https://github.com/jiugulixiaoniu"><img width=110 height=110 alt="image" src="https://avatars.githubusercontent.com/u/172874396" /><br /><sub><b>jiugulixiaoniu</b></sub></a><br /><a href="#content-jiugulixiaoniu" title="Content">🖋</a> <a href="#code-jiugulixiaoniu" title="Code">💻</a> <a href="#maintenance-jiugulixiaoniu" title="Maintenance">🚧</a></td>
    </tr>
  </tbody>
</table>

欢迎提交 Issue 或 Pull Request。提交前请确保：

- 不包含真实选手信息、比赛数据或密钥；
- 配置示例使用匿名题目与选手编号；
- 新增功能附带相应的配置说明和验收步骤。

# Wuyi-judge

Wuyi-judge is an offline, configuration-driven programming judge for the OI++ Cup informatics and computer-operation contest. It reads C++ / Python source files collected by the judging team (organized by admission ticket number), runs each problem independently against its test cases, and reports scores, execution time, test-case status statistics, and error summaries.

An offline, configuration-driven judge for C++14 / Python programming contests. Standard input/output only — no `freopen` injection, no network access.

## Overview

After the contest, the judging team collects contestants' source files and arranges them under a directory tree organized by language, admission ticket number, and problem name. Wuyi-judge reads this tree, runs each test case in an isolated process, feeds the input through stdin, captures stdout/stderr, enforces time/memory/output limits, compares the output, and computes the score. Each test case can have its own score, time limit, memory limit, and checker; C++ and Python can use different limits.

Highlights:

- **Standard input/output**: contestant code is never modified. `freopen` is neither required nor injected. `cin/cout`, `scanf/printf`, `input/print`, and `sys.stdin/sys.stdout` all work.
- **Independent test cases**: each test case runs in its own process and temporary directory with its own limits; scores may differ per test case.
- **Per-language limits**: problem-level or test-case-level `limits` can set different time and memory limits for C++ and Python.
- **Python interpreter detection**: automatically probes local interpreters, preferring an exact match for Python 3.7. Supports version fallback, strict matching, and manual override.
- **GUI and CLI**: full runs, filtering, parallel evaluation, `--dry-run`, and `--check-env`.
- **Unified reports**: `result.csv`, `summary.csv`, `detail.json`, `report.md`, `env.json`, plus compile/run logs.
- **Offline and safe**: no network access, no package installation, and no execution of unrelated files from submissions.

## Requirements

| Component | Requirement |
|---|---|
| Python (runs the judge) | 3.7+, 3.8+ recommended |
| C++ compiler | `g++` (MinGW-w64) with `-std=c++14` support |
| Python (contestant programs) | Target 3.7; other Python 3.x may be used as fallback |
| Network | Not required |

The judge itself depends only on the Python standard library. PyYAML is optional; if it is unavailable, a built-in YAML subset parser is used.

## Quick start

### GUI

On Windows, double-click:

```text
start_gui.bat
```

Or run:

```bash
python judge_gui.py
```

Select the configuration, submissions, data, and output directories, then click **Environment Check** followed by **Start Judging**.

### CLI

```bash
python judge.py \
  --config config.yaml \
  --submissions submissions \
  --data data \
  --output output
```

Judge only one contestant's Python solution for one problem:

```bash
python judge.py --config config.yaml --submissions submissions --data data \
  --language python --contestant ny-0001 --problem crystal
```

### Environment check

```bash
python judge.py --config config.yaml --submissions submissions --data data --check-env
```

This checks the C++ compiler, Python interpreters and version matching, directories, free disk space, and configuration validity. It does not run contestant programs.

## Repository layout

```text
.
├─judge.py                 # CLI entry point
├─judge_gui.py             # GUI entry point
├─start_gui.bat            # Windows launcher
├─noijudge/
│  ├─config.py             # Configuration loading, validation, path resolution
│  ├─discover.py           # Submission scanning and evaluation units
│  ├─envcheck.py           # g++ / Python interpreter detection
│  ├─runner.py             # Compilation, process execution, limits
│  ├─compare.py            # Output checkers
│  ├─engine.py             # Per-problem evaluation and status aggregation
│  ├─report.py             # CSV / JSON / Markdown reports
│  ├─cli.py                # Command-line flow
│  ├─gui.py                # Tkinter GUI
│  ├─yamlmini.py           # Built-in YAML subset parser
│  └─util.py               # Shared utilities
├─examples/                # Example configuration, submissions, and data
├─screenshots/             # UI screenshots
├─docs/
│  ├─README.md             # Documentation index
│  ├─getting-started.md
│  ├─configuration.md
│  ├─evaluation.md
│  ├─cli.md
│  ├─gui.md
│  ├─outputs.md
│  ├─development.md
│  ├─faq.md
│  └─zh-CN/
│     ├─manual.md          # Chinese operation manual
│     └─guide.md           # Chinese project guide
├─README.zh-CN.md          # Chinese README
└─...
```

## Submission layout

```text
submissions/
├─C language/              # Equivalent to C++; C++/ is also accepted
│  └─ny-0001/
│        crystal.cpp
│        subway.cpp
└─Python/
   └─ny-0001/
         crystal.py
         subway.py
```

- One directory per admission ticket number; one source file per problem.
- The file name must match the problem's `name` exactly (case-sensitive).
- C++ uses `.cpp`; Python uses `.py`.
- Only source files are collected. `.in`, `.out`, `.exe`, `.pyc`, etc. are ignored with a warning.
- A source file must not exceed 100 KiB; larger files are marked `InvalidFile`.
- Missing problems are marked `Missing` and score 0 without affecting other problems.
- `C language` and `C++` directories are merged automatically.

## Data layout

```text
data/
└─<problem-name>/
   ├─1.in
   ├─1.out
   ├─2.in
   └─2.out
```

Answer files use `.out`. If the configuration uses `.ans`, Wuyi-judge will also try `.out` (and vice versa).

## Configuration example

```yaml
workers: 4

python:
  target_version: "3.7"
  candidates: ["python3.7", "python3", "python", "py -3.7", "py -3"]
  allow_version_mismatch: true
  require_exact_version: false

problems:
  - id: A
    name: crystal
    title: Crystal
    languages: [cpp, python]
    default_time_limit_ms: 1000
    default_memory_limit_mb: 256
    checker: ignore_trailing_space
    limits:
      python:
        time_limit_ms: 2500
        memory_limit_mb: 512
    testcases:
      - id: 1
        input: data/crystal/1.in
        answer: data/crystal/1.out
        score: 10
      - id: 2
        input: data/crystal/2.in
        answer: data/crystal/2.out
        score: 20
      - id: 3
        input: data/crystal/3.in
        answer: data/crystal/3.out
        score: 20
        time_limit_ms: 1500
      - id: 4
        input: data/crystal/4.in
        answer: data/crystal/4.out
        score: 50
        memory_limit_mb: 512
```

Per-test-case language overrides are also supported:

```yaml
      - id: 5
        input: data/crystal/5.in
        answer: data/crystal/5.out
        score: 10
        limits:
          python:
            time_limit_ms: 3000
```

Limit resolution order:

1. Test-case `limits.<language>`
2. Explicit test-case `time_limit_ms` / `memory_limit_mb`
3. Problem `limits.<language>`
4. Problem `default_time_limit_ms` / `default_memory_limit_mb`

For the full configuration reference, see [docs/configuration.md](docs/configuration.md).

## Test-case statuses

| Status | Meaning |
|---|---|
| `AC` | Accepted |
| `WA` | Wrong answer |
| `TLE` | Time limit exceeded |
| `MLE` | Memory limit exceeded |
| `RE` | Runtime error, non-zero exit code, crash, or exception |
| `CE` | Compilation error; Python syntax errors are also CE |
| `OLE` | Output limit exceeded |
| `Missing` | Source file missing |
| `InvalidFile` | Invalid file name, extension, or size |
| `NoInterpreter` | No usable Python interpreter |
| `Skipped` | Skipped due to a previous failure or precondition |

Only `AC` earns the test-case score. A problem score is the sum of its test-case scores. Problem status is aggregated by severity:

```text
CE > Missing/InvalidFile/NoInterpreter > TLE/MLE/RE/OLE > WA > AC
```

## Python interpreter detection

For each candidate command, Wuyi-judge runs:

```text
<candidate> -c "import sys; print(tuple(sys.version_info[:3])); print(sys.executable)"
```

Selection rules:

- Prefer an interpreter whose major/minor version equals `target_version`.
- If no exact match exists:
  - `require_exact_version: true` → refuse to judge Python;
  - otherwise, with `allow_version_mismatch: true`, fall back to another Python 3.x and mark `version_mismatch`;
  - otherwise refuse to judge Python.
- If no interpreter is available, Python problems are marked `NoInterpreter` while C++ continues normally.

Manual override:

```bash
python judge.py ... --python "C:/Python37/python.exe"
```

Reports record the target version, actual version, interpreter path, exact-match flag, fallback flag, and candidate list.

## Output files

```text
output/
├─result.csv        # One row per contestant per problem
├─summary.csv       # One row per contestant, including rank
├─detail.json       # Per-test-case details
├─report.md         # Environment, configuration, ranking, problem stats, errors
├─env.json          # Compiler and Python detection results
├─logs/             # Compile/run logs
└─compile_error/    # Full compilation error logs
```

`result.csv` includes rows for missing submissions (score 0, status `Missing`). `summary.csv` is sorted by total score descending and total time ascending.

## Development

No build step and no third-party runtime dependencies. After making changes:

```bash
python -m compileall -q noijudge judge.py judge_gui.py
python judge_gui.py
```

Module responsibilities:

| Module | Responsibility |
|---|---|
| `config.py` | Configuration parsing, validation, per-language limits, data paths |
| `discover.py` | Language/contestant/problem scanning and file checks |
| `envcheck.py` | g++ and Python interpreter detection |
| `runner.py` | Compilation, process execution, limits, process-group cleanup |
| `compare.py` | Output comparison |
| `engine.py` | Per-problem evaluation, status and score aggregation |
| `report.py` | Five report types and logs |
| `cli.py` / `gui.py` | CLI and GUI |

## Documentation

- [Documentation index](docs/README.md)
- [Getting started](docs/getting-started.md)
- [Configuration reference](docs/configuration.md)
- [Evaluation rules](docs/evaluation.md)
- [CLI reference](docs/cli.md)
- [GUI guide](docs/gui.md)
- [Output files](docs/outputs.md)
- [Development guide](docs/development.md)
- [FAQ](docs/faq.md)

## Security and offline operation

- No network access during judging.
- No package installation and no system-environment changes.
- Only source files under the submissions directory are read; unrelated files are not executed.
- Each test case uses an isolated temporary directory; process groups are killed on limit violations.
- Run the judge on a dedicated contest machine or in an isolated environment.

## License

This repository does not yet include a `LICENSE` file. Before publishing, add a license appropriate for your contest or organization (for example, MIT or Apache-2.0).

## Contributing

<table>
  <tbody>
    <tr>
      <td align="center" valign="top" width="11.11%"><a href="https://github.com/jiugulixiaoniu"><img width=110 height=110 alt="image" src="https://avatars.githubusercontent.com/u/172874396" /><br /><sub><b>jiugulixiaoniu</b></sub></a><br /><a href="#content-jiugulixiaoniu" title="Content">🖋</a> <a href="#code-jiugulixiaoniu" title="Code">💻</a> <a href="#maintenance-jiugulixiaoniu" title="Maintenance">🚧</a></td>
    </tr>
  </tbody>
</table>

Issues and pull requests are welcome. Before submitting:

- Do not include real contestant information, contest data, or secrets.
- Use anonymized problem names and contestant IDs in examples.
- Include configuration documentation and acceptance steps for new features.
