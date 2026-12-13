"""命令行入口：过滤、并行、dry-run、check-env、退出码。"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from .config import JudgeConfig, ProblemConfig, default_data_dir, load_config, normalize_language, resolve_data_paths
from .discover import discover
from .engine import JudgeRun, run_judge
from .envcheck import Environment, detect_environment, env_to_dict
from .report import LANG_DISPLAY, write_reports
from .util import ConfigError, ensure_dir, fmt_score, free_space_mb, split_csv

EXIT_OK = 0
EXIT_CONFIG = 2
EXIT_PARTIAL = 3
EXIT_ENV = 4


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="judge",
        description="Wuyi-judge 离线编程题测评机（标准输入输出，配置驱动）",
    )
    parser.add_argument("--config", "-c", required=True, help="题目与测试点配置文件（YAML/JSON）")
    parser.add_argument("--submissions", default="submissions", help="评卷组整理后的提交目录")
    parser.add_argument("--data", default=None, help="测试点数据目录（默认取配置或 config 同级 data/）")
    parser.add_argument("--output", "-o", default="output", help="结果输出目录")
    parser.add_argument("--language", action="append", default=[], help="语言过滤：cpp,python")
    parser.add_argument("--contestant", action="append", default=[], help="准考证号过滤，可重复或逗号分隔")
    parser.add_argument("--problem", action="append", default=[], help="题目过滤（题号或英文名）")
    parser.add_argument("--python", default=None, help="手动指定 Python 解释器（优先于自动探测）")
    parser.add_argument("--workers", type=int, default=None, help="并行评测进程数")
    parser.add_argument("--allow-mismatch", dest="allow_mismatch", action="store_true", default=None,
                        help="允许 Python 版本不精确匹配时回退")
    parser.add_argument("--no-allow-mismatch", dest="allow_mismatch", action="store_false",
                        help="拒绝 Python 版本回退")
    parser.add_argument("--dry-run", action="store_true", help="只校验目录与配置，不运行选手程序")
    parser.add_argument("--check-env", action="store_true", help="只输出环境信息与版本匹配状态")
    parser.add_argument("--keep-temp", action="store_true", help="保留编译/运行临时目录")
    parser.add_argument("--quiet", action="store_true", help="减少控制台输出")
    return parser


def _fail(messages, code: int) -> int:
    if isinstance(messages, str):
        messages = [messages]
    print("错误：", file=sys.stderr)
    for message in messages:
        print("  - %s" % message, file=sys.stderr)
    return code


def parse_filters(cfg: JudgeConfig,
                  language_values: List[str],
                  contestant_values: List[str],
                  problem_values: List[str]):
    languages = []
    for token in split_csv(language_values):
        lang = normalize_language(token)
        if lang is None:
            raise ConfigError("未知语言过滤值: %s（可选 cpp/python）" % token)
        if lang not in languages:
            languages.append(lang)

    contestants = split_csv(contestant_values)
    problems: List[ProblemConfig] = []
    for token in split_csv(problem_values):
        problem = cfg.find_problem(token)
        if problem is None:
            names = ", ".join("%s(%s)" % (p.id, p.name) for p in cfg.problems)
            raise ConfigError("未知题目过滤值: %s（可选 %s）" % (token, names))
        if problem not in problems:
            problems.append(problem)
    if not problems:
        problems = list(cfg.problems)
    return (languages or None), contestants, problems


def check_environment(cfg: JudgeConfig, env: Environment, submissions: Path, data_dir: Path,
                      output: Path, languages: Optional[List[str]],
                      problems: List[ProblemConfig]) -> dict:
    failures: List[str] = []
    warnings: List[str] = []
    langs = languages or ["cpp", "python"]

    submissions_ok = submissions.is_dir()
    if not submissions_ok:
        failures.append("提交目录不存在或不是目录: %s" % submissions)
    data_ok = data_dir.is_dir()
    if not data_ok:
        failures.append("数据目录不存在或不是目录: %s" % data_dir)

    output_ok = True
    output_error = ""
    try:
        ensure_dir(output)
        probe = output / ".noijudge_write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        output_ok = False
        output_error = str(exc)
        failures.append("输出目录不可写: %s (%s)" % (output, exc))

    disk_free = round(free_space_mb(output), 1) if output_ok else -1.0
    if output_ok and 0 <= disk_free < cfg.min_free_mb:
        failures.append("输出目录剩余空间 %.1f MB，低于要求 %d MB" % (disk_free, cfg.min_free_mb))

    need_cpp = "cpp" in langs and any("cpp" in p.languages for p in problems)
    need_py = "python" in langs and any("python" in p.languages for p in problems)

    if need_cpp and not env.cpp.available:
        failures.append("C++ 编译器不可用：%s（安装 g++ 并加入 PATH）" % (env.cpp.error or env.cpp.command))
    if need_py and not env.python.available:
        failures.append("Python 解释器不可用：%s（安装 Python 3.7 或使用 --python 指定）"
                        % (env.python.error or "未探测到"))
    if need_py and env.python.available:
        if env.python.require_exact_version and not env.python.exact_match:
            failures.append("require_exact_version=true，但未找到 %s 精确版本（实际 %s）"
                            % (env.python.target_version, env.python.actual_version))
        elif env.python.version_mismatch:
            warnings.append("Python 版本不匹配：目标 %s，实际 %s（按配置%s）" % (
                env.python.target_version, env.python.actual_version,
                "回退" if env.python.fallback else "使用实际解释器"))

    return {
        "ok": not failures,
        "failures": failures,
        "warnings": warnings,
        "submissions_dir": submissions_ok,
        "data_dir": data_ok,
        "output_writable": output_ok,
        "output_error": output_error,
        "disk_free_mb": disk_free,
        "need_cpp": need_cpp,
        "need_python": need_py,
    }


def _print_environment(env: Environment, checks: dict) -> None:
    print("== 环境自检 ==")
    print("C++ 编译器: %s | 命令: %s | 版本: %s | 路径: %s" % (
        "可用" if env.cpp.available else "不可用", env.cpp.command,
        env.cpp.version or "-", env.cpp.path or "-"))
    if env.cpp.error:
        print("  C++ 错误: %s" % env.cpp.error)
    py = env.python
    print("Python 目标版本: %s" % py.target_version)
    print("Python 实际版本: %s | 精确匹配: %s | 回退: %s | 手动指定: %s" % (
        py.actual_version or "未找到",
        "是" if py.exact_match else "否",
        "是" if py.fallback else "否",
        "是" if py.manual_override else "否"))
    print("Python 解释器路径: %s" % (py.executable or "-"))
    print("要求精确版本: %s | 允许版本回退: %s" % (
        "是" if py.require_exact_version else "否",
        "是" if py.allow_version_mismatch else "否"))
    if py.candidates:
        print("候选解释器:")
        for cand in py.candidates:
            if cand.found:
                print("  [OK] %-12s -> %s (%s)" % (cand.spec, cand.version, cand.executable))
            else:
                print("  [--] %-12s -> %s" % (cand.spec, cand.error or "未找到"))
    if py.error:
        print("Python 错误: %s" % py.error)
    print("提交目录: %s" % ("OK" if checks.get("submissions_dir") else "不可用"))
    print("数据目录: %s" % ("OK" if checks.get("data_dir") else "不可用"))
    disk = checks.get("disk_free_mb")
    print("输出目录: %s | 剩余空间: %s MB" % (
        "可写" if checks.get("output_writable") else "不可写",
        ("%.1f" % disk) if isinstance(disk, (int, float)) and disk >= 0 else "-"))
    for warning in checks.get("warnings", []):
        print("提示: %s" % warning)
    if checks.get("ok"):
        print("结论: 环境检查通过")
    else:
        print("结论: 环境检查未通过")
        for failure in checks.get("failures", []):
            print("  - %s" % failure)


def write_env_json(cfg: JudgeConfig, env: Environment, output: Path, checks: dict,
                   submissions: Path, data_dir: Path) -> None:
    payload = env_to_dict(env, cfg, {
        "submissions": str(submissions),
        "data": str(data_dir),
        "output": str(output),
        "config": str(cfg.path),
    }, checks)
    ensure_dir(output)
    (output / "env.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2),
                                     encoding="utf-8")


def _print_dry_run(cfg: JudgeConfig, units, warnings: List[str], filters: dict) -> None:
    print("== dry-run：仅校验配置与目录 ==")
    print("题目配置:")
    for p in cfg.problems:
        print("  %-4s %-12s %-10s 语言=%s 测试点=%d 满分=%s 默认=%s 比较=%s" % (
            p.id, p.name, p.title, "/".join(p.languages), len(p.testcases),
            fmt_score(p.full_score), p.limits_summary(), p.checker))
    print("过滤: 语言=%s 选手=%s 题目=%s" % (
        ",".join(filters.get("languages") or ["全部"]),
        ",".join(filters.get("contestants") or ["全部"]),
        ",".join(filters.get("problems") or ["全部"])))
    by_lang = {}
    issues = {}
    for unit in units:
        by_lang[unit.language] = by_lang.get(unit.language, 0) + 1
        if unit.issue:
            issues[unit.issue] = issues.get(unit.issue, 0) + 1
    print("预计评测单元: %d（%s）" % (
        len(units), ", ".join("%s=%d" % (LANG_DISPLAY.get(k, k), v) for k, v in sorted(by_lang.items()))))
    if issues:
        print("收集阶段问题: %s" % ", ".join("%s=%d" % (k, v) for k, v in sorted(issues.items())))
    if warnings:
        print("警告（共 %d 条，显示前 20 条）:" % len(warnings))
        for warning in warnings[:20]:
            print("  - %s" % warning)
    print("dry-run 完成，未运行任何选手程序。")


def _print_ranking(run: JudgeRun) -> None:
    if not run.ranking:
        print("（无参评选手）")
        return
    entries = sorted(run.ranking, key=lambda e: (e["rank"], e["language"], e["contestant"]))
    print("  排名  准考证号        语言    总分    总用时ms  AC题数")
    for e in entries:
        print("  %-4d  %-14s  %-6s  %-6s  %-8d  %d" % (
            e["rank"], e["contestant"], LANG_DISPLAY.get(e["language"], e["language"]),
            fmt_score(e["total_score"]), e["total_time_ms"], e["ac_problems"]))


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        cfg = load_config(args.config)
    except ConfigError as exc:
        return _fail(exc.errors, EXIT_CONFIG)

    try:
        languages, contestants, problems = parse_filters(
            cfg, args.language, args.contestant, args.problem)
    except ConfigError as exc:
        return _fail(exc.errors, EXIT_CONFIG)

    data_dir = default_data_dir(cfg, args.data)
    try:
        resolve_data_paths(cfg, data_dir)
    except ConfigError as exc:
        return _fail(exc.errors, EXIT_CONFIG)

    submissions = Path(args.submissions).resolve()
    output = Path(args.output).resolve()

    if args.allow_mismatch is not None:
        cfg.python.allow_version_mismatch = args.allow_mismatch
    if args.workers is not None:
        if args.workers < 1:
            return _fail("--workers 必须 >= 1", EXIT_CONFIG)
        workers = args.workers
    else:
        workers = cfg.workers
    if args.keep_temp:
        cfg.keep_temp = True

    filters = {
        "languages": languages or [],
        "contestants": contestants,
        "problems": [p.name for p in problems] if args.problem else [],
    }

    if args.check_env:
        env = detect_environment(cfg, args.python)
        checks = check_environment(cfg, env, submissions, data_dir, output, languages, problems)
        _print_environment(env, checks)
        try:
            write_env_json(cfg, env, output, checks, submissions, data_dir)
            print("环境信息已写入: %s" % (output / "env.json"))
        except OSError as exc:
            print("警告: 无法写入 env.json: %s" % exc, file=sys.stderr)
        return EXIT_OK if checks["ok"] else EXIT_ENV

    if not submissions.is_dir():
        return _fail("提交目录不存在或不是目录: %s" % submissions, EXIT_CONFIG)

    try:
        units, warnings = discover(cfg, submissions, languages, contestants, problems)
    except ConfigError as exc:
        return _fail(exc.errors, EXIT_CONFIG)

    if args.dry_run:
        _print_dry_run(cfg, units, warnings, filters)
        return EXIT_OK

    env = detect_environment(cfg, args.python)
    checks = check_environment(cfg, env, submissions, data_dir, output, languages, problems)
    if not checks["output_writable"]:
        return _fail(checks["failures"] or ["输出目录不可写"], EXIT_CONFIG)

    def progress(done: int, total: int, unit) -> None:
        if args.quiet:
            return
        print("[%d/%d] %s %s %s" % (
            done, total, unit.contestant,
            LANG_DISPLAY.get(unit.language, unit.language), unit.problem.name))

    try:
        run = run_judge(
            cfg, env, units, submissions, data_dir, output,
            workers=workers, filters=filters,
            discovery_warnings=warnings,
            progress=progress,
        )
    except Exception as exc:
        return _fail("评测过程中发生内部错误: %s" % exc, EXIT_PARTIAL)
    try:
        write_reports(run)
    except OSError as exc:
        return _fail("写入报告失败: %s" % exc, EXIT_CONFIG)

    if not args.quiet:
        print("")
        _print_ranking(run)
        print("")
        print("输出文件: %s" % output)
        print("  result.csv / summary.csv / detail.json / report.md / env.json")
        print("  logs/ 与 compile_error/")
        if run.system_failures:
            print("")
            print("系统级失败（部分单元未能正常评测）:")
            for failure in run.system_failures:
                print("  - %s" % failure)

    return EXIT_PARTIAL if run.system_failures else EXIT_OK
