# 评测规则

本页介绍 Wuyi-judge 如何编译、运行、比对、评分并汇报选手程序。

## 1. 评测流程

1. 加载并校验配置。
2. 扫描提交目录，构建评测单元（`选手 × 语言 × 题目`）。
3. 探测 `g++` 与 Python 解释器。
4. 每个 C++ 单元编译一次；Python 可选执行语法检查。
5. 对每个测试点：
   - 创建独立的临时工作目录；
   - 将程序的标准输入连接到 `.in` 文件后运行；
   - 将标准输出捕获到 `user.out`，标准错误写入日志；
   - 施加时间、内存和输出限制；
   - 超出限制时终止进程组；
   - 比对输出并计算得分。
6. 汇总题目状态、选手总分和排名；生成报告。

## 2. 编译与执行

C++：

```bash
g++ -O2 -std=c++14 contestant.cpp -o prog
prog < case.in > user.out 2> stderr.txt
```

Python：

```bash
<selected-interpreter> contestant.py < case.in > user.out 2> stderr.txt
```

规则：

- 从不修改选手代码。
- 既不要求也不注入 `freopen`。
- 通过 `cin/cout`、`scanf/printf`、`input/print` 以及 `sys.stdin/sys.stdout` 支持标准输入输出。
- 如果选手把标准输出重定向到文件、导致 `user.out` 为空，则按捕获到的结果判定（通常是 `WA`），不做任何补偿。
- 每个测试点都在自己的临时目录中运行，评测结束后删除，除非使用 `keep_temp` / `--keep-temp`。
- 每个测试点结束后都会终止进程组，以避免产生孤立的子进程。

## 3. 状态

| 状态 | 含义 |
|---|---|
| `AC` | 通过（Accepted）；输出与答案一致 |
| `WA` | 答案错误 |
| `TLE` | 超出时间限制 |
| `MLE` | 超出内存限制 |
| `RE` | 运行时错误：非零退出码、崩溃或 Python 异常 |
| `CE` | 编译错误；Python 语法错误同样记为 `CE` |
| `OLE` | 超出输出限制 |
| `Missing` | 源文件缺失 |
| `InvalidFile` | 文件名、扩展名、大小或类型不合法 |
| `NoInterpreter` | 没有可用的 Python 解释器 |
| `Skipped` | 因前一个测试点失败或前置条件不满足而跳过 |

## 4. 计分与题目状态

- 只有 `AC` 才能获得该测试点的分数。
- 题目得分 = 各测试点得分之和。
- 题目满分 = 全部测试点分数之和。
- 题目状态按严重程度汇总：

```text
CE > Missing/InvalidFile/NoInterpreter > TLE/MLE/RE/OLE > WA > AC
```

如果编译失败、源码缺失或没有可用解释器，则该题目的每个测试点都会被标记为对应状态（例如 `CE` 的数量等于测试点数量），题目得分为 0。

`result.csv` 中包含状态计数，例如：

```text
AC:10 RE:7 WA:9 TLE:2 MLE:1 CE:0 OLE:0
```

这些是测试点的数量，而不是分数。

## 5. 限制与度量

| 项目 | 行为 |
|---|---|
| 时间限制 | 按实际耗时（wall-clock time）计算，包含进程启动时间和 Python 解释器启动时间 |
| 内存限制 | 以 KB 为单位报告；Windows 上取峰值工作集，Linux 上取 `VmHWM`；运行期间轮询采样 |
| 输出限制 | 通过管道捕获；达到 `output_limit_bytes` 时截断输出并以 `OLE` 终止进程 |
| stderr | 最多保存 256 KiB 到日志；报告中摘录默认 2000 个字符 |
| 编译日志 | 完整的编译器/语法检查输出保存在 `compile_error/` 和 `logs/` 下 |
| 进程组 | 超出限制时终止，以防止产生孤立的子进程 |

由于内存是轮询采样的，报告中的峰值可能略高于配置的限制值后才被终止。

## 6. Python 解释器探测

对每个候选命令，评测器都会执行：

```text
<candidate> -c "import sys; print(tuple(sys.version_info[:3])); print(sys.executable)"
```

选择顺序：

1. 优先选择主/次版本号与 `target_version`（默认 `3.7`）一致的解释器。
2. 如果没有精确匹配：
   - 当 `require_exact_version: true` 时 → 拒绝评测 Python；
   - 否则，若 `allow_version_mismatch: true`，则回退到可用的最高 Python 3.x 版本，并标记 `version_mismatch`；
   - 否则拒绝评测 Python。
