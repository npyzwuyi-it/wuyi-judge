# 输出文件

每次运行都会向输出目录写入一组固定的文件：

```text
output/
├─result.csv          # one row per contestant × language × problem
├─summary.csv         # one row per contestant × language (ranking)
├─detail.json         # complete machine-readable result
├─report.md           # human-readable Markdown report
├─env.json            # compiler / interpreter / path environment
├─logs/               # compile logs and per-test-case stderr
└─compile_error/      # copies of failed compile logs, easy to collect
```

所有文本文件均为 UTF-8 编码。CSV 文件写入时带 UTF-8 BOM（`utf-8-sig`），以便 Excel 打开时中文显示正确。

> **列名使用中文。** 报告内容面向中文赛事工作人员做了本地化；下面列出的表头同时给出其英文含义，以保证表结构无歧义。数据值（如状态码 `AC`、`WA`、`TLE`……，语言名 `C++`、`Python`，以及数字）与语言无关。

## result.csv

每行对应一个（选手、语言、题目）组合。行按选手排序，其次按语言（`C++` 排在 `Python` 之前），最后按配置中的题目顺序排序。

| 列名 | 英文含义 |
|---|---|
| `准考证号` | Contestant ID (admission ticket number) |
| `语言` | Language (`C++` or `Python`) |
| `题号` | Problem ID from the configuration |
| `题目英文名` | Problem English name (directory name) |
| `得分` | Score obtained for this problem |
| `满分` | Full score of the problem (sum of test-case scores) |
| `题目状态` | Aggregated problem status |
| `AC数` | Number of AC test cases |
| `WA数` | Number of WA test cases |
| `TLE数` | Number of TLE test cases |
| `MLE数` | Number of MLE test cases |
| `RE数` | Number of RE test cases |
| `CE数` | Number of CE test cases |
| `OLE数` | Number of OLE test cases |
| `Missing数` | Number of missing source files |
| `InvalidFile数` | Number of invalid source files |
| `NoInterpreter数` | Number of test cases skipped for a missing interpreter |
| `Skipped数` | Number of test cases skipped after an early failure |
| `总测试点数` | Total number of test cases for the problem |
| `总用时ms` | Sum of test-case execution time, in milliseconds |
| `最大用时ms` | Slowest single test case, in milliseconds |
| `编译信息` | Compilation summary (single line, max 200 chars) |
| `错误摘要` | Error summary (single line, max 500 chars) |

说明：

- 多行的编译器消息和 stderr 摘录会被展平：换行符替换为 `；`，连续空白折叠，因此一条记录始终只占一行 CSV。
- 当启用 `stop_on_first_failure` 且评测提前停止时，`Skipped数` 不为零。
- 源文件缺失时仍会生成一行，得分为 `0`，状态为 `Missing`。

## summary.csv

每行对应一个（选手、语言）组合，按排名、语言、准考证号排序。

| 列名 | 英文含义 |
|---|---|
| `排名` | Rank (1-based) |
| `准考证号` | Contestant ID |
| `语言` | Language |
| `总分` | Total score across all problems |
| `总用时ms` | Total execution time, in milliseconds |
| `AC题数` | Number of fully AC problems |
| `非AC题数` | Number of non-AC problems |
| `CE题数` | Number of problems with CE |
| `RE题数` | Number of problems with RE |
| `备注` | Notes (non-AC problem list, warnings) |

排名规则：总分高者在前；总分相同时，总用时少者在前。

如果某位选手同时提交了 C++ 和 Python，两个提交会作为两条独立的排名记录出现。

## detail.json

完整的评测结果。顶层结构如下：

```json
{
  "meta": {
    "generated_at": "2026-01-01T12:00:00+08:00",
    "started_at": "...",
    "finished_at": "...",
    "duration_ms": 12345,
    "config": "...",
    "submissions": "...",
    "data": "...",
    "output": "...",
    "workers": 4,
    "filters": { "languages": [], "contestants": [], "problems": [] },
    "time_unit": "ms",
    "memory_unit": "KB（峰值工作集/峰值常驻内存）",
    "system_failures": []
  },
  "environment": { "...": "same structure as env.json" },
  "warnings": ["..."],
  "results": [ "...": "one object per problem result" ],
  "ranking": [ "...": "same data as summary.csv" ],
  "problem_stats": [ "...": "per problem and language statistics" ]
}
```

`results` 中的每个元素包含：

