# 配置参考

Wuyi-judge 通过传给 `--config` 的单个 YAML 或 JSON 文件进行配置。YAML 文件可使用 `.yaml` 或 `.yml` 扩展名；JSON 文件使用 `.json`。两者的字段与嵌套结构完全一致。

## 1. 配置结构

```yaml
checker: ignore_trailing_space
workers: 4
output_limit_bytes: 67108864
compare_max_bytes: 16777216
stderr_excerpt_chars: 2000
stop_on_first_failure: false
keep_temp: false
min_free_mb: 200

python:
  target_version: "3.7"
  candidates: ["python3.7", "python3", "python", "py -3.7", "py -3"]
  allow_version_mismatch: true
  require_exact_version: false
  syntax_check: true

languages:
  cpp:
    compiler: g++
    std: c++14
    flags: ["-O2"]
    extension: .cpp
  python:
    extension: .py

problems:
  - id: A
    name: crystal
    title: Crystal
    languages: [cpp, python]
    default_time_limit_ms: 1000
    default_memory_limit_mb: 256
    checker: ignore_trailing_space
    testcases:
      - id: 1
        input: data/crystal/1.in
        answer: data/crystal/1.out
        score: 10
      - id: 2
        input: data/crystal/2.in
        answer: data/crystal/2.out
        score: 20
```

## 2. 顶层字段

| 字段 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `checker` | string | `ignore_trailing_space` | 默认输出检查器 |
| `workers` | integer | `min(4, CPU count)` | 并行评测单元数量 |
| `output_limit_bytes` | integer | `67108864`（64 MiB） | 单个测试点 stdout 的最大字节数；超出则判定为 `OLE` |
| `compare_max_bytes` | integer | `16777216`（16 MiB） | 用于比较的输出最大字节数 |
| `stderr_excerpt_chars` | integer | `2000` | 报告中包含的 stderr 字符数 |
| `stop_on_first_failure` | boolean | `false` | 出现非 AC 结果后跳过后续测试点（`Skipped`） |
| `keep_temp` | boolean | `false` | 保留临时构建/运行目录 |
| `min_free_mb` | integer | `200` | `--check-env` 要求的最小可用磁盘空间（MB） |
| `data_dir` | string | 无 | 默认数据目录；会被 `--data` 覆盖 |
| `python` | mapping | 见第 3 节 | Python 解释器配置 |
| `languages` | mapping | 见第 4 节 | 语言与编译器配置 |
| `problems` | list | 必填 | 题目定义；不得为空 |

## 3. `python`：解释器检测

| 字段 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `target_version` | string | `"3.7"` | 目标 `major.minor` 版本；需保持带引号 |
| `candidates` | list of strings | `python3.7`、`python3`、`python`、`py -3.7`、`py -3` | 按顺序探测的命令；可包含参数 |
| `allow_version_mismatch` | boolean | `true` | 若无精确匹配，回退到其他 Python 3.x |
| `require_exact_version` | boolean | `false` | 若无精确匹配，则拒绝评测 Python |
| `executable` | string | 无 | 手动指定解释器路径；`--python` 优先级更高 |
| `syntax_check` | boolean | `true` | 运行前进行 Python 语法检查；语法错误记为 `CE` |
| `extension` | string | `.py` | Python 源码扩展名 |

探测命令：

```text
<candidate> -c "import sys; print(tuple(sys.version_info[:3])); print(sys.executable)"
```

选择规则：

1. 优先选择 `major.minor` 与 `target_version` 相等的解释器。
2. 若没有，且 `require_exact_version: true`，则拒绝评测 Python。
3. 否则，若 `allow_version_mismatch: true`，则使用其他 Python 3.x，并报告 `version_mismatch`。
4. 若不存在任何 Python 3.x，则将 Python 题目标记为 `NoInterpreter`；C++ 继续评测。

手动覆盖：

```yaml
python:
  executable: "C:/Python37/python.exe"
```

或在命令行中指定：

```bash
python judge.py ... --python "C:/Python37/python.exe"
```

## 4. `languages`：编译器与扩展名

