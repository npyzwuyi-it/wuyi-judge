# 开发指南

Wuyi-judge 是一个小巧、无外部依赖的 Python 包。本页介绍其架构、测评数据流以及可扩展的位置。

## 设计约束

- **仅使用 Python 标准库**（3.7+）。PyYAML 是可选的；当缺少它时使用内置的子集解析器（`yamlmini.py`）。
- **不联网、不安装包、不修改选手代码。**
- **仅使用标准输入/输出。** 选手程序读取 stdin 并写入 stdout。不注入也不需要 `freopen`。
- **每个测例一个进程**，拥有独立的临时目录，因此崩溃或内存暴涨不会影响其他测例或其他选手。

## 模块布局

```text
noijudge/
├─__init__.py     # package docstring and __version__
├─util.py         # statuses, formatting, path helpers, unit keys, free space
├─yamlmini.py     # YAML subset parser (fallback when PyYAML is absent)
├─config.py       # dataclasses, YAML/JSON loading, validation, path resolution, per-language limits
├─discover.py     # scan submissions, build submission units, detect missing/invalid files
├─envcheck.py     # g++ detection, Python interpreter probing, version matching
├─runner.py       # compile C++, run processes, enforce time/memory/output limits, collect stats
├─compare.py      # output checkers (ignore_trailing_space / strict)
├─engine.py       # per-unit judging, status aggregation, ranking, problem statistics
├─report.py       # CSV / JSON / Markdown report writers
├─cli.py          # argparse entry, filters, --dry-run, --check-env, exit codes
└─gui.py          # Tkinter GUI, background evaluation thread
```

入口点：

- `judge.py` → `noijudge.cli.main`
- `judge_gui.py` → `noijudge.gui.main`
- `start_gui.bat` → 图形界面的 Windows 启动器

## 数据流

```text
config.yaml ──load/validate──▶ JudgeConfig
                                  │
submissions/ ──discover──▶ SubmissionUnit[] ──┐
                                  │           │
envcheck (g++, Python) ──▶ Environment ───────┤
                                  │           ▼
                                  │     ThreadPoolExecutor(workers)
                                  │           │  judge_unit(unit, ctx)
                                  │           ▼
                                  │     ProblemResult[]
                                  ▼           │
                            ranking, problem_stats
                                              ▼
                        result.csv / summary.csv / detail.json / report.md / env.json
```

逐步说明：

1. `config.load_config()` 将 YAML 或 JSON 解析为 `JudgeConfig`，校验每个字段，并将 `input`/`answer` 路径解析为绝对路径。
2. `envcheck.detect_environment()` 查找 `g++` 并探测 Python 解释器（默认候选 `python3.7`、`python3`、`python`、`py -3.7`、`py -3`），然后决定回退 / 严格匹配行为。
3. `discover.discover_units()` 遍历 `submissions/<language>/<contestant>/<problem>.<ext>`，为每个（选手、语言、题目）生成一个 `SubmissionUnit`，并标记缺失或过大的文件。
4. 应用筛选（`--language`、`--contestant`、`--problem`）。
5. `engine.run_judge()` 将单元提交到 `ThreadPoolExecutor`；每个工作线程调用 `judge_unit()`。
6. `judge_unit()` 编译（C++）或语法检查（Python）一次，然后通过 `_run_testcase()` 运行每个测例。
7. `_build_ranking()` 和 `_build_problem_stats()` 汇总各单元的结果。
8. `report.write_reports()` 写入所有输出文件。

## 单元测评

`judge_unit()` 按以下顺序执行：

1. 如果源文件缺失或无效 → 返回统一结果（`Missing` / `InvalidFile`），得分为 0。
2. 如果语言为 Python 且没有可用的解释器 → `NoInterpreter`。
3. 准备程序：
   - C++：在临时构建目录中执行 `g++ <flags> -std=<std> source -o exe`；失败 → `CE`。
   - Python：可选的 `compile()` 语法检查；失败 → `CE`。
4. 对每个测例：
   - 使用 `problem.time_limit_for(tc, language)` 和 `problem.memory_limit_for(tc, language)` 确定实际生效的限制。
   - 在全新的临时目录中运行，stdin 来自输入文件，stdout 写入 `user.out`。
   - 使用配置的比较器比较输出。
   - 记录用时、峰值内存、退出码、stdout 大小、stderr 摘录。
   - 如果启用了 `stop_on_first_failure` 且该测例失败，则提前停止。
5. 汇总计数并按严重程度推导题目状态。

状态严重程度顺序：

```text
CE > Missing / InvalidFile / NoInterpreter > TLE / MLE / RE / OLE > WA > AC
```

只有当某个测例为 `AC` 时，题目才获得该测例的分数。

## 按语言设置的限制

`ProblemConfig` 保存 `lang_time_limits` / `lang_memory_limits`，`TestCaseConfig` 保存相同的一对以进行覆盖。解析顺序（优先最高在前）：

