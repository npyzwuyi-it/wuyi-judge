# 图形界面指南

Wuyi-judge 包含一个 Tkinter 界面，用于配置目录、运行检查、开始测评以及查看结果。

通过以下方式启动：

```text
start_gui.bat
```

或者：

```bash
python judge_gui.py
```

该界面目前使用中文标注。本页将各标签与其含义进行对照说明。

![Summary tab](../screenshots/gui_summary.png)

## 1. 目录与配置区域

| 字段 | 含义 |
|---|---|
| 配置文件 | 配置文件（`config.yaml` 或 `config.json`） |
| 提交目录 | 按语言和选手组织的提交目录 |
| 数据目录 | 包含测例 `.in` / `.out` 文件的目录 |
| 输出目录 | 报告和日志写入的目录 |

每个字段都有一个 **浏览** 按钮。也可以直接输入路径。

## 2. 筛选与运行选项

| 控件 | 含义 |
|---|---|
| 语言 | 语言筛选：全部 / C++ / Python |
| 准考证号 | 可选的选手筛选；接受逗号分隔的多个值 |
| 题目 | 可选的题目筛选：题目标识或英文名称；逗号分隔 |
| Python 解释器 | 可选的手动指定 Python 解释器路径；留空则自动检测 |
| 并行数 | 并行测评单元数量（1–64） |
| 允许 Python 版本回退 | 当无法获得确切的目标 Python 版本时允许回退 |

## 3. 按钮

| 按钮 | 操作 |
|---|---|
| 环境自检 | 检查 `g++`、Python 解释器、版本匹配、目录和磁盘空间；不运行选手程序 |
| 仅校验配置 | 校验配置、测试数据和提交结构；不运行程序 |
| 开始测评 | 运行测评并生成报告 |
| 使用说明 | 显示一段简短的界面内帮助信息 |
| 打开输出目录 | 打开最近一次的输出目录 |

## 4. 结果标签页

### 4.1 运行日志 (Run log)

显示进度、配置摘要、警告、收集问题以及系统级故障。

### 4.2 成绩总览 (Summary)

每个选手（按语言）一行，包括：

- 排名；
- 总分；
- 总用时；
- AC 与非 AC 的题目数量；
- CE/RE 题目数量；
- 缺失文件或 Python 版本不匹配等备注。

### 4.3 逐题结果 (Per-problem results)

每个选手的每道题一行，包括：

- 得分与满分；
- 汇总后的题目状态；
- 各测例状态的计数；
- 总用时与最大用时；
- 编译信息；
- 错误摘要。

**双击某一行**可打开测例详情窗口。

![Per-problem results](../screenshots/gui_results.png)

### 4.4 测例详情窗口

对每个测例，详情窗口显示：

- 状态与得分；
- 用时与内存；
- 实际生效的时间/内存限制；
- 退出码与信号；
- stdout 大小；
- 比较结果；
- stderr 摘录。

该窗口还提供对完整编译日志和原始详情 JSON 的访问。

### 4.5 环境信息 (Environment)

显示：

- C++ 编译器命令、路径、版本和可用性；
- Python 目标版本、实际版本、路径、精确匹配状态、回退状态以及手动覆盖；
- 候选解释器探测结果；
- 版本风险备注；
- 提交/数据/输出路径以及磁盘检查。

## 5. 推荐工作流程

1. 启动图形界面。
2. 选择配置、提交、数据和输出目录。
3. 设置可选的筛选条件、Python 解释器和并行数。
4. 点击 **环境自检**。继续之前先修复任何编译器或解释器问题。
5. 点击 **仅校验配置**，并确认测评单元数量和数据文件数量。
6. 点击 **开始测评**。
7. 查看 **成绩总览** 和 **逐题结果**；双击各行查看测例详情。
8. 点击 **打开输出目录** 以打开 `result.csv`、`summary.csv`、`detail.json`、`report.md`、`env.json` 和日志。

## 6. 注意事项