```yaml
languages:
  cpp:
    compiler: g++
    std: c++14
    flags: ["-O2"]
    extension: .cpp
    compile_timeout_ms: 60000
    run_args: []
  python:
    extension: .py
```

| 字段 | 默认值 | 说明 |
|---|---|---|
| `languages.cpp.compiler` | `g++` | 编译器命令或完整路径 |
| `languages.cpp.std` | `c++14` | 以 `-std=c++14` 传入的语言标准 |
| `languages.cpp.flags` | `["-O2"]` | 编译参数；题目级 `compile.cpp_flags` 会替换它们 |
| `languages.cpp.extension` | `.cpp` | C++ 源码扩展名 |
| `languages.cpp.compile_timeout_ms` | `60000` | 编译超时 |
| `languages.cpp.run_args` | `[]` | 追加在可执行文件之后的额外参数 |
| `languages.python.extension` | `.py` | Python 源码扩展名 |

题目的 `languages` 取值为 `cpp` 和 `python`。

## 5. `problems[]`：题目字段

| 字段 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `id` | string | 必填 | 题目 ID，例如 `A`、`B`、`C` |
| `name` | string | 必填 | 英文名称；必须与源文件名一致（区分大小写） |
| `title` | string | 与 `name` 相同 | 报告中显示的标题 |
| `languages` | list | `[cpp, python]` | 支持的语言 |
| `default_time_limit_ms` | integer | `1000` | 默认时间限制（毫秒） |
| `default_memory_limit_mb` | integer | `256` | 默认内存限制（MB） |
| `checker` | string | 顶层 `checker` | 默认检查器 |
| `limits` | mapping | 无 | 按语言覆盖时间/内存限制 |
| `compile` | mapping | 无 | 编译覆盖项 |
| `run` | mapping | 无 | 运行时参数覆盖项 |
| `testcases` | list | 必填 | 非空的测试点列表 |

### 5.1 题目级 `compile`

| 字段 | 说明 |
|---|---|
| `compile.cpp_flags` | 字符串列表；替换语言级的 `flags` |
| `compile.python_syntax_check` | 布尔值；覆盖全局 `python.syntax_check` |

### 5.2 题目级 `run`

| 字段 | 说明 |
|---|---|
| `run.cpp_args` | 追加在 C++ 可执行文件之后的参数 |
| `run.python_args` | 追加在 `python source.py` 之后的参数 |

## 6. `testcases[]`：测试点字段

| 字段 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `id` | string | 自动索引 | 测试点标识 |
| `input` | string | 必填 | 输入文件路径，通常为 `.in` |
| `answer` | string | 必填 | 答案文件路径，通常为 `.out`；也接受 `.ans` |
| `score` | number | `0` | 该测试点的分值；题目总分必须大于 0 |
| `time_limit_ms` | integer | 继承 | 该测试点的通用时间限制 |
| `memory_limit_mb` | integer | 继承 | 该测试点的通用内存限制 |
| `limits` | mapping | 无 | 该测试点按语言的覆盖项 |
| `checker` | string | 继承 | `ignore_trailing_space` 或 `strict` |

块式写法：

```yaml
testcases:
  - id: 1
    input: data/crystal/1.in
    answer: data/crystal/1.out
    score: 10
```

内联写法：

```yaml
testcases:
  - { id: 1, input: data/crystal/1.in, answer: data/crystal/1.out, score: 10 }
  - { id: 2, input: data/crystal/2.in, answer: data/crystal/2.out, score: 20 }
```

## 7. 按语言设置限制

在题目级或测试点级使用 `limits`：

```yaml
problems:
  - id: A
    name: crystal
    title: Crystal
    languages: [cpp, python]
    default_time_limit_ms: 1000
    default_memory_limit_mb: 256
    limits:
      cpp:
        time_limit_ms: 1000
        memory_limit_mb: 256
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
        limits:
          python:
            time_limit_ms: 3000
```

给定测试点与语言时的解析顺序：