3. 如果没有任何 Python 3.x 可用，Python 题目会被标记为 `NoInterpreter`；C++ 仍正常继续。

手动指定：

```bash
python judge.py ... --python "C:/Python37/python.exe"
```

或：

```yaml
python:
  executable: "C:/Python37/python.exe"
```

报告会记录目标版本、实际版本、解释器路径、是否精确匹配、是否回退、是否手动指定，以及候选列表。

### 版本风险

Python 3.7 不支持：

- 海象运算符 `:=`；
- f-string 调试语法 `f"{x=}"`；
- `match` 语句；
- 内置泛型注解，如 `list[int]`。

Wuyi-judge 使用实际解释器进行评测，不会为兼容性而改写代码。

## 7. 输出比对

默认比对器（`ignore_trailing_space`）：

- 忽略每行行尾的空格、制表符和回车符；
- 忽略文件末尾的尾部空行；
- 对剩余文本进行完整比对。

严格比对器（`strict` / `exact`）：

- 按字节逐一比对文件。

可在全局、单题或单个测试点级别配置比对器。

## 8. 缺失与非法提交

- `Missing`：未找到 `<problem-name>.cpp` 或 `.py` 文件。
- `InvalidFile`：文件名与题目名不匹配、扩展名与语言不匹配、文件超过 100 KiB，或路径不是普通文件。
- 缺失与非法的题目仍会生成一行结果，得分为 0，且不会中断其他选手或题目。

## 9. 验收清单

- [ ] 使用 C++ `cin/cout` 的解法能获得 `AC`（需要 `g++`）。
- [ ] 使用 Python `input/print` 或 `sys.stdin` 的解法能获得 `AC`。
- [ ] 省略 `freopen` 不影响评测。
- [ ] 不同测试点的分数能正确累加。
- [ ] 缺失的提交会生成 `Missing` 行，得分为 0。
- [ ] 编译错误会产生 `CE` 以及完整的编译日志。
- [ ] 死循环产生 `TLE`；崩溃/异常产生 `RE`；输出错误产生 `WA`；输出过多产生 `OLE`。
- [ ] 状态计数正确。
- [ ] 五个报告文件全部生成，且顺序稳定。
- [ ] 按语言、选手和题目筛选可正常工作。
- [ ] 并行评测产生稳定结果，且日志互不重叠。
- [ ] Python 探测、回退、严格模式和手动指定均可正常工作。
- [ ] 按语言配置的时间/内存限制生效，并记录在 `detail.json` 中。
- [ ] `--check-env` 能报告环境与版本匹配状态。

---

<!-- English version -->

# Evaluation Rules

This page describes how Wuyi-judge compiles, runs, compares, scores, and reports contestant programs.

## 1. Evaluation flow

1. Load and validate the configuration.
2. Scan the submissions directory and build evaluation units (`contestant × language × problem`).
3. Detect `g++` and Python interpreters.
4. Compile each C++ unit once; optionally run a Python syntax check.
5. For each test case:
   - create an isolated temporary working directory;
   - run the program with stdin connected to the `.in` file;
   - capture stdout to `user.out` and stderr to a log;
   - enforce time, memory, and output limits;
   - terminate the process group when a limit is exceeded;
   - compare output and compute the score.
6. Aggregate problem status, contestant totals, and rankings; generate reports.

## 2. Compilation and execution

C++:

```bash
g++ -O2 -std=c++14 contestant.cpp -o prog
prog < case.in > user.out 2> stderr.txt
```

Python:

```bash
<selected-interpreter> contestant.py < case.in > user.out 2> stderr.txt
```

Rules:

- Contestant code is never modified.
- `freopen` is neither required nor injected.
- Standard input/output is supported through `cin/cout`, `scanf/printf`, `input/print`, and `sys.stdin/sys.stdout`.
- If a contestant redirects stdout to a file and leaves `user.out` empty, the captured result is judged as-is (usually `WA`); no compensation is applied.
- Each test case runs in its own temporary directory, removed after evaluation unless `keep_temp` / `--keep-temp` is used.
- Process groups are terminated after each test case to avoid orphaned child processes.

## 3. Statuses

| Status | Meaning |
|---|---|
| `AC` | Accepted; output matches the answer |
| `WA` | Wrong answer |
| `TLE` | Time limit exceeded |
| `MLE` | Memory limit exceeded |
| `RE` | Runtime error: non-zero exit code, crash, or Python exception |
| `CE` | Compilation error; Python syntax errors are also recorded as `CE` |
| `OLE` | Output limit exceeded |
| `Missing` | Source file missing |
| `InvalidFile` | Invalid file name, extension, size, or type |
| `NoInterpreter` | No usable Python interpreter |
| `Skipped` | Skipped because a previous test case failed or a precondition was not met |