- 与命令行一样，图形界面会将报告写入所选的输出目录。
- 运行过程中关闭窗口会终止进程；部分结果可能仍保留在输出目录中。
- 由于测评在后台线程中进行，长时间运行仍能保持响应。
- 测评运行期间按钮会被禁用，以避免输出重叠。

---

<!-- English version -->

# GUI Guide

Wuyi-judge includes a Tkinter interface for configuring directories, running checks, starting evaluations, and inspecting results.

Launch it with:

```text
start_gui.bat
```

or:

```bash
python judge_gui.py
```

The interface is currently labeled in Chinese. This page maps the labels to their meanings.

![Summary tab](../screenshots/gui_summary.png)

## 1. Directory and configuration area

| Field | Meaning |
|---|---|
| 配置文件 | Configuration file (`config.yaml` or `config.json`) |
| 提交目录 | Submissions directory organized by language and contestant |
| 数据目录 | Directory containing test-case `.in` / `.out` files |
| 输出目录 | Directory where reports and logs are written |

Each field has a **浏览** (Browse) button. Paths can also be typed directly.

## 2. Filters and run options

| Control | Meaning |
|---|---|
| 语言 | Language filter: All / C++ / Python |
| 准考证号 | Optional contestant filter; comma-separated values are accepted |
| 题目 | Optional problem filter: problem ID or English name; comma-separated |
| Python 解释器 | Optional manual Python interpreter path; leave empty for automatic detection |
| 并行数 | Number of parallel evaluation units (1–64) |
| 允许 Python 版本回退 | Allows fallback when the exact target Python version is unavailable |

## 3. Buttons

| Button | Action |
|---|---|
| 环境自检 | Check `g++`, Python interpreters, version match, directories, and disk space; does not run contestant programs |
| 仅校验配置 | Validate the configuration, test data, and submission structure; does not run programs |
| 开始测评 | Run the evaluation and generate reports |
| 使用说明 | Show a short in-app help message |
| 打开输出目录 | Open the most recent output directory |

## 4. Result tabs

### 4.1 运行日志 (Run log)

Shows progress, configuration summary, warnings, collection issues, and system-level failures.

### 4.2 成绩总览 (Summary)

One row per contestant (per language), including:

- rank;
- total score;
- total time;
- number of AC and non-AC problems;
- CE/RE problem counts;
- notes such as missing files or Python version mismatch.

### 4.3 逐题结果 (Per-problem results)

One row per contestant per problem, including:

- score and full score;
- aggregated problem status;
- counts for each test-case status;
- total and maximum time;
- compile information;
- error summary.

**Double-click a row** to open the test-case detail window.

![Per-problem results](../screenshots/gui_results.png)

### 4.4 Test-case detail window

For each test case, the detail window shows:

- status and score;
- time and memory;
- time/memory limits actually in effect;
- exit code and signal;
- stdout size;
- comparison result;
- stderr excerpt.

The window also provides access to the full compile log and the raw detail JSON.

### 4.5 环境信息 (Environment)

Shows:

- C++ compiler command, path, version, and availability;
- Python target version, actual version, path, exact-match status, fallback status, and manual override;
- candidate interpreter probe results;
- version-risk notes;
- submissions/data/output paths and disk checks.

## 5. Recommended workflow

1. Launch the GUI.
2. Select the configuration, submissions, data, and output directories.
3. Set optional filters, Python interpreter, and worker count.
4. Click **环境自检**. Fix any compiler or interpreter issue before continuing.
5. Click **仅校验配置** and confirm the number of evaluation units and data files.
6. Click **开始测评**.
7. Review **成绩总览** and **逐题结果**; double-click rows for test-case details.
8. Click **打开输出目录** to open `result.csv`, `summary.csv`, `detail.json`, `report.md`, `env.json`, and logs.

## 6. Notes

- The GUI writes reports to the selected output directory, just like the CLI.
- Closing the window during a run terminates the process; partial results may remain in the output directory.
- Long runs remain responsive because evaluation happens in a background thread.
- Buttons are disabled while an evaluation is running to prevent overlapping output.