```json
{
  "contestant": "ny-0001",
  "language": "cpp",
  "problem": { "id": "A", "name": "crystal", "title": "水晶" },
  "score": 100,
  "full_score": 100,
  "status": "AC",
  "counts": { "AC": 10, "WA": 0, "TLE": 0 },
  "total_time_ms": 1050,
  "max_time_ms": 135,
  "compile_info": "编译通过",
  "error_summary": "",
  "source": "...",
  "compile_log": "logs/ny-0001__cpp__crystal__1a2b3c4d/compile.log",
  "testcases": [
    {
      "id": "1",
      "status": "AC",
      "score": 10,
      "time_ms": 95,
      "memory_kb": 3200,
      "exit_code": 0,
      "signal": null,
      "stdout_bytes": 42,
      "stderr_excerpt": "",
      "compare_result": "AC",
      "compare_message": "",
      "time_limit_ms": 1000,
      "memory_limit_mb": 256,
      "checker": "ignore_trailing_space",
      "input": "data/p1/1.in",
      "answer": "data/p1/1.out",
      "note": ""
    }
  ]
}
```

每个测试点的 `time_limit_ms` 和 `memory_limit_mb` 是**按语言解析后的实际生效限制**，因此 JSON 中显示的正是该语言实际执行的限制值。

## report.md

供人阅读的 Markdown 报告，包含八个部分：

1. 概要 —— 目录、耗时、并发数、筛选条件。
2. 运行环境 —— 编译器、Python 目标/实际版本、候选探测结果、版本风险提示。
3. 配置摘要 —— 每题的可用语言、满分、测试点数量及分值、实际生效限制（`limits_summary()`，含按语言的覆盖配置）、比对器。
4. 排名 —— 与 `summary.csv` 相同的表格。
5. 题目统计 —— 参与人数、AC 人数、平均分/最高分、各状态的测试点计数。
6. 错误摘要 —— 每个非 AC 题目及其错误摘要。
7. 警告与系统消息 —— 环境警告和系统级失败。
8. 评测规则 —— 关于执行、限制、比对和状态严重程度的简要提醒。

## env.json

记录实际使用的环境：

```json
{
  "generated_at": "...",
  "host": "...",
  "cpp": {
    "available": true,
    "command": "g++",
    "path": "C:/mingw64/bin/g++.exe",
    "version": "g++ (MinGW-W64) 13.2.0",
    "std": "c++14",
    "flags": ["-O2"],
    "error": null
  },
  "python": {
    "available": true,
    "target_version": "3.7",
    "actual_version": "3.12.1",
    "executable": "C:/Python312/python.exe",
    "selected_candidate": "python",
    "manual_override": false,
    "exact_match": false,
    "version_mismatch": true,
    "fallback": true,
    "require_exact_version": false,
    "allow_version_mismatch": true,
    "syntax_check": true,
    "candidates": [
      {
        "spec": "python3.7",
        "found": false,
        "version": null,
        "executable": null,
        "error": "..."
      }
    ],
    "risk_notes": ["实际 Python 3.12 与目标 3.7 不一致……"],
    "error": null
  },
  "paths": { "config": "...", "submissions": "...", "data": "...", "output": "..." },
  "checks": { "submissions_dir": true, "data_dir": true, "output_writable": true, "disk_free_mb": 12345.6, "workers": 4, "units": 12, "duration_ms": 12345 }
}
```

可用 `exact_match` / `version_mismatch` 确认是否确实使用了所要求的 Python 3.7；`risk_notes` 列出了在当前所用版本下可能表现不同的语言特性（海象运算符、`f"{x=}"`、`match`、`list[int]` 等）。

## logs/

```text
logs/
└─<contestant>__<language>__<problem>__<hash>/
   ├─compile.log
   └─tc-<testcase>.stderr.txt
```

- `compile.log` —— 编译器命令、耗时、结果以及完整的编译器输出；对于 Python，其中包含语法检查结果。
- `tc-<id>.stderr.txt` —— 该测试点的原始 stderr，截断至 256 KB。仅当程序产生了 stderr 输出时才会写入。

目录键由清理后的名称与 8 字符 SHA-1 后缀组合而成，因此不同的 ID 在清理后也不会冲突。

## compile_error/

对每次失败的编译（C++ CE、编译器缺失、Python 语法错误）都包含一个 `<same key>.txt`。这是 `logs/<key>/compile.log` 的便捷副本，便于从同一个扁平目录中收集全部编译失败信息。