1. 测例 `limits.<language>`
2. 测例显式通用 `time_limit_ms` / `memory_limit_mb`
3. 题目 `limits.<language>`
4. 题目默认值
5. 内置 `1000 ms` / `256 MB`

`limits_summary()` 为 `report.md`、GUI 日志、CLI dry-run 和 `--check-env` 渲染已配置的限制。

## 进程执行与限制

`runner.py`：

- 在新的进程组中启动进程，以便可以终止整个进程树。
- 将 stdin 从输入文件重定向，将 stdout 重定向到 `user.out`。
- 通过管道读取 stdout，并在超过 `output_limit_bytes` 时截断 → `OLE`。
- 当墙钟时间超过时间限制时终止进程组 → `TLE`。
- 轮询峰值内存（Windows：峰值工作集；Linux：`VmHWM`）→ `MLE`。

时间以墙钟毫秒计，包含解释器/启动开销。内存以 KB 报告。

## 比较

`compare.py` 实现两种比较器：

- `ignore_trailing_space`（默认）：去除每行行尾的空格/制表符以及末尾空行，然后比较整个文本。
- `strict`：逐字节比较。

在配置校验期间会拒绝未知的比较器名称。

## 添加新的比较器

1. 在 `compare.py` 中添加一个实现，接收期望文本和实际文本并返回结果和消息。
2. 在 `config.py` 的 `CHECKER_ALIASES` 中注册名称。
3. 在 [配置参考](configuration.md) 中记录它。
4. 在你的测试框架下添加测试。

## 添加新语言

1. 扩展 `LANG_ALIASES` 和 `LANG_ORDER`（`config.py`、`report.py`）。
2. 在 `discover.py` 中添加扩展名检测。
3. 在 `engine.py` 和 `runner.py` 中添加准备/运行分支。
4. 如果该语言需要解释器或编译器探测，扩展 `envcheck.py`。
5. 向 `_parse_language_limits` 和 `limits_summary()` 添加 `limits.<language>` 支持。
6. 更新 GUI 语言筛选和显示名称。

## 扩展报告

`report.py` 写入五个产物。`engine.py` 中的 `ProblemResult.to_dict()` 和 `TestcaseResult.to_dict()` 定义 JSON schema；当你新增字段时，请同步更新 [输出文件](outputs.md)。

CSV 单元格文本由 `_csv_text()` 展平（换行 → `；`，空白折叠，截断），因此一条记录始终保持在单行内。

## 版本管理

`noijudge.__version__` 定义在 `noijudge/__init__.py` 中。当行为变化时更新它；根 README 和文档应在同一次改动中一并更新。

## 相关

- [配置参考](configuration.md)
- [测评规则](evaluation.md)
- [输出文件](outputs.md)

---

<!-- English version -->

# Development guide

Wuyi-judge is a small, dependency-free Python package. This page explains the architecture, the evaluation data flow, and where to extend it.

## Design constraints

- **Python standard library only** (3.7+). PyYAML is optional; a built-in subset parser (`yamlmini.py`) is used when it is missing.
- **No network, no package installation, no modification of contestant code.**
- **Standard input/output only.** Contestant programs read stdin and write stdout. No `freopen` is injected or required.
- **One process per test case**, with its own temporary directory, so a crash or memory blow-up cannot affect other test cases or other contestants.

## Module layout

```text
noijudge/
├─__init__.py     # package docstring and __version__
├─util.py         # statuses, formatting, path helpers, unit keys, free space
├─yamlmini.py     # YAML subset parser (fallback when PyYAML is absent)
├─config.py       # dataclasses, YAML/JSON loading, validation, path resolution, per-language limits
├─discover.py     # scan submissions, build submission units, detect missing/invalid files
├─envcheck.py     # g++ detection, Python interpreter probing, version matching
├─runner.py       # compile C++, run processes, enforce time/memory/output limits, collect stats
├─compare.py      # output checkers (ignore_trailing_space / strict)
├─engine.py       # per-unit judging, status aggregation, ranking, problem statistics
├─report.py       # CSV / JSON / Markdown report writers
├─cli.py          # argparse entry, filters, --dry-run, --check-env, exit codes
└─gui.py          # Tkinter GUI, background evaluation thread
```

Entry points:

- `judge.py` → `noijudge.cli.main`
- `judge_gui.py` → `noijudge.gui.main`
- `start_gui.bat` → Windows launcher for the GUI

## Data flow

```text
config.yaml ──load/validate──▶ JudgeConfig
                                  │
submissions/ ──discover──▶ SubmissionUnit[] ──┐
                                  │           │
envcheck (g++, Python) ──▶ Environment ───────┤
                                  │           ▼
                                  │     ThreadPoolExecutor(workers)
                                  │           │  judge_unit(unit, ctx)
                                  │           ▼
                                  │     ProblemResult[]
                                  ▼           │
                            ranking, problem_stats
                                              ▼
                        result.csv / summary.csv / detail.json / report.md / env.json
```

