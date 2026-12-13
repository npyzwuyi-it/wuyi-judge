# Wuyi-judge 文档

Wuyi-judge 是一个离线、由配置驱动的 C++14 / Python 程序设计竞赛评测器。它评测评测组收集的源文件，在独立进程中运行每个测试用例，并生成 CSV、JSON 和 Markdown 报告。

本目录包含详细文档。根目录的 [README](../README.md) 提供了简短的项目概览与快速开始。

## 文档导览

| 文档 | 内容 |
|---|---|
| [快速开始](getting-started.md) | 环境要求、安装、首次运行、目录结构 |
| [配置参考](configuration.md) | 每个 YAML/JSON 字段、按语言区分的限制、路径解析 |
| [评测规则](evaluation.md) | 编译、执行、状态、计分、Python 检测 |
| [命令行参考](cli.md) | 命令行选项、示例、退出码 |
| [GUI 指南](gui.md) | 界面布局、按钮、结果标签页、工作流程 |
| [输出文件](outputs.md) | `result.csv`、`summary.csv`、`detail.json`、`report.md`、`env.json` |
| [开发指南](development.md) | 架构、模块、数据流、扩展点 |
| [FAQ](faq.md) | 常见错误与故障排查 |

本目录下每篇文档均为中英双语：先中文，后英文。

## 一览

```bash
# Full evaluation
python judge.py --config config.yaml --submissions submissions --data data --output output

# Environment check only
python judge.py --config config.yaml --submissions submissions --data data --check-env

# Configuration validation only
python judge.py --config config.yaml --submissions submissions --data data --dry-run
```

关键特性：

- 仅使用标准输入/输出；不注入 `freopen`。
- 每个测试用例使用独立的进程和临时目录。
- 每个测试用例各自拥有分数、时间限制、内存限制和 checker。
- 为 C++ 和 Python 提供按语言区分的时间/内存限制。
- 自动检测 Python 解释器，并带有一个目标版本（默认 3.7）。
- 离线运行：不访问网络，也不安装任何软件包。

## 建议阅读顺序

1. [快速开始](getting-started.md) — 安装并运行示例评测。
2. [配置参考](configuration.md) — 定义题目和测试用例。
3. [评测规则](evaluation.md) — 理解状态和计分规则。
4. [命令行](cli.md) 或 [GUI](gui.md) — 选择你的工作流程。
5. [FAQ](faq.md) — 排查环境或数据问题。

---

<!-- English version -->

# Wuyi-judge Documentation

Wuyi-judge is an offline, configuration-driven judge for C++14 / Python programming contests. It evaluates source files collected by the judging team, runs every test case in an isolated process, and produces CSV, JSON, and Markdown reports.

This directory contains the detailed documentation. The root [README](../README.md) gives a short project overview and quick start.

## Documentation map

| Document | Contents |
|---|---|
| [Getting started](getting-started.md) | Requirements, installation, first run, directory layout |
| [Configuration reference](configuration.md) | Every YAML/JSON field, per-language limits, path resolution |
| [Evaluation rules](evaluation.md) | Compilation, execution, statuses, scoring, Python detection |
| [CLI reference](cli.md) | Command-line options, examples, exit codes |
| [GUI guide](gui.md) | Interface layout, buttons, result tabs, workflow |
| [Output files](outputs.md) | `result.csv`, `summary.csv`, `detail.json`, `report.md`, `env.json` |
| [Development guide](development.md) | Architecture, modules, data flow, extension points |
| [FAQ](faq.md) | Common errors and troubleshooting |

Every document in this directory is bilingual: Chinese first, then English.

## At a glance

```bash
# Full evaluation
python judge.py --config config.yaml --submissions submissions --data data --output output

# Environment check only
python judge.py --config config.yaml --submissions submissions --data data --check-env

# Configuration validation only
python judge.py --config config.yaml --submissions submissions --data data --dry-run
```

Key properties:

- Standard input/output only; no `freopen` injection.
- Independent process and temporary directory per test case.
- Per-test-case score, time limit, memory limit, and checker.
- Per-language time/memory limits for C++ and Python.
- Automatic Python interpreter detection with a target version (default 3.7).
- Offline operation: no network access and no package installation.

## Suggested reading order

1. [Getting started](getting-started.md) — install and run the sample evaluation.
2. [Configuration reference](configuration.md) — define problems and test cases.
3. [Evaluation rules](evaluation.md) — understand statuses and scoring.
4. [CLI](cli.md) or [GUI](gui.md) — choose your workflow.
5. [FAQ](faq.md) — troubleshoot environment or data issues.
