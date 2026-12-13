# Wuyi-judge 编程题测评机 使用手册

> 适用版本：1.1（图形界面 + 命令行）
> 适用范围：离线、配置驱动的 C++14 / Python 3.x 编程题测评；C++ 与 Python 均使用标准输入输出，不使用、不注入 `freopen`。

---

## 目录

1. [系统概述](#一系统概述)
2. [运行环境与启动方式](#二运行环境与启动方式)
3. [目录与文件约定](#三目录与文件约定)
4. [YAML / JSON 配置详解](#四yaml--json-配置详解)
5. [添加题目与测试点](#五添加题目与测试点)
6. [评测流程与判定规则](#六评测流程与判定规则)
7. [图形界面操作说明](#七图形界面操作说明)
8. [命令行参考](#八命令行参考)
9. [输出文件说明](#九输出文件说明)
10. [常见问题排查](#十常见问题排查)
11. [验收自查清单](#十一验收自查清单)
12. [附录](#十二附录)

---

## 一、系统概述

本测评机用于比赛结束后，由评卷组统一收集选手源文件并离线评测。它不访问网络、不修改选手代码、不执行与题目无关的文件。

主要能力：

- 按「语言目录 / 准考证号目录 / 题目英文名」读取源文件。
- 兼容 `C language` 与 `C++` 两种 C++ 目录名，并会自动合并同名选手。
- 按配置逐测试点独立进程运行，stdin 接 `.in`，stdout 写入临时 `user.out`，stderr 写入日志。
- 每个测试点可独立配置分值、时限、内存、比较方式。
- 自动探测本机 Python 解释器，优先精确匹配目标版本（默认 3.7），支持版本回退或拒绝回退。
- 支持并行评测、按语言/准考证号/题目过滤、`--dry-run`、`--check-env`。
- 输出 `result.csv`、`summary.csv`、`detail.json`、`report.md`、`env.json`，并保留编译/运行日志。

计算机操作题不在本测评机范围内。

---

## 二、运行环境与启动方式

### 2.1 环境要求

| 组件 | 要求 | 说明 |
|---|---|---|
| Python（运行测评机） | 3.7 及以上，建议 3.8+ | 本机已在 Python 3.12 上验证；Tkinter 随 Windows 版 Python 一起安装 |
| C++ 编译器 | `g++`（MinGW-w64） | 评测 C++ 题必需；需支持 `-std=c++14` |
| Python 解释器（被测程序） | 目标 3.7，可回退到其他 3.x | 由测评机自动探测，也可手动指定 |
| 网络 | 不需要 | 全程离线 |

测评机本身不依赖第三方 Python 包；PyYAML 可选，未安装时使用内置 YAML 子集解析器。

### 2.2 启动图形界面

在 Windows 下双击：

```text
start_gui.bat
```

或在命令行运行：

```bash
python judge_gui.py
```

图形界面会自动预填示例目录，也可手动选择实际比赛的配置、提交、数据和输出目录。

### 2.3 启动命令行

```bash
python judge.py --config config.yaml --submissions submissions --data data --output output
```

完整参数见[命令行参考](#八命令行参考)。

### 2.4 先检查环境

正式评测前建议：

```bash
python judge.py --config config.yaml --submissions submissions --data data --check-env
```

`--check-env` 会检查：

- C++ 编译器是否可用及其版本、路径；
- Python 目标版本、实际版本、解释器路径、是否精确匹配、是否回退；
- 提交目录、数据目录是否存在；
- 输出目录是否可写、磁盘剩余空间是否足够；
- 配置与测试点数据是否合法。

环境检查不运行任何选手程序。退出码 `0` 表示通过，`4` 表示未通过。

---

## 三、目录与文件约定

### 3.1 提交目录

评卷组将选手源文件按以下结构整理：

```text
submissions/
├─C language/                # C++ 目录，兼容名；也可使用 C++/
│  ├─ny-0001/
│  │      crystal.cpp
│  │      migrate.cpp
│  │      subway.cpp
│  ├─ny-0002/
│  │      crystal.cpp
│  │      subway.cpp
│  └─ny-0003/
│          crystal.cpp
│          subway.cpp
└─Python/
   ├─ny-0001/
   │      crystal.py
   │      migrate.py
   │      subway.py
   └─ny-0002/
           crystal.py
           subway.py
```

规则：

1. 每个语言目录下，每个准考证号一个子目录。
2. 每题一个源文件，文件名必须严格等于配置中的题目英文名 `name`，大小写敏感：
   - C++：`<name>.cpp`
   - Python：`<name>.py`
3. 只收集源文件。以下文件会被忽略并记录警告：
   `.in`、`.out`、`.ans`、`.exe`、`.pyc`、`.pyo`、`.obj`、`.o`、`.dll`、`.ilk`、`.pdb`、`.zip`、`.rar`、`.7z`、`.tar`、`.gz`、`.txt`、`.log`。
4. 单个源文件不得超过 **100 KiB（102400 字节）**，超过记 `InvalidFile`，原因标注 `FileTooLarge(OLE)`。
5. 缺题记 `Missing`；文件名/扩展名不合规记 `InvalidFile`；该题 0 分，但不影响其他选手和题目。
6. 同一准考证号如果同时出现在 `C language` 与 `C++` 目录中，会合并读取；同名文件以先扫描到的为准。
7. 语言目录名不区分大小写，支持：
   - C++：`C language`、`C`、`C++`、`cpp`、`C Plus Plus`、`C/C++`
   - Python：`Python`、`Python3`、`Py`、`Python 3`

### 3.2 数据目录

推荐结构：

```text
data/
└─<题目英文名>/
   ├─1.in
   ├─1.out
   ├─2.in
   ├─2.out
   └─...
```

答案文件使用 `.out`（本测评机也兼容配置为 `.ans`：当配置的答案文件不存在时，会自动尝试另一扩展名）。

### 3.3 输出目录

评测结束后在输出目录生成：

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

---

## 四、YAML / JSON 配置详解

配置文件支持 YAML（`.yaml` / `.yml`）或 JSON（`.json`），由 `--config` 指定。下文以 YAML 为例；JSON 使用相同的字段名与层级。

### 4.1 整体结构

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
    title: 水晶
    languages: [cpp, python]
    default_time_limit_ms: 1000
    default_memory_limit_mb: 256
    limits:
      python:
        time_limit_ms: 2500
        memory_limit_mb: 512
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

### 4.2 顶层字段

| 字段 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `checker` | 字符串 | `ignore_trailing_space` | 默认比较方式，可被题目/测试点覆盖 |
| `workers` | 整数 | `min(4, CPU 核数)` | 并行评测单元数；也可用 `--workers` 覆盖 |
| `output_limit_bytes` | 整数 | `67108864`（64 MiB） | 单个测试点 stdout 上限；超过记 `OLE` |
| `compare_max_bytes` | 整数 | `16777216`（16 MiB） | 参与比较的最大输出；超过直接记 `WA` |
| `stderr_excerpt_chars` | 整数 | `2000` | 报告中 stderr 摘要保留字符数 |
| `stop_on_first_failure` | 布尔 | `false` | 某测试点非 AC 后，后续测试点是否跳过（记 `Skipped`） |
| `keep_temp` | 布尔 | `false` | 是否保留编译/运行临时目录；也可用 `--keep-temp` |
| `min_free_mb` | 整数 | `200` | 环境检查要求的最低磁盘剩余空间（MB） |
| `data_dir` | 字符串 | 无 | 默认数据目录；可被 `--data` 覆盖 |
| `python` | 映射 | 见 4.3 | Python 解释器探测配置 |
| `languages` | 映射 | 见 4.4 | 语言扩展名、编译器与编译参数 |
| `problems` | 列表 | 必填 | 题目列表，不能为空 |

### 4.3 `python`：Python 解释器探测

| 字段 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `target_version` | 字符串 | `"3.7"` | 目标版本，必须写成 `major.minor`，建议加引号 |
| `candidates` | 字符串列表 | `["python3.7", "python3", "python", "py -3.7", "py -3"]` | 依次尝试的命令，可包含参数（如 `py -3.7`） |
| `allow_version_mismatch` | 布尔 | `true` | 找不到精确匹配时，是否回退到其他 Python 3.x |
| `require_exact_version` | 布尔 | `false` | 为 `true` 时，找不到精确版本就拒绝评测 Python 题 |
| `executable` | 字符串 | 无 | 手动指定解释器路径；命令行 `--python` 优先级更高 |
| `syntax_check` | 布尔 | `true` | 是否在运行前做 Python 语法检查；语法错误记 `CE` |
| `extension` | 字符串 | `.py` | Python 源文件扩展名 |

探测流程：

1. 按 `candidates` 顺序执行
   `python -c "import sys; print(tuple(sys.version_info[:3])); print(sys.executable)"`，
   解析版本号和真实路径。
2. 优先选择 `major.minor` 等于 `target_version` 的解释器（同版本取最高补丁号）。
3. 找不到精确匹配时：
   - `require_exact_version: true` → 拒绝评测 Python，Python 题记 `NoInterpreter`；
   - 否则若 `allow_version_mismatch: true` → 回退到最高的其他 Python 3.x，报告中标注版本不匹配；
   - 否则拒绝评测 Python。
4. 完全找不到 Python 3.x → Python 题全部记 `NoInterpreter`，C++ 题继续正常评测。
5. `--python 路径` 或 `python.executable` 手动指定时，手动值优先；报告中标记 `manual_override`。

报告会记录：目标版本、实际版本、解释器路径、是否精确匹配、是否回退、候选探测列表。

版本差异提示：3.7 不支持海象运算符 `:=`、f-string 调试语法 `f"{x=}"`、`match` 语句、内置泛型 `list[int]` 等。测评机按实际解释器结果判定，不做兼容转换。

### 4.4 `languages`：语言与编译设置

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
| `languages.cpp.compiler` | `g++` | 编译器命令；可写完整路径，如 `C:/mingw64/bin/g++.exe` |
| `languages.cpp.std` | `c++14` | 编译标准，最终命令含 `-std=c++14` |
| `languages.cpp.flags` | `["-O2"]` | 编译参数；题目级 `compile.cpp_flags` 可覆盖 |
| `languages.cpp.extension` | `.cpp` | C++ 源文件扩展名 |
| `languages.cpp.compile_timeout_ms` | `60000` | 单次编译超时 |
| `languages.cpp.run_args` | `[]` | 运行时附加在可执行文件后的参数 |
| `languages.python.extension` | `.py` | Python 源文件扩展名 |

题目 `languages` 只允许 `cpp`、`python`。

### 4.5 `problems[]`：题目级字段

| 字段 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `id` | 字符串 | 必填 | 题号，如 `A`、`B`、`C` |
| `name` | 字符串 | 必填 | 题目英文名，必须与源文件名一致，大小写敏感 |
| `title` | 字符串 | 同 `name` | 中文标题，用于报告 |
| `languages` | 列表 | `[cpp, python]` | 支持语言 |
| `default_time_limit_ms` | 整数 | `1000` | 默认时限（毫秒） |
| `default_memory_limit_mb` | 整数 | `256` | 默认内存（MB） |
| `checker` | 字符串 | 顶层 `checker` | 默认比较方式 |
| `limits` | 映射 | 无 | 按语言覆盖时限/内存，见 4.6.1 |
| `compile` | 映射 | 无 | 可选，见下 |
| `run` | 映射 | 无 | 可选，见下 |
| `testcases` | 列表 | 必填 | 测试点列表，不能为空 |

题目级 `compile`：

| 字段 | 说明 |
|---|---|
| `compile.cpp_flags` | 字符串列表，**替换**语言级 `flags` |
| `compile.python_syntax_check` | 布尔，覆盖全局 `python.syntax_check` |

题目级 `run`：

| 字段 | 说明 |
|---|---|
| `run.cpp_args` | 追加到 C++ 可执行文件后的运行参数 |
| `run.python_args` | 追加到 `python 源文件` 后的运行参数 |

### 4.6 `testcases[]`：测试点级字段

| 字段 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `id` | 字符串 | 自动序号 | 测试点编号 |
| `input` | 字符串 | 必填 | 输入文件路径，通常为 `.in` |
| `answer` | 字符串 | 必填 | 答案文件路径，通常为 `.out`；兼容 `.ans` |
| `score` | 数字 | `0` | 该测试点分值；题目满分为各点之和，总和必须大于 0 |
| `time_limit_ms` | 整数 | 继承题目 | 该点时限覆盖 |
| `memory_limit_mb` | 整数 | 继承题目 | 该点内存覆盖 |
| `limits` | 映射 | 无 | 按语言覆盖该测试点的时限/内存，见 4.6.1 |
| `checker` | 字符串 | 继承题目 | `ignore_trailing_space` 或 `strict` |

块状写法：

```yaml
testcases:
  - id: 1
    input: data/travel/travel1.in
    answer: data/travel/travel1.out
    score: 5
```

行内写法（等价，便于写很多测试点）：

```yaml
testcases:
  - { id: 1,  input: data/travel/travel1.in,  answer: data/travel/travel1.out,  score: 5 }
  - { id: 2,  input: data/travel/travel2.in,  answer: data/travel/travel2.out,  score: 5 }
```

### 4.6.1 按语言设置不同时限与内存

C++ 与 Python 可以分别设置时限、内存。在题目或测试点下增加 `limits`：

```yaml
problems:
  - id: A
    name: travel
    title: 旅游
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
        input: data/travel/travel1.in
        answer: data/travel/travel1.out
        score: 5
      - id: 2
        input: data/travel/travel2.in
        answer: data/travel/travel2.out
        score: 5
        limits:
          python:
            time_limit_ms: 3000
```

生效优先级（同一测试点、同一语言）：

1. 测试点 `limits.<语言>.time_limit_ms` / `memory_limit_mb`
2. 测试点显式写出的 `time_limit_ms` / `memory_limit_mb`
3. 题目 `limits.<语言>`
4. 题目 `default_time_limit_ms` / `default_memory_limit_mb`
5. 内置默认值 `1000 ms / 256 MB`

说明：

- 只写 `python` 时，C++ 仍使用通用默认值。
- 测试点显式写出的通用 `time_limit_ms` 会覆盖题目的 Python 专用值；如果只想给 Python 放宽，请优先使用 `limits.python`，不要同时写测试点通用值。
- `detail.json` 中每个测试点的 `time_limit_ms` / `memory_limit_mb` 是**实际生效值**；`report.md` 的配置摘要也会显示语言差异。
- 典型用法：Python 启动和运行较慢，给 Python 更高时限；同时按需放宽或收紧内存。

### 4.7 数据路径解析规则

`input` / `answer` 可以是绝对路径或相对路径。相对路径依次在以下位置查找：

1. `<数据目录>/<题目英文名>/`
2. `<数据目录>/`
3. `<配置文件所在目录>/`
4. `<配置文件所在目录>/data/`
5. `<配置文件所在目录>/data/<题目英文名>/`

推荐两种写法：

- 相对于数据目录：`input: travel/travel1.in`，运行时 `--data examples/data`；
- 相对于配置文件目录：`input: data/travel/travel1.in`（配置文件在 `examples/`，数据在 `examples/data/travel/`）。

答案文件扩展名 `.out` 与 `.ans` 会自动互相兼容：例如配置 `.ans` 但实际文件是 `.out`，仍能正确找到。

### 4.8 比较方式

| 值 | 含义 |
|---|---|
| `ignore_trailing_space` / `default` / `trailing_space` | 忽略每行行末空格、制表符、回车，并忽略文末空行后全文比较（默认） |
| `strict` / `exact` | 逐字节严格比较 |

### 4.9 配置校验

图形界面点击「仅校验配置」，或命令行运行：

```bash
python judge.py --config config.yaml --submissions submissions --data data --dry-run
```

会检查：

- YAML/JSON 语法、字段类型、必填项；
- 题目 `id` / `name` 是否重复；
- 测试点分值总和是否大于 0；
- 每题测试点文件是否存在；
- 语言名、比较方式是否合法；
- 提交目录结构与预计评测单元数。

校验不会运行选手程序。

### 4.10 常见 YAML 写法注意

1. **版本号加引号**：`target_version: "3.7"`。不加引号可能被解析为数字 `3.7`；`3.10` 更会被误解析为 `3.1`。
2. **不要使用 Tab 缩进**，统一使用空格。
3. Windows 路径建议使用正斜杠：`C:/mingw64/bin/g++.exe`。
4. 列表可写成 `[cpp, python]`，也可写成多行 `- cpp`。
5. 注释用 `#`。
6. 同一题目 `name` 不得重复，且不能包含 `/`、`\`。
7. 所有测试点 `score` 之和必须大于 0。
8. 答案文件推荐 `.out`；如果沿用 `.ans`，测评机会自动尝试 `.out`。

---

## 五、添加题目与测试点

以新增题目「travel / 旅游」为例：

1. **准备数据**：

   ```text
   data/travel/
   ├─travel1.in
   ├─travel1.out
   ├─travel2.in
   ├─travel2.out
   └─...
   ```

2. **修改配置**：

   ```yaml
   problems:
     - id: A
       name: travel
       title: 旅游
       languages: [cpp, python]
       default_time_limit_ms: 1000
       default_memory_limit_mb: 256
       testcases:
         - { id: 1, input: data/travel/travel1.in, answer: data/travel/travel1.out, score: 5 }
         - { id: 2, input: data/travel/travel2.in, answer: data/travel/travel2.out, score: 5 }
   ```

3. **准备提交**：

   ```text
   submissions/C language/ny-0001/travel.cpp
   submissions/Python/ny-0001/travel.py
   ```

4. **先校验**：图形界面「仅校验配置」，或 `--dry-run`。

5. **正式评测**：图形界面「开始测评」，或命令行运行。

如果题目只支持一种语言，将 `languages` 写成 `[cpp]` 或 `[python]`，另一种语言的提交不会被评测，也不会生成对应结果行。

---

## 六、评测流程与判定规则

### 6.1 流程

1. 读取配置并校验测试点文件。
2. 扫描提交目录，为每个「准考证号 × 语言 × 题目」生成评测单元。
3. 探测 C++ 编译器与 Python 解释器。
4. C++ 每题编译一次：`g++ -O2 -std=c++14 源文件 -o prog`。
5. Python 可选语法检查。
6. 每个测试点：
   - 新建独立临时工作目录；
   - stdin 接 `.in` 文件；
   - stdout 写入 `user.out`，stderr 写入日志；
   - 施加时限、内存、输出限制；
   - 结束后杀进程组；
   - 比较输出并判分。
7. 汇总题目状态、选手总分、排名，生成五类报告。

### 6.2 运行命令

C++：

```bash
g++ -O2 -std=c++14 选手.cpp -o prog
prog < 测试点.in > user.out 2> stderr.txt
```

Python：

```bash
<选中解释器> 选手.py < 测试点.in > user.out 2> stderr.txt
```

说明：

- 不修改选手代码，不自动插入 `freopen`。
- `cin/cout`、`scanf/printf`、`input/print`、`sys.stdin/sys.stdout` 均可正常评测。
- 选手自行把 stdout 重定向到文件导致 `user.out` 为空时，按实际捕获结果判分（通常为 WA），不补偿。
- 每个测试点工作目录独立，结束后清理（`keep_temp` / `--keep-temp` 可保留）。

### 6.3 状态定义

| 状态 | 含义 |
|---|---|
| `AC` | 输出与答案一致 |
| `WA` | 输出不一致 |
| `TLE` | 超过时限，被强制终止 |
| `MLE` | 超过内存限制，被强制终止 |
| `RE` | 运行时错误：非 0 退出码、崩溃、Python 异常等 |
| `CE` | 编译错误；Python 语法错误也记 CE（报告中注明） |
| `OLE` | 输出超过 `output_limit_bytes` |
| `Missing` | 缺少源文件 |
| `InvalidFile` | 文件名、扩展名、大小等不合规 |
| `NoInterpreter` | 无可用 Python 解释器 |
| `Skipped` | 因前序测试点失败或前置条件跳过 |

### 6.4 得分与题目状态

- 测试点仅 `AC` 获得该点分值。
- 题得分 = 各测试点得分之和。
- 题目满分 = 各测试点分值之和。
- 题目状态按严重程度汇总：
  `CE > Missing / InvalidFile / NoInterpreter > TLE / MLE / RE / OLE > WA > AC`。
- 编译失败、缺题、无解释器时，该题所有测试点分别记为对应状态（例如 CE 数等于测试点数），得分为 0。

### 6.5 限制与测量

| 项目 | 说明 |
|---|---|
| 时限 | 墙钟时间，包含进程启动与 Python 解释器启动开销 |
| 内存 | KB；Windows 取峰值工作集，Linux 取 VmHWM；通过轮询监控并杀进程 |
| 输出 | 通过管道捕获，达到 `output_limit_bytes` 立即截断并终止，记 `OLE` |
| 语言差异 | 通过题目/测试点 `limits` 分别设置 C++、Python 的时限与内存，见 4.6.1 |
| stderr | 保存前 256 KiB 到日志；报告中摘要默认前 2000 字符 |
| 编译日志 | 完整保存到 `compile_error/` 与 `logs/` |
| 进程组 | 超限时杀整个进程组，避免子进程残留 |

---

## 七、图形界面操作说明

![成绩总览界面](screenshots/gui_summary.png)

### 7.1 区域说明

1. **① 目录与配置**
   - 配置文件：`config.yaml` / `config.json`
   - 提交目录：按语言与准考证号整理后的目录
   - 数据目录：测试点 `.in` / `.out` 所在目录
   - 输出目录：报告生成位置

2. **② 过滤与运行选项**
   - 语言：全部 / C++ / Python
   - 准考证号：可选，多个用逗号分隔
   - 题目：可选，填题号或英文名，多个用逗号分隔
   - Python 解释器：可选，手动指定绝对路径；留空自动探测
   - 并行数：1~64
   - 允许 Python 版本回退：对应 `allow_version_mismatch`

3. **操作按钮**
   - **开始测评**：执行评测，生成报告
   - **环境自检**：只检查编译器和 Python，不运行选手程序
   - **仅校验配置**：只检查配置、数据路径和提交结构
   - **使用说明**：显示简要操作提示
   - **打开输出目录**：打开最近一次输出目录

### 7.2 结果标签页

- **运行日志**：进度、警告、系统级失败信息。
- **成绩总览**：每名选手一行，显示排名、总分、总用时、AC/非 AC 题数等。
- **逐题结果**：每名选手每题一行，显示得分、题目状态、各状态测试点数量、错误摘要。
  - **双击任意一行**可打开该题测试点详情：每个测试点的状态、得分、用时、内存、退出码、信号、stdout 字节数、比较结果、stderr 摘要，并可打开编译日志。
- **环境信息**：C++ 编译器、Python 目标/实际版本、解释器路径、候选列表、风险提示、目录与磁盘检查。

![逐题结果界面](screenshots/gui_results.png)

### 7.3 手动评测步骤

1. 双击 `start_gui.bat` 启动。
2. 选择配置文件、提交目录、数据目录、输出目录。
3. 需要时设置语言、准考证号、题目、Python 解释器、并行数。
4. 建议先点「环境自检」，确认 C++ 与 Python 状态。
5. 点「开始测评」。
6. 完成后在「成绩总览」「逐题结果」查看；双击行查看测试点详情。
7. 点「打开输出目录」查看报告与日志。

---

## 八、命令行参考

### 8.1 参数

| 参数 | 说明 |
|---|---|
| `--config, -c` | 必填，配置文件路径 |
| `--submissions` | 提交目录，默认 `submissions` |
| `--data` | 数据目录，默认取配置 `data_dir` 或配置同级 `data/` |
| `--output, -o` | 输出目录，默认 `output` |
| `--language` | 语言过滤：`cpp`、`python`，可重复或逗号分隔 |
| `--contestant` | 准考证号过滤，可重复或逗号分隔 |
| `--problem` | 题目过滤：题号或英文名，可重复或逗号分隔 |
| `--python` | 手动指定 Python 解释器，优先于自动探测 |
| `--workers` | 并行数，默认取配置 `workers` |
| `--allow-mismatch` | 允许 Python 版本不匹配时回退 |
| `--no-allow-mismatch` | 拒绝 Python 版本回退 |
| `--dry-run` | 只校验配置、数据和提交结构，不运行程序 |
| `--check-env` | 只检查环境，不运行程序 |
| `--keep-temp` | 保留临时目录 |
| `--quiet` | 减少控制台输出 |

### 8.2 常用命令

```bash
# 全量评测
python judge.py --config config.yaml --submissions submissions --data data --output output

# 只评测 Python 的 ny-0001 的 crystal 题
python judge.py --config config.yaml --submissions submissions --data data \
  --language python --contestant ny-0001 --problem crystal

# 环境自检
python judge.py --config config.yaml --submissions submissions --data data --check-env

# 仅校验配置
python judge.py --config config.yaml --submissions submissions --data data --dry-run

# 指定 Python 3.7，并行 8
python judge.py --config config.yaml --submissions submissions --data data \
  --python "C:/Python37/python.exe" --workers 8
```

### 8.3 退出码

| 退出码 | 含义 |
|---|---|
| `0` | 评测完成，无系统级失败 |
| `2` | 配置错误、数据文件缺失、过滤值非法、提交目录不存在、输出目录不可写 |
| `3` | 部分评测单元因系统级原因失败（如缺少 C++ 编译器、无 Python 解释器、内部错误） |
| `4` | `--check-env` 环境检查未通过 |

选手的 WA / TLE / RE 等不会改变退出码，评测正常完成即为 `0`。

---

## 九、输出文件说明

### 9.1 `result.csv`

每名选手每题一行，缺题也会输出。

| 列 | 说明 |
|---|---|
| 准考证号 | 选手目录名 |
| 语言 | C++ / Python |
| 题号 | 配置中的 `id` |
| 题目英文名 | 配置中的 `name` |
| 得分 / 满分 | 题得分与满分 |
| 题目状态 | 按严重程度汇总 |
| AC数 / WA数 / TLE数 / MLE数 / RE数 / CE数 / OLE数 / Missing数 / InvalidFile数 / NoInterpreter数 / Skipped数 | 各状态测试点数量 |
| 总测试点数 | 测试点总数 |
| 总用时ms / 最大用时ms | 毫秒 |
| 编译信息 | 编译通过 / CE / 未编译（缺文件）等 |
| 错误摘要 | 非 AC 测试点状态与编号，单行 |

### 9.2 `summary.csv`

每名选手（按语言区分）一行：

| 列 | 说明 |
|---|---|
| 排名 | 总分降序、总用时升序 |
| 准考证号 / 语言 | |
| 总分 / 总用时ms | |
| AC题数 / 非AC题数 | |
| CE题数 / RE题数 | 题目状态为 CE / RE 的题数 |
| 备注 | 缺题、Python 版本不匹配等提示 |

同一准考证号同时提交多种语言时，会按语言分别成行并共同参与排名。

### 9.3 `detail.json`

包含：

- `meta`：时间、路径、并行数、过滤条件、系统级失败；
- `environment`：与 `env.json` 相同的环境信息；
- `warnings`：收集与运行警告；
- `results`：每题结果及每个测试点的状态、得分、用时、内存、退出码、信号、stdout 大小、stderr 摘要、比较结果、时限/内存配置、输入/答案路径；
- `ranking`：排名；
- `problem_stats`：每道题每语言的参赛人数、AC 人数、平均分、最高分、各状态计数。

### 9.4 `report.md`

包含运行环境、配置摘要、选手排名、题目统计、错误汇总、警告与判定说明，适合直接打印或提交。

### 9.5 `env.json`

包含：

- C++ 编译器命令、版本、路径、是否可用；
- Python 目标版本、实际版本、解释器路径、是否精确匹配、是否回退、是否手动指定；
- 候选解释器逐项探测结果；
- 版本风险提示；
- 提交/数据/输出路径与磁盘检查结果。

### 9.6 `logs/` 与 `compile_error/`

- `logs/<单元>/compile.log`：编译或语法检查命令、耗时、输出；
- `logs/<单元>/tc-<id>.stderr.txt`：运行 stderr（最多 256 KiB）；
- `compile_error/<单元>.txt`：编译/语法错误完整日志。

---

## 十、常见问题排查

### 10.1 C++ 全部显示 `CE（编译器不可用）`

原因：本机没有找到 `g++`。

处理：

1. 安装 MinGW-w64，并确保 `g++ --version` 可用；
2. 或在配置中指定完整路径：

   ```yaml
   languages:
     cpp:
       compiler: C:/mingw64/bin/g++.exe
   ```

3. 重新运行「环境自检」。

当前这台测试机没有安装 `g++`，因此 C++ 题会显示 CE；安装后即可正常编译。

### 10.2 Python 题显示 `NoInterpreter`

原因：没有探测到可用的 Python 3.x，或 `require_exact_version: true` 但没有 3.7。

处理：

- 安装 Python 3.7 并加入 PATH；或
- 使用 `--python "C:/Python37/python.exe"`；或
- 在配置中设置 `python.executable`；
- 如果允许其他 3.x，保持 `allow_version_mismatch: true`；
- 如果目标机器只有 3.12，报告会标注版本不匹配与风险。

### 10.3 缺题 `Missing` 与 `InvalidFile`

- `Missing`：没有找到 `<题目名>.cpp/.py`；
- `InvalidFile`：文件名大小写不一致、扩展名不对、文件超过 100 KiB、不是普通文件等。

请检查源文件名是否与题目 `name` 完全一致，注意大小写敏感。

### 10.4 找不到答案文件

检查：

- 配置中 `answer` 路径；
- 数据目录与配置文件相对位置；
- 答案文件是 `.out` 还是 `.ans`（两者会自动兼容尝试）。

### 10.5 `OLE` 与 `WA`

- `OLE`：程序输出超过 `output_limit_bytes`，被截断并终止；
- 程序自行重定向 stdout 导致标准输出为空时，会按实际捕获结果比较，通常为 `WA`。

### 10.6 `MLE` 的峰值略高于限制

内存通过轮询监控，程序可能在两次轮询之间快速上涨，因此报告中的峰值可能略高于配置限制；超过限制时会被强制终止并记 `MLE`。

### 10.7 输出目录不存在

评测时会自动创建；「打开输出目录」在首次评测前会提示目录不存在。

### 10.8 CSV 中文乱码

CSV 使用 UTF-8 with BOM 编码，可直接用 Excel 打开。如使用其他工具，请选择 UTF-8。

### 10.9 图形界面无法启动

- 确认使用 Windows 版 Python（自带 Tkinter）；
- 可先用 `python -c "import tkinter"` 检查；
- 也可直接使用命令行版本。

### 10.10 想给 Python 单独放宽时限或内存

在题目下增加：

```yaml
limits:
  python:
    time_limit_ms: 2500
    memory_limit_mb: 512
```

如果某个测试点需要更宽，再在测试点下加 `limits.python`。注意不要同时写测试点通用的 `time_limit_ms`，否则它会覆盖题目的语言专用值。详见 4.6.1。

---

## 十一、验收自查清单

- [ ] C++ `cin/cout` 程序可 AC（需 g++）。
- [ ] Python `input/print` 或 `sys.stdin` 程序可 AC。
- [ ] 不写 `freopen` 不影响评测。
- [ ] 不同测试点不同分值可正确累加。
- [ ] 缺题输出 `Missing` 行，得分 0，不影响其他题。
- [ ] 编译错误输出 `CE`，`compile_error/` 有完整日志。
- [ ] 死循环 `TLE`、崩溃/异常 `RE`、错误答案 `WA`、超输出 `OLE`。
- [ ] 状态计数（AC/WA/TLE/MLE/RE/CE/OLE/Missing/InvalidFile/NoInterpreter）正确。
- [ ] `result.csv`、`summary.csv`、`detail.json`、`report.md`、`env.json` 均生成。
- [ ] 按语言、准考证号、题目过滤生效。
- [ ] 并行评测结果稳定，日志不互相覆盖。
- [ ] Python 版本探测：优先 3.7；无 3.7 时按配置回退或拒绝；无解释器时 Python 题记 `NoInterpreter`，C++ 继续。
- [ ] `--python` 手动指定优先。
- [ ] `--check-env` 输出环境信息与版本匹配状态。

---

## 十二、附录

### 附录 A：最小配置模板

```yaml
workers: 4

python:
  target_version: "3.7"
  candidates: ["python3.7", "python", "py -3"]
  allow_version_mismatch: true
  require_exact_version: false

problems:
  - id: A
    name: demo
    title: 示例题
    languages: [cpp, python]
    default_time_limit_ms: 1000
    default_memory_limit_mb: 256
    limits:
      python:
        time_limit_ms: 2500
        memory_limit_mb: 512
    checker: ignore_trailing_space
    testcases:
      - id: 1
        input: data/demo/1.in
        answer: data/demo/1.out
        score: 50
      - id: 2
        input: data/demo/2.in
        answer: data/demo/2.out
        score: 50
```

### 附录 B：JSON 配置示例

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
      "name": "demo",
      "title": "示例题",
      "languages": ["cpp", "python"],
      "default_time_limit_ms": 1000,
      "default_memory_limit_mb": 256,
      "limits": {
        "python": {"time_limit_ms": 2500, "memory_limit_mb": 512}
      },
      "testcases": [
        {"id": 1, "input": "data/demo/1.in", "answer": "data/demo/1.out", "score": 50},
        {"id": 2, "input": "data/demo/2.in", "answer": "data/demo/2.out", "score": 50}
      ]
    }
  ]
}
```

### 附录 C：当前工作区快速运行

```bash
# 图形界面
start_gui.bat

# 或命令行
python judge.py --config examples/config.yaml --submissions examples/submissions --data examples/data --output output
```

当前 `examples/config.yaml` 中的题目与测试点可直接替换为实际比赛数据；只要保持目录结构、题目英文名和测试点文件名一致即可。

> 注：手册正文中的 YAML 示例使用 crystal / migrate / subway 演示；当前工作区的 `examples/config.yaml` 会随实际比赛数据变化，请以文件内容为准，字段含义与用法完全相同。