## 4. Scoring and problem status

- Only `AC` earns the score of that test case.
- Problem score = sum of test-case scores.
- Problem full score = sum of all test-case scores.
- Problem status is aggregated by severity:

```text
CE > Missing/InvalidFile/NoInterpreter > TLE/MLE/RE/OLE > WA > AC
```

If compilation fails, the source is missing, or no interpreter is available, every test case of that problem is marked with the corresponding status (for example, `CE` count equals the number of test cases), and the problem scores 0.

`result.csv` includes status counts such as:

```text
AC:10 RE:7 WA:9 TLE:2 MLE:1 CE:0 OLE:0
```

These are counts of test cases, not scores.

## 5. Limits and measurement

| Item | Behavior |
|---|---|
| Time limit | Wall-clock time, including process startup and Python interpreter startup |
| Memory limit | Reported in KB; peak working set on Windows, `VmHWM` on Linux; polled while running |
| Output limit | Captured through a pipe; when `output_limit_bytes` is reached, output is truncated and the process is terminated with `OLE` |
| stderr | Up to 256 KiB saved to logs; report excerpt defaults to 2000 characters |
| Compile log | Full compiler/syntax-check output saved under `compile_error/` and `logs/` |
| Process group | Killed when a limit is exceeded to prevent orphaned child processes |

Because memory is polled, the reported peak may be slightly above the configured limit before termination.

## 6. Python interpreter detection

For every candidate command, the judge runs:

```text
<candidate> -c "import sys; print(tuple(sys.version_info[:3])); print(sys.executable)"
```

Selection order:

1. Prefer an interpreter whose major/minor version equals `target_version` (default `3.7`).
2. If no exact match:
   - `require_exact_version: true` → refuse to judge Python;
   - otherwise, with `allow_version_mismatch: true`, fall back to the highest available Python 3.x and mark `version_mismatch`;
   - otherwise refuse to judge Python.
3. If no Python 3.x is available, Python problems are marked `NoInterpreter`; C++ continues normally.

Manual override:

```bash
python judge.py ... --python "C:/Python37/python.exe"
```

or:

```yaml
python:
  executable: "C:/Python37/python.exe"
```

Reports record the target version, actual version, interpreter path, exact-match flag, fallback flag, manual-override flag, and candidate list.

### Version risks

Python 3.7 does not support:

- the walrus operator `:=`;
- f-string debug syntax `f"{x=}"`;
- the `match` statement;
- built-in generics such as `list[int]`.

Wuyi-judge judges with the actual interpreter and does not transform code for compatibility.

## 7. Output comparison

Default checker (`ignore_trailing_space`):

- ignores trailing spaces, tabs, and carriage returns on each line;
- ignores trailing blank lines at the end of the file;
- compares the remaining text in full.

Strict checker (`strict` / `exact`):

- compares files byte-for-byte.

Configure the checker globally, per problem, or per test case.

## 8. Missing and invalid submissions

- `Missing`: no `<problem-name>.cpp` or `.py` file was found.
- `InvalidFile`: the file name does not match the problem name, the extension does not match the language, the file exceeds 100 KiB, or the path is not a regular file.
- Missing and invalid problems still produce a result row with score 0 and do not interrupt other contestants or problems.

## 9. Acceptance checklist

- [ ] A C++ `cin/cout` solution can receive `AC` (requires `g++`).
- [ ] A Python `input/print` or `sys.stdin` solution can receive `AC`.
- [ ] Omitting `freopen` does not affect judging.
- [ ] Different test-case scores are summed correctly.
- [ ] Missing submissions produce `Missing` rows with score 0.
- [ ] Compilation errors produce `CE` and a complete compile log.
- [ ] Infinite loops produce `TLE`; crashes/exceptions produce `RE`; wrong output produces `WA`; excessive output produces `OLE`.
- [ ] Status counts are correct.
- [ ] All five report files are generated with stable ordering.
- [ ] Filtering by language, contestant, and problem works.
- [ ] Parallel evaluation produces stable results and non-overlapping logs.
- [ ] Python detection, fallback, strict mode, and manual override work.
- [ ] Per-language time/memory limits take effect and are recorded in `detail.json`.
- [ ] `--check-env` reports environment and version-match status.
