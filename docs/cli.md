# 命令行参考

CLI 入口是 `judge.py`。

```bash
python judge.py --config config.yaml --submissions submissions --data data --output output
```

## 1. 选项

| 选项 | 描述 |
|---|---|
| `--config`, `-c` | 必需。YAML 或 JSON 配置文件的路径 |
| `--submissions` | 提交目录；默认 `submissions` |
| `--data` | 数据目录；默认为配置中的 `data_dir`，或同级的 `data/` 目录 |
| `--output`, `-o` | 输出目录；默认 `output` |
| `--language` | 语言过滤：`cpp`、`python`；可重复或逗号分隔 |
| `--contestant` | 选手过滤（准考证号）；可重复或逗号分隔 |
| `--problem` | 题目过滤：题目 ID 或英文名；可重复或逗号分隔 |
| `--python` | 手动指定 Python 解释器路径；覆盖自动检测 |
| `--workers` | 并行评测单元数量；覆盖配置中的 `workers` |
| `--allow-mismatch` | 允许 Python 版本回退 |
| `--no-allow-mismatch` | 拒绝 Python 版本回退 |
| `--dry-run` | 校验配置、数据和提交结构，但不运行程序 |
| `--check-env` | 检查环境，但不运行选手程序 |
| `--keep-temp` | 保留临时构建/运行目录 |
| `--quiet` | 减少控制台输出 |

## 2. 示例

完整评测：

```bash
python judge.py \
  --config config.yaml \
  --submissions submissions \
  --data data \
  --output output
```

按语言、选手和题目过滤：

```bash
python judge.py \
  --config config.yaml \
  --submissions submissions \
  --data data \
  --language python \
  --contestant ny-0001 \
  --problem crystal
```

多个值可以用逗号分隔，也可以重复给出：

```bash
python judge.py ... --language cpp,python --contestant ny-0001,ny-0002
```

手动指定 Python 解释器并设置并行数：

```bash
python judge.py ... --python "C:/Python37/python.exe" --workers 8
```

环境检查：

```bash
python judge.py --config config.yaml --submissions submissions --data data --check-env
```

配置校验：

```bash
python judge.py --config config.yaml --submissions submissions --data data --dry-run
```

## 3. 退出码

| 码 | 含义 |
|---|---|
| `0` | 评测完成，且没有系统级失败 |
| `2` | 配置、数据、过滤器、提交目录或输出目录错误 |
| `3` | 一个或多个评测单元因系统级原因失败（缺少编译器、无解释器、内部错误） |
| `4` | `--check-env` 未通过 |

选手结果如 `WA`、`TLE`、`RE` 不会改变退出码。即使部分选手失败，评测完成仍返回 `0`。

## 4. 行为说明

- `--language`、`--contestant` 和 `--problem` 在配置校验之后应用。
- 未知的过滤值会导致配置级错误，退出码为 `2`。
- `--check-env` 和 `--dry-run` 不会创建或执行选手进程。
- `--python` 优先于 `python.executable` 和自动检测。
- `--allow-mismatch` / `--no-allow-mismatch` 覆盖 `python.allow_version_mismatch`。
- `--keep-temp` 覆盖配置中的 `keep_temp`。

---

<!-- English version -->

# CLI Reference

The CLI entry point is `judge.py`.

```bash
python judge.py --config config.yaml --submissions submissions --data data --output output
```

## 1. Options

| Option | Description |
|---|---|
| `--config`, `-c` | Required. Path to a YAML or JSON configuration file |
| `--submissions` | Submissions directory; default `submissions` |
| `--data` | Data directory; defaults to `data_dir` in the configuration or a sibling `data/` directory |
| `--output`, `-o` | Output directory; default `output` |
| `--language` | Language filter: `cpp`, `python`; repeatable or comma-separated |
| `--contestant` | Contestant filter (admission ticket number); repeatable or comma-separated |
| `--problem` | Problem filter: problem ID or English name; repeatable or comma-separated |
| `--python` | Manual Python interpreter path; overrides automatic detection |
| `--workers` | Number of parallel evaluation units; overrides `workers` in the configuration |
| `--allow-mismatch` | Allow Python version fallback |
| `--no-allow-mismatch` | Refuse Python version fallback |
| `--dry-run` | Validate configuration, data, and submission structure without running programs |
| `--check-env` | Check the environment without running contestant programs |
| `--keep-temp` | Keep temporary build/run directories |
| `--quiet` | Reduce console output |

## 2. Examples

Full evaluation:

```bash
python judge.py \
  --config config.yaml \
  --submissions submissions \
  --data data \
  --output output
```

Filter by language, contestant, and problem:

```bash
python judge.py \
  --config config.yaml \
  --submissions submissions \
  --data data \
  --language python \
  --contestant ny-0001 \
  --problem crystal
```

Multiple values can be comma-separated or repeated:

```bash
python judge.py ... --language cpp,python --contestant ny-0001,ny-0002
```

Manual Python interpreter and parallel workers:

```bash
python judge.py ... --python "C:/Python37/python.exe" --workers 8
```

Environment check:

```bash
python judge.py --config config.yaml --submissions submissions --data data --check-env
```

Configuration validation:

```bash
python judge.py --config config.yaml --submissions submissions --data data --dry-run
```

## 3. Exit codes

| Code | Meaning |
|---|---|
| `0` | Evaluation completed without system-level failures |
| `2` | Configuration, data, filter, submissions-directory, or output-directory error |
| `3` | One or more units failed for a system-level reason (missing compiler, no interpreter, internal error) |
| `4` | `--check-env` did not pass |

Contestant results such as `WA`, `TLE`, and `RE` do not change the exit code. A completed evaluation returns `0` even if some contestants fail.

## 4. Behavior notes

- `--language`, `--contestant`, and `--problem` are applied after configuration validation.
- Unknown filter values cause a configuration-level error with exit code `2`.
- `--check-env` and `--dry-run` do not create or execute contestant processes.
- `--python` takes precedence over `python.executable` and automatic detection.
- `--allow-mismatch` / `--no-allow-mismatch` override `python.allow_version_mismatch`.
- `--keep-temp` overrides `keep_temp` in the configuration.