1. 测试点 `limits.<language>`
2. 显式的测试点 `time_limit_ms` / `memory_limit_mb`
3. 题目 `limits.<language>`
4. 题目 `default_time_limit_ms` / `default_memory_limit_mb`
5. 内置默认值 `1000 ms / 256 MB`

注意事项：

- 若仅指定 `python`，则 C++ 使用通用默认值。
- 显式的测试点通用 `time_limit_ms` 会覆盖题目中 Python 专用值。若只想放宽 Python，建议使用 `limits.python`，避免设置测试点通用值。
- `detail.json` 会记录每个测试点实际生效的 `time_limit_ms` 和 `memory_limit_mb`。
- `report.md` 与 GUI 校验日志会显示按语言区分的限制。

## 8. 数据路径解析

`input` 与 `answer` 可为绝对路径或相对路径。相对路径按以下顺序查找：

1. `<data-dir>/<problem-name>/`
2. `<data-dir>/`
3. `<config-dir>/`
4. `<config-dir>/data/`
5. `<config-dir>/data/<problem-name>/`

推荐写法：

```yaml
input: data/crystal/1.in
answer: data/crystal/1.out
```

或相对于数据目录：

```yaml
input: crystal/1.in
answer: crystal/1.out
```

答案扩展名 `.out` 与 `.ans` 可互换：若配置的文件不存在，会尝试另一种扩展名。

## 9. 检查器

| 取值 | 行为 |
|---|---|
| `ignore_trailing_space` / `default` / `trailing_space` | 忽略行尾空格、制表符、回车符以及末尾空行 |
| `strict` / `exact` | 逐字节比较 |

## 10. 校验

运行：

```bash
python judge.py --config config.yaml --submissions submissions --data data --dry-run
```

检查内容包括：

- YAML/JSON 语法、字段类型与必填字段；
- 重复的题目 `id` 或 `name`；
- 测试点总分大于 0；
- 每个 `input` 与 `answer` 文件是否存在；
- 合法的语言名与检查器；
- 提交目录结构以及评测单元数量。

## 11. 常见 YAML 错误

1. 版本号要加引号：`target_version: "3.7"`；否则 `3.10` 可能被解析为 `3.1`。
2. 缩进使用空格，不要使用制表符。
3. Windows 路径建议使用正斜杠：`C:/mingw64/bin/g++.exe`。
4. 题目 `name` 不得重复；名称不能包含路径分隔符。
5. 所有测试点分值之和必须大于 0。
6. 答案文件通常使用 `.out`；也支持 `.ans`。
7. 按语言的限制嵌套在 `limits` 下，不要写成顶层键。

## 12. 完整示例

```yaml
workers: 4
output_limit_bytes: 1048576
compare_max_bytes: 16777216
stderr_excerpt_chars: 2000
stop_on_first_failure: false
keep_temp: false
min_free_mb: 100

checker: ignore_trailing_space

python:
  target_version: "3.7"
  candidates: ["python3.7", "python3", "python", "py -3.7", "py -3"]
  allow_version_mismatch: true
  require_exact_version: false
  syntax_check: true

languages:
  cpp:
    extension: .cpp
    compiler: g++
    std: c++14
    flags: ["-O2"]
  python:
    extension: .py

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
      - { id: 1, input: data/crystal/1.in, answer: data/crystal/1.out, score: 10 }
      - { id: 2, input: data/crystal/2.in, answer: data/crystal/2.out, score: 20 }
      - { id: 3, input: data/crystal/3.in, answer: data/crystal/3.out, score: 20, time_limit_ms: 1500 }
      - { id: 4, input: data/crystal/4.in, answer: data/crystal/4.out, score: 50, memory_limit_mb: 512 }
```

## 13. JSON

同一结构也可以用 JSON 编写：

```json
{
  "workers": 4,
  "python": {
    "target_version": "3.7",
    "candidates": ["python3.7", "python", "py -3"],
    "allow_version_mismatch": true
  },
  "problems": [
    {
      "id": "A",
      "name": "crystal",
      "title": "Crystal",
      "languages": ["cpp", "python"],
      "default_time_limit_ms": 1000,
      "default_memory_limit_mb": 256,
      "limits": {
        "python": {"time_limit_ms": 2500, "memory_limit_mb": 512}
      },
      "testcases": [
        {"id": 1, "input": "data/crystal/1.in", "answer": "data/crystal/1.out", "score": 50},
        {"id": 2, "input": "data/crystal/2.in", "answer": "data/crystal/2.out", "score": 50}
      ]
    }
  ]
}
```