## 相关

- [评测规则](evaluation.md) —— 状态与计分。
- [配置参考](configuration.md) —— 分值、限制、比对器相关字段。
- [常见问题](faq.md) —— 排查输出相关问题。

---

<!-- English version -->

# Output files

Every run writes a fixed set of files into the output directory:

```text
output/
├─result.csv          # one row per contestant × language × problem
├─summary.csv         # one row per contestant × language (ranking)
├─detail.json         # complete machine-readable result
├─report.md           # human-readable Markdown report
├─env.json            # compiler / interpreter / path environment
├─logs/               # compile logs and per-test-case stderr
└─compile_error/      # copies of failed compile logs, easy to collect
```

All text files are UTF-8. The CSV files are written with a UTF-8 BOM (`utf-8-sig`) so that Excel opens them with correct Chinese characters.

> **Column headers are Chinese.** The report content is localized for Chinese contest staff; the header names below are listed with their English meaning so the schema is unambiguous. Data values such as status codes (`AC`, `WA`, `TLE`, …), language names (`C++`, `Python`), and numbers are language-neutral.

## result.csv

One row per (contestant, language, problem). Rows are sorted by contestant, then language (`C++` before `Python`), then problem order in the configuration.

| Column | English meaning |
|---|---|
| `准考证号` | Contestant ID (admission ticket number) |
| `语言` | Language (`C++` or `Python`) |
| `题号` | Problem ID from the configuration |
| `题目英文名` | Problem English name (directory name) |
| `得分` | Score obtained for this problem |
| `满分` | Full score of the problem (sum of test-case scores) |
| `题目状态` | Aggregated problem status |
| `AC数` | Number of AC test cases |
| `WA数` | Number of WA test cases |
| `TLE数` | Number of TLE test cases |
| `MLE数` | Number of MLE test cases |
| `RE数` | Number of RE test cases |
| `CE数` | Number of CE test cases |
| `OLE数` | Number of OLE test cases |
| `Missing数` | Number of missing source files |
| `InvalidFile数` | Number of invalid source files |
| `NoInterpreter数` | Number of test cases skipped for a missing interpreter |
| `Skipped数` | Number of test cases skipped after an early failure |
| `总测试点数` | Total number of test cases for the problem |
| `总用时ms` | Sum of test-case execution time, in milliseconds |
| `最大用时ms` | Slowest single test case, in milliseconds |
| `编译信息` | Compilation summary (single line, max 200 chars) |
| `错误摘要` | Error summary (single line, max 500 chars) |

Notes:

- Multi-line compiler messages and stderr excerpts are flattened: line breaks are replaced with `；` and repeated whitespace is collapsed, so one record always occupies one CSV row.
- `Skipped数` is non-zero when `stop_on_first_failure` is enabled and evaluation stopped early.
- Missing source files still produce a row, with score `0` and status `Missing`.

## summary.csv

One row per (contestant, language), sorted by rank, then language, then contestant ID.

| Column | English meaning |
|---|---|
| `排名` | Rank (1-based) |
| `准考证号` | Contestant ID |
| `语言` | Language |
| `总分` | Total score across all problems |
| `总用时ms` | Total execution time, in milliseconds |
| `AC题数` | Number of fully AC problems |
| `非AC题数` | Number of non-AC problems |
| `CE题数` | Number of problems with CE |
| `RE题数` | Number of problems with RE |
| `备注` | Notes (non-AC problem list, warnings) |

Ranking rule: higher total score first; ties are broken by lower total time.

If a contestant submitted both C++ and Python, the two submissions appear as separate ranking rows.

## detail.json

The full evaluation result. Top-level structure:

```json
{
  "meta": {
    "generated_at": "2026-01-01T12:00:00+08:00",
    "started_at": "...",
    "finished_at": "...",
    "duration_ms": 12345,
    "config": "...",
    "submissions": "...",
    "data": "...",
    "output": "...",
    "workers": 4,
    "filters": { "languages": [], "contestants": [], "problems": [] },
    "time_unit": "ms",
    "memory_unit": "KB（峰值工作集/峰值常驻内存）",
    "system_failures": []
  },
  "environment": { "...": "same structure as env.json" },
  "warnings": ["..."],
  "results": [ "...": "one object per problem result" ],
  "ranking": [ "...": "same data as summary.csv" ],
  "problem_stats": [ "...": "per problem and language statistics" ]
}
```

