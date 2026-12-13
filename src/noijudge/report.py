"""报告输出：result.csv / summary.csv / detail.json / report.md / env.json。"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Dict, List

from .engine import JudgeRun, ProblemResult
from .envcheck import env_to_dict
from .util import ALL_STATUSES, ensure_dir, fmt_score, free_space_mb, now_iso

LANG_DISPLAY = {"cpp": "C++", "python": "Python"}
LANG_ORDER = {"cpp": 0, "python": 1}


def _sort_results(run: JudgeRun) -> List[ProblemResult]:
    problem_index = {p.name: idx for idx, p in enumerate(run.config.problems)}
    return sorted(run.results, key=lambda r: (
        r.contestant,
        LANG_ORDER.get(r.language, 9),
        problem_index.get(r.problem_name, 999),
    ))


def _write_csv(path: Path, headers: List[str], rows: List[List[str]]) -> None:
    ensure_dir(path.parent)
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow(headers)
        writer.writerows(rows)


def _md_cell(text) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ").strip()


def _csv_text(text, limit: int = 500) -> str:
    """CSV 字段保持单行，避免多行错误摘要破坏一行一记录的可读性。"""
    value = str(text or "").replace("\r", " ").replace("\n", "；")
    value = re.sub(r"\s+", " ", value).strip()
    if len(value) > limit:
        value = value[:limit] + "..."
    return value


def _md_table(headers: List[str], rows: List[List[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |",
             "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(_md_cell(c) for c in row) + " |")
    return "\n".join(lines)


def _env_checks(run: JudgeRun) -> Dict[str, object]:
    return {
        "submissions_dir": run.submissions_dir.is_dir(),
        "data_dir": run.data_dir.is_dir(),
        "output_writable": run.output_dir.is_dir(),
        "disk_free_mb": round(free_space_mb(run.output_dir), 1),
        "workers": run.workers,
        "units": len(run.results),
        "duration_ms": run.duration_ms,
    }


def _write_result_csv(run: JudgeRun, results: List[ProblemResult]) -> None:
    headers = [
        "准考证号", "语言", "题号", "题目英文名", "得分", "满分", "题目状态",
        "AC数", "WA数", "TLE数", "MLE数", "RE数", "CE数", "OLE数",
        "Missing数", "InvalidFile数", "NoInterpreter数", "Skipped数",
        "总测试点数", "总用时ms", "最大用时ms", "编译信息", "错误摘要",
    ]
    rows = []
    for r in results:
        rows.append([
            r.contestant,
            LANG_DISPLAY.get(r.language, r.language),
            r.problem_id,
            r.problem_name,
            fmt_score(r.score),
            fmt_score(r.full_score),
            r.status,
            str(r.counts.get("AC", 0)),
            str(r.counts.get("WA", 0)),
            str(r.counts.get("TLE", 0)),
            str(r.counts.get("MLE", 0)),
            str(r.counts.get("RE", 0)),
            str(r.counts.get("CE", 0)),
            str(r.counts.get("OLE", 0)),
            str(r.counts.get("Missing", 0)),
            str(r.counts.get("InvalidFile", 0)),
            str(r.counts.get("NoInterpreter", 0)),
            str(r.counts.get("Skipped", 0)),
            str(len(r.testcases)),
            str(r.total_time_ms),
            str(r.max_time_ms),
            _csv_text(r.compile_info, 200),
            _csv_text(r.error_summary, 500),
        ])
    _write_csv(run.output_dir / "result.csv", headers, rows)


def _write_summary_csv(run: JudgeRun) -> None:
    headers = ["排名", "准考证号", "语言", "总分", "总用时ms",
               "AC题数", "非AC题数", "CE题数", "RE题数", "备注"]
    ordered = sorted(run.ranking, key=lambda e: (e["rank"], LANG_ORDER.get(e["language"], 9), e["contestant"]))
    rows = []
    for e in ordered:
        rows.append([
            str(e["rank"]), e["contestant"], LANG_DISPLAY.get(e["language"], e["language"]),
            fmt_score(e["total_score"]), str(e["total_time_ms"]),
            str(e["ac_problems"]), str(e["non_ac_problems"]),
            str(e["ce_problems"]), str(e["re_problems"]), e["notes"],
        ])
    _write_csv(run.output_dir / "summary.csv", headers, rows)


def _detail_payload(run: JudgeRun, results: List[ProblemResult]) -> dict:
    checks = _env_checks(run)
    env = env_to_dict(run.env, run.config, {
        "submissions": str(run.submissions_dir),
        "data": str(run.data_dir),
        "output": str(run.output_dir),
        "config": str(run.config.path),
    }, checks)
    return {
        "meta": {
            "generated_at": now_iso(),
            "started_at": run.started_at,
            "finished_at": run.finished_at,
            "duration_ms": run.duration_ms,
            "config": str(run.config.path),
            "submissions": str(run.submissions_dir),
            "data": str(run.data_dir),
            "output": str(run.output_dir),
            "workers": run.workers,
            "filters": run.filters,
            "time_unit": "ms",
            "memory_unit": "KB（峰值工作集/峰值常驻内存）",
            "system_failures": run.system_failures,
        },
        "environment": env,
        "warnings": run.warnings,
        "results": [r.to_dict() for r in results],
        "ranking": run.ranking,
        "problem_stats": run.problem_stats,
    }


def _write_detail_json(run: JudgeRun, results: List[ProblemResult]) -> None:
    payload = _detail_payload(run, results)
    path = run.output_dir / "detail.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_env_json(run: JudgeRun) -> None:
    payload = env_to_dict(run.env, run.config, {
        "submissions": str(run.submissions_dir),
        "data": str(run.data_dir),
        "output": str(run.output_dir),
        "config": str(run.config.path),
    }, _env_checks(run))
    path = run.output_dir / "env.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _write_report_md(run: JudgeRun, results: List[ProblemResult]) -> None:
    cfg = run.config
    env = run.env
    lines: List[str] = []
    lines.append("# Wuyi-judge 测评报告")
    lines.append("")
    lines.append("## 一、概要")
    lines.append("")
    lines.append("- 配置文件：`%s`" % cfg.path)
    lines.append("- 提交目录：`%s`" % run.submissions_dir)
    lines.append("- 数据目录：`%s`" % run.data_dir)
    lines.append("- 输出目录：`%s`" % run.output_dir)
    lines.append("- 开始 / 结束：%s / %s（耗时 %d ms）" % (run.started_at, run.finished_at, run.duration_ms))
    lines.append("- 并行进程数：%d；参评单元（选手×题目×语言）：%d" % (run.workers, len(results)))
    filters = run.filters or {}
    lines.append("- 过滤条件：语言=%s；准考证号=%s；题目=%s" % (
        ", ".join(filters.get("languages") or []) or "全部",
        ", ".join(filters.get("contestants") or []) or "全部",
        ", ".join(filters.get("problems") or []) or "全部"))
    if run.temp_root:
        lines.append("- 保留的临时目录：`%s`" % run.temp_root)
    lines.append("")

    lines.append("## 二、运行环境")
    lines.append("")
    cpp_state = "可用" if env.cpp.available else "不可用"
    lines.append("- C++ 编译器：`%s`（%s），版本 %s，路径 `%s`" % (
        env.cpp.command, cpp_state, env.cpp.version or "-", env.cpp.path or "-"))
    lines.append("- C++ 编译选项：%s（`-std=%s`）" % (" ".join(env.cpp.flags) or "(无)", env.cpp.std))
    py = env.python
    lines.append("- Python 目标版本：%s；实际版本：%s；%s" % (
        py.target_version, py.actual_version or "未找到",
        "精确匹配" if py.exact_match else ("版本不匹配" if py.available else "不可用")))
    lines.append("- Python 解释器：`%s`%s" % (
        py.executable or "-", "（手动指定）" if py.manual_override else "（自动探测）"))
    lines.append("- Python 回退：%s；允许版本回退：%s；要求精确版本：%s" % (
        "是" if py.fallback else "否",
        "是" if py.allow_version_mismatch else "否",
        "是" if py.require_exact_version else "否"))
    if py.error:
        lines.append("- Python 错误：%s" % py.error)
    lines.append("")
    if py.candidates:
        lines.append("候选解释器探测结果：")
        lines.append("")
        cand_rows = []
        for cand in py.candidates:
            cand_rows.append([
                cand.spec, "是" if cand.found else "否",
                cand.version or "-", cand.executable or "-", cand.error or "",
            ])
        lines.append(_md_table(["候选命令", "可用", "版本", "真实路径", "错误"], cand_rows))
        lines.append("")
    if py.risk_notes:
        lines.append("版本风险提示：")
        lines.append("")
        for note in py.risk_notes:
            lines.append("- %s" % note)
        lines.append("")

    lines.append("## 三、配置摘要")
    lines.append("")
    rows = []
    for p in cfg.problems:
        tc_scores = ", ".join("%s:%s" % (tc.id, fmt_score(tc.score)) for tc in p.testcases)
        rows.append([
            p.id, p.name, p.title,
            "/".join(LANG_DISPLAY.get(x, x) for x in p.languages),
            fmt_score(p.full_score), str(len(p.testcases)), tc_scores,
            p.limits_summary(),
            p.checker,
        ])
    lines.append(_md_table(
        ["题号", "英文名", "标题", "语言", "满分", "测试点数", "各点分值", "默认时限/内存", "比较方式"],
        rows))
    lines.append("")
    lines.append("全局设置：输出限制 %d 字节；比较上限 %d 字节；stderr 摘要 %d 字符；"
                 "遇错停止后续测试点：%s。" % (
                     cfg.output_limit_bytes, cfg.compare_max_bytes, cfg.stderr_excerpt_chars,
                     "是" if cfg.stop_on_first_failure else "否"))
    lines.append("")

    lines.append("## 四、选手排名")
    lines.append("")
    ordered = sorted(run.ranking, key=lambda e: (e["rank"], LANG_ORDER.get(e["language"], 9), e["contestant"]))
    if ordered:
        rank_rows = []
        for e in ordered:
            rank_rows.append([
                str(e["rank"]), e["contestant"], LANG_DISPLAY.get(e["language"], e["language"]),
                fmt_score(e["total_score"]), str(e["total_time_ms"]),
                str(e["ac_problems"]), str(e["non_ac_problems"]),
                str(e["ce_problems"]), str(e["re_problems"]), e["notes"],
            ])
        lines.append(_md_table(
            ["排名", "准考证号", "语言", "总分", "总用时ms", "AC题数", "非AC题数",
             "CE题数", "RE题数", "备注"], rank_rows))
    else:
        lines.append("（无参评选手）")
    lines.append("")

    lines.append("## 五、题目统计")
    lines.append("")
    if run.problem_stats:
        stat_rows = []
        for st in run.problem_stats:
            c = st["counts"]
            stat_rows.append([
                "%s %s" % (st["problem_id"], st["problem_title"]),
                LANG_DISPLAY.get(st["language"], st["language"]),
                str(st["participants"]), str(st["ac_participants"]),
                fmt_score(st["average_score"]), fmt_score(st["max_score"]),
                "/".join("%s:%d" % (s, c.get(s, 0)) for s in ALL_STATUSES if c.get(s, 0)),
            ])
        lines.append(_md_table(
            ["题目", "语言", "参赛人数", "AC人数", "平均分", "最高分", "各状态测试点数"], stat_rows))
    else:
        lines.append("（无统计数据）")
    lines.append("")

    lines.append("## 六、错误汇总")
    lines.append("")
    problems = [r for r in results if r.status != "AC"]
    if problems:
        err_rows = []
        for r in problems:
            err_rows.append([
                r.contestant, LANG_DISPLAY.get(r.language, r.language),
                "%s %s" % (r.problem_id, r.problem_name), r.status,
                "%s/%s" % (fmt_score(r.score), fmt_score(r.full_score)),
                r.error_summary or r.compile_info,
            ])
        lines.append(_md_table(["准考证号", "语言", "题目", "题目状态", "得分", "错误摘要"], err_rows))
    else:
        lines.append("全部参评题目均为 AC。")
    lines.append("")

    lines.append("## 七、警告与系统提示")
    lines.append("")
    if run.warnings:
        for warning in run.warnings:
            lines.append("- %s" % warning)
    else:
        lines.append("- 无")
    if run.system_failures:
        lines.append("")
        lines.append("系统级失败（影响部分评测单元）：")
        lines.append("")
        for failure in run.system_failures:
            lines.append("- %s" % failure)
    lines.append("")

    lines.append("## 八、判定说明")
    lines.append("")
    lines.append("- 每个测试点独立进程、独立临时目录；stdin 接测试点输入，stdout 写入 `user.out`，"
                 "stderr 写入日志；不修改选手代码、不注入 `freopen`。")
    lines.append("- C++ 使用 `g++ -O2 -std=c++14` 编译；Python 使用探测到的解释器直接运行源文件"
                 "（可配置语法检查，语法错误记 CE）。")
    lines.append("- 时间单位为 ms（墙钟，含解释器启动开销）；内存单位为 KB，"
                 "Windows 取峰值工作集，Linux 取 VmHWM；内存超限通过轮询监控并杀进程。")
    lines.append("- 比较方式：`ignore_trailing_space` 过滤每行行末空格/制表符与文末空行后全文比较；"
                 "`strict` 逐字节比较。")
    lines.append("- 题状态严重程度：CE > Missing/InvalidFile/NoInterpreter > TLE/MLE/RE/OLE > WA > AC；"
                 "测试点仅 AC 获得该点分值，题得分为各点之和。")
    lines.append("- 统一排名按总分降序、总用时升序；同一准考证号同时提交多种语言时，按语言分别成行并共同排名。")
    lines.append("- 缺题、非法文件、超大小文件均输出结果行，得分 0，不中断其他选手与题目。")
    lines.append("")
    (run.output_dir / "report.md").write_text("\n".join(lines), encoding="utf-8")


def write_reports(run: JudgeRun) -> None:
    ensure_dir(run.output_dir)
    results = _sort_results(run)
    _write_result_csv(run, results)
    _write_summary_csv(run)
    _write_detail_json(run, results)
    _write_env_json(run)
    _write_report_md(run, results)