---

<!-- English version -->

# Configuration Reference

Wuyi-judge is configured with a single YAML or JSON file passed to `--config`. YAML files may use `.yaml` or `.yml`; JSON files use `.json`. Fields and nesting are identical.

## 1. Configuration structure

```yaml
checker: ignore_trailing_space
workers: 4
output_limit_bytes: 67108864
compare_max_bytes: 16777216
stderr_excerpt_chars: 2000
stop_on_first_failure: false
keep_temp: false
min_free_mb: 200

python:
  target_version: "3.7"
  candidates: ["python3.7", "python3", "python", "py -3.7", "py -3"]
  allow_version_mismatch: true
  require_exact_version: false
  syntax_check: true

languages:
  cpp:
    compiler: g++
    std: c++14
    flags: ["-O2"]
    extension: .cpp
  python:
    extension: .py

problems:
  - id: A
    name: crystal
    title: Crystal
    languages: [cpp, python]
    default_time_limit_ms: 1000
    default_memory_limit_mb: 256
    checker: ignore_trailing_space
    testcases:
      - id: 1
        input: data/crystal/1.in
        answer: data/crystal/1.out
        score: 10
      - id: 2
        input: data/crystal/2.in
        answer: data/crystal/2.out
        score: 20
```

## 2. Top-level fields

| Field | Type | Default | Description |
|---|---|---|---|
| `checker` | string | `ignore_trailing_space` | Default output checker |
| `workers` | integer | `min(4, CPU count)` | Number of parallel evaluation units |
| `output_limit_bytes` | integer | `67108864` (64 MiB) | Maximum stdout size per test case; exceeding it yields `OLE` |
| `compare_max_bytes` | integer | `16777216` (16 MiB) | Maximum output size used for comparison |
| `stderr_excerpt_chars` | integer | `2000` | Number of stderr characters included in reports |
| `stop_on_first_failure` | boolean | `false` | Skip later test cases after a non-AC result (`Skipped`) |
| `keep_temp` | boolean | `false` | Keep temporary build/run directories |
| `min_free_mb` | integer | `200` | Minimum free disk space required by `--check-env` |
| `data_dir` | string | none | Default data directory; overridden by `--data` |
| `python` | mapping | see section 3 | Python interpreter configuration |
| `languages` | mapping | see section 4 | Language and compiler configuration |
| `problems` | list | required | Problem definitions; must not be empty |

## 3. `python`: interpreter detection

| Field | Type | Default | Description |
|---|---|---|---|
| `target_version` | string | `"3.7"` | Target `major.minor` version; keep it quoted |
| `candidates` | list of strings | `python3.7`, `python3`, `python`, `py -3.7`, `py -3` | Commands probed in order; may contain arguments |
| `allow_version_mismatch` | boolean | `true` | Fall back to another Python 3.x if no exact match |
| `require_exact_version` | boolean | `false` | Refuse to judge Python if no exact match |
| `executable` | string | none | Manual interpreter path; `--python` has higher priority |
| `syntax_check` | boolean | `true` | Run a Python syntax check before execution; syntax errors become `CE` |
| `extension` | string | `.py` | Python source extension |

Probe command:

```text
<candidate> -c "import sys; print(tuple(sys.version_info[:3])); print(sys.executable)"
```

Selection:

1. Prefer an interpreter whose `major.minor` equals `target_version`.
2. If none and `require_exact_version: true`, refuse to judge Python.
3. Otherwise, if `allow_version_mismatch: true`, use another Python 3.x and report `version_mismatch`.
4. If no Python 3.x exists, mark Python problems `NoInterpreter`; C++ continues.

Manual override:

```yaml
python:
  executable: "C:/Python37/python.exe"
```

Or on the command line:

```bash
python judge.py ... --python "C:/Python37/python.exe"
```

## 4. `languages`: compiler and extensions

```yaml
languages:
  cpp:
    compiler: g++
    std: c++14
    flags: ["-O2"]
    extension: .cpp
    compile_timeout_ms: 60000
    run_args: []
  python:
    extension: .py
```

| Field | Default | Description |
|---|---|---|
| `languages.cpp.compiler` | `g++` | Compiler command or full path |
| `languages.cpp.std` | `c++14` | Language standard passed as `-std=c++14` |
| `languages.cpp.flags` | `["-O2"]` | Compiler flags; problem-level `compile.cpp_flags` replaces them |
| `languages.cpp.extension` | `.cpp` | C++ source extension |
| `languages.cpp.compile_timeout_ms` | `60000` | Compilation timeout |
| `languages.cpp.run_args` | `[]` | Extra arguments appended after the executable |
| `languages.python.extension` | `.py` | Python source extension |

Problem `languages` values are `cpp` and `python`.

## 5. `problems[]`: problem fields

| Field | Type | Default | Description |
|---|---|---|---|
| `id` | string | required | Problem ID, e.g. `A`, `B`, `C` |
| `name` | string | required | English name; must equal the source file name (case-sensitive) |
| `title` | string | same as `name` | Display title used in reports |
| `languages` | list | `[cpp, python]` | Supported languages |
| `default_time_limit_ms` | integer | `1000` | Default time limit in milliseconds |
| `default_memory_limit_mb` | integer | `256` | Default memory limit in MB |
| `checker` | string | top-level `checker` | Default checker |
| `limits` | mapping | none | Per-language time/memory overrides |
| `compile` | mapping | none | Compilation overrides |
| `run` | mapping | none | Runtime argument overrides |
| `testcases` | list | required | Non-empty list of test cases |

### 5.1 Problem-level `compile`

| Field | Description |
|---|---|
| `compile.cpp_flags` | List of strings; replaces the language-level `flags` |
| `compile.python_syntax_check` | Boolean; overrides global `python.syntax_check` |

### 5.2 Problem-level `run`

| Field | Description |
|---|---|
| `run.cpp_args` | Arguments appended after the C++ executable |
| `run.python_args` | Arguments appended after `python source.py` |

## 6. `testcases[]`: test-case fields

| Field | Type | Default | Description |
|---|---|---|---|
| `id` | string | automatic index | Test-case identifier |
| `input` | string | required | Input file path, normally `.in` |
| `answer` | string | required | Answer file path, normally `.out`; `.ans` is also accepted |
| `score` | number | `0` | Score for this test case; total problem score must be greater than 0 |
| `time_limit_ms` | integer | inherited | Generic time limit for this test case |
| `memory_limit_mb` | integer | inherited | Generic memory limit for this test case |
| `limits` | mapping | none | Per-language overrides for this test case |
| `checker` | string | inherited | `ignore_trailing_space` or `strict` |

Block style:

```yaml
testcases:
  - id: 1
    input: data/crystal/1.in
    answer: data/crystal/1.out
    score: 10
```

Inline style:

```yaml
testcases:
  - { id: 1, input: data/crystal/1.in, answer: data/crystal/1.out, score: 10 }
  - { id: 2, input: data/crystal/2.in, answer: data/crystal/2.out, score: 20 }
```

## 7. Per-language limits

Use `limits` at the problem or test-case level:

```yaml
problems:
  - id: A
    name: crystal
    title: Crystal
    languages: [cpp, python]
    default_time_limit_ms: 1000
    default_memory_limit_mb: 256
    limits:
      cpp:
        time_limit_ms: 1000
        memory_limit_mb: 256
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
        limits:
          python:
            time_limit_ms: 3000
```

Resolution order for a given test case and language:

1. Test-case `limits.<language>`
2. Explicit test-case `time_limit_ms` / `memory_limit_mb`
3. Problem `limits.<language>`
4. Problem `default_time_limit_ms` / `default_memory_limit_mb`
5. Built-in default `1000 ms / 256 MB`

Notes:

- If only `python` is specified, C++ uses the generic defaults.
- An explicit test-case generic `time_limit_ms` overrides the problem's Python-specific value. If you only want to relax Python, prefer `limits.python` and avoid a test-case generic value.
- `detail.json` records the effective `time_limit_ms` and `memory_limit_mb` for every test case.
- `report.md` and the GUI validation log show the language-specific limits.

## 8. Data path resolution

`input` and `answer` may be absolute or relative. Relative paths are searched in this order:

1. `<data-dir>/<problem-name>/`
2. `<data-dir>/`
3. `<config-dir>/`
4. `<config-dir>/data/`
5. `<config-dir>/data/<problem-name>/`

Recommended forms:

```yaml
input: data/crystal/1.in
answer: data/crystal/1.out
```

or, relative to the data directory:

```yaml
input: crystal/1.in
answer: crystal/1.out
```

Answer extension `.out` and `.ans` are interchangeable: if the configured file is missing, the other extension is tried.

## 9. Checkers

| Value | Behavior |
|---|---|
| `ignore_trailing_space` / `default` / `trailing_space` | Ignore trailing spaces, tabs, carriage returns, and trailing blank lines |
| `strict` / `exact` | Byte-for-byte comparison |

## 10. Validation

Run:

```bash
python judge.py --config config.yaml --submissions submissions --data data --dry-run
```

Checks include:

- YAML/JSON syntax, field types, and required fields;
- duplicate problem `id` or `name`;
- total test-case score greater than 0;
- existence of every `input` and `answer` file;
- legal language names and checkers;
- submission directory structure and the number of evaluation units.

## 11. Common YAML mistakes

1. Quote version numbers: `target_version: "3.7"`; otherwise `3.10` may be parsed as `3.1`.
2. Use spaces, not tabs, for indentation.
3. Prefer forward slashes in Windows paths: `C:/mingw64/bin/g++.exe`.
4. Do not duplicate problem `name` values; names cannot contain path separators.
5. The sum of all test-case scores must be greater than 0.
6. Answer files normally use `.out`; `.ans` is also supported.
7. Per-language limits are nested under `limits`, not written as top-level keys.

## 12. Full example

```yaml
workers: 4
output_limit_bytes: 1048576
compare_max_bytes: 16777216
stderr_excerpt_chars: 2000
stop_on_first_failure: false
keep_temp: false
min_free_mb: 100

checker: ignore_trailing_space

python:
  target_version: "3.7"
  candidates: ["python3.7", "python3", "python", "py -3.7", "py -3"]
  allow_version_mismatch: true
  require_exact_version: false
  syntax_check: true

languages:
  cpp:
    extension: .cpp
    compiler: g++
    std: c++14
    flags: ["-O2"]
  python:
    extension: .py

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
      - { id: 1, input: data/crystal/1.in, answer: data/crystal/1.out, score: 10 }
      - { id: 2, input: data/crystal/2.in, answer: data/crystal/2.out, score: 20 }
      - { id: 3, input: data/crystal/3.in, answer: data/crystal/3.out, score: 20, time_limit_ms: 1500 }
      - { id: 4, input: data/crystal/4.in, answer: data/crystal/4.out, score: 50, memory_limit_mb: 512 }
```

## 13. JSON

The same structure can be written as JSON:

```json
{
  "workers": 4,
  "python": {
    "target_version": "3.7",
    "candidates": ["python3.7", "python", "py -3"],
    "allow_version_mismatch": true
  },
  "problems": [
    {
      "id": "A",
      "name": "crystal",
      "title": "Crystal",
      "languages": ["cpp", "python"],
      "default_time_limit_ms": 1000,
      "default_memory_limit_mb": 256,
      "limits": {
        "python": {"time_limit_ms": 2500, "memory_limit_mb": 512}
      },
      "testcases": [
        {"id": 1, "input": "data/crystal/1.in", "answer": "data/crystal/1.out", "score": 50},
        {"id": 2, "input": "data/crystal/2.in", "answer": "data/crystal/2.out", "score": 50}
      ]
    }
  ]
}
```