Each element of `results` contains:

```json
{
  "contestant": "ny-0001",
  "language": "cpp",
  "problem": { "id": "A", "name": "crystal", "title": "水晶" },
  "score": 100,
  "full_score": 100,
  "status": "AC",
  "counts": { "AC": 10, "WA": 0, "TLE": 0 },
  "total_time_ms": 1050,
  "max_time_ms": 135,
  "compile_info": "编译通过",
  "error_summary": "",
  "source": "...",
  "compile_log": "logs/ny-0001__cpp__crystal__1a2b3c4d/compile.log",
  "testcases": [
    {
      "id": "1",
      "status": "AC",
      "score": 10,
      "time_ms": 95,
      "memory_kb": 3200,
      "exit_code": 0,
      "signal": null,
      "stdout_bytes": 42,
      "stderr_excerpt": "",
      "compare_result": "AC",
      "compare_message": "",
      "time_limit_ms": 1000,
      "memory_limit_mb": 256,
      "checker": "ignore_trailing_space",
      "input": "data/p1/1.in",
      "answer": "data/p1/1.out",
      "note": ""
    }
  ]
}
```

Per-test-case `time_limit_ms` and `memory_limit_mb` are the **effective limits after per-language resolution**, so the JSON shows exactly what was enforced for that language.

## report.md

Human-readable Markdown report with eight sections:

1. Summary — directories, timing, worker count, filters.
2. Runtime environment — compiler, Python target/actual version, candidate probes, version risk notes.
3. Configuration summary — per-problem languages, full score, test-case count and scores, effective limits (`limits_summary()`, including per-language overrides), checker.
4. Ranking — same table as `summary.csv`.
5. Problem statistics — participants, AC count, average/max score, per-status test-case counts.
6. Error summary — every non-AC problem with its error summary.
7. Warnings and system messages — environment warnings and system-level failures.
8. Judging rules — a short reminder of execution, limits, comparison, and status severity.

## env.json

Records the environment actually used:

```json
{
  "generated_at": "...",
  "host": "...",
  "cpp": {
    "available": true,
    "command": "g++",
    "path": "C:/mingw64/bin/g++.exe",
    "version": "g++ (MinGW-W64) 13.2.0",
    "std": "c++14",
    "flags": ["-O2"],
    "error": null
  },
  "python": {
    "available": true,
    "target_version": "3.7",
    "actual_version": "3.12.1",
    "executable": "C:/Python312/python.exe",
    "selected_candidate": "python",
    "manual_override": false,
    "exact_match": false,
    "version_mismatch": true,
    "fallback": true,
    "require_exact_version": false,
    "allow_version_mismatch": true,
    "syntax_check": true,
    "candidates": [
      {
        "spec": "python3.7",
        "found": false,
        "version": null,
        "executable": null,
        "error": "..."
      }
    ],
    "risk_notes": ["实际 Python 3.12 与目标 3.7 不一致……"],
    "error": null
  },
  "paths": { "config": "...", "submissions": "...", "data": "...", "output": "..." },
  "checks": { "submissions_dir": true, "data_dir": true, "output_writable": true, "disk_free_mb": 12345.6, "workers": 4, "units": 12, "duration_ms": 12345 }
}
```

Use `exact_match` / `version_mismatch` to confirm whether the requested Python 3.7 was actually used; `risk_notes` lists language features that may behave differently under the version in use (walrus operator, `f"{x=}"`, `match`, `list[int]`, …).

## logs/

```text
logs/
└─<contestant>__<language>__<problem>__<hash>/
   ├─compile.log
   └─tc-<testcase>.stderr.txt
```

- `compile.log` — the compiler command, duration, result, and full compiler output; for Python it contains the syntax-check result.
- `tc-<id>.stderr.txt` — raw stderr of that test case, truncated to 256 KB. Only written when the program produced stderr output.

The directory key combines a sanitized name and an 8-character SHA-1 suffix, so different IDs never collide after sanitizing.

## compile_error/

Contains `<same key>.txt` for every failed compile (C++ CE, missing compiler, Python syntax error). This is a convenience copy of `logs/<key>/compile.log` so that all compilation failures can be collected from a single flat directory.

## Related

- [Evaluation rules](evaluation.md) — statuses and scoring.
- [Configuration reference](configuration.md) — score, limits, checker fields.
- [FAQ](faq.md) — troubleshooting output problems.