Step by step:

1. `config.load_config()` parses YAML or JSON into `JudgeConfig`, validates every field, and resolves `input`/`answer` paths to absolute paths.
2. `envcheck.detect_environment()` finds `g++` and probes Python interpreters (default candidates `python3.7`, `python3`, `python`, `py -3.7`, `py -3`), then decides fallback / strict-match behavior.
3. `discover.discover_units()` walks `submissions/<language>/<contestant>/<problem>.<ext>` and produces one `SubmissionUnit` per (contestant, language, problem), marking missing or oversized files.
4. Filters (`--language`, `--contestant`, `--problem`) are applied.
5. `engine.run_judge()` submits units to a `ThreadPoolExecutor`; each worker calls `judge_unit()`.
6. `judge_unit()` compiles (C++) or syntax-checks (Python) once, then runs every test case via `_run_testcase()`.
7. `_build_ranking()` and `_build_problem_stats()` aggregate results across units.
8. `report.write_reports()` writes all output files.

## Per-unit evaluation

`judge_unit()` follows this order:

1. If the source is missing or invalid → return a uniform result (`Missing` / `InvalidFile`) with score 0.
2. If the language is Python and no interpreter is available → `NoInterpreter`.
3. Prepare the program:
   - C++: `g++ <flags> -std=<std> source -o exe` in a temporary build directory; failure → `CE`.
   - Python: optional `compile()` syntax check; failure → `CE`.
4. For each test case:
   - Resolve effective limits with `problem.time_limit_for(tc, language)` and `problem.memory_limit_for(tc, language)`.
   - Run in a fresh temporary directory with stdin from the input file and stdout to `user.out`.
   - Compare output with the configured checker.
   - Record time, peak memory, exit code, stdout size, stderr excerpt.
   - Stop early if `stop_on_first_failure` is enabled and the case failed.
5. Aggregate counts and derive the problem status by severity.

Status severity order:

```text
CE > Missing / InvalidFile / NoInterpreter > TLE / MLE / RE / OLE > WA > AC
```

A problem earns a test case's score only when that case is `AC`.

## Per-language limits

`ProblemConfig` stores `lang_time_limits` / `lang_memory_limits`, and `TestCaseConfig` stores the same pair for overrides. Resolution order (highest first):

1. test-case `limits.<language>`
2. test-case explicit generic `time_limit_ms` / `memory_limit_mb`
3. problem `limits.<language>`
4. problem defaults
5. built-in `1000 ms` / `256 MB`

`limits_summary()` renders the configured limits for `report.md`, the GUI log, CLI dry-run, and `--check-env`.

## Process execution and limits

`runner.py`:

- Starts the process in a new process group so the whole tree can be terminated.
- Redirects stdin from the input file and stdout to `user.out`.
- Reads stdout through a pipe and truncates beyond `output_limit_bytes` → `OLE`.
- Kills the process group when wall-clock time exceeds the time limit → `TLE`.
- Polls peak memory (Windows: peak working set; Linux: `VmHWM`) → `MLE`.

Time is wall-clock milliseconds and includes interpreter/startup overhead. Memory is reported in KB.

## Comparison

`compare.py` implements two checkers:

- `ignore_trailing_space` (default): strips trailing spaces/tabs on each line and trailing blank lines, then compares the whole text.
- `strict`: byte-for-byte comparison.

Unknown checker names are rejected during configuration validation.

## Adding a new checker

1. Add an implementation in `compare.py` that takes expected and actual text and returns a result plus message.
2. Register the name in `CHECKER_ALIASES` in `config.py`.
3. Document it in [Configuration reference](configuration.md).
4. Add a test under your test harness.

## Adding a new language

1. Extend `LANG_ALIASES` and `LANG_ORDER` (`config.py`, `report.py`).
2. Add extension detection in `discover.py`.
3. Add a prepare/run branch in `engine.py` and `runner.py`.
4. Extend `envcheck.py` if the language needs an interpreter or compiler probe.
5. Add `limits.<language>` support to `_parse_language_limits` and `limits_summary()`.
6. Update the GUI language filters and display names.

## Extending the report

`report.py` writes five artifacts. `ProblemResult.to_dict()` and `TestcaseResult.to_dict()` in `engine.py` define the JSON schema; keep [Output files](outputs.md) in sync when you add fields.

CSV cell text is flattened by `_csv_text()` (newlines → `；`, whitespace collapsed, truncated), so one record always stays on one line.

## Versioning

`noijudge.__version__` is defined in `noijudge/__init__.py`. Update it when behavior changes; the root README and docs should be updated in the same change.

## Related

- [Configuration reference](configuration.md)
- [Evaluation rules](evaluation.md)
- [Output files](outputs.md)
