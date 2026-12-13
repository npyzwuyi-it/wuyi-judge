"""评测调度：编译、逐测试点运行、比较、评分、汇总统计。"""
from __future__ import annotations

import re
import shutil
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional

from . import runner
from .compare import compare_output
from .config import JudgeConfig, ProblemConfig, TestCaseConfig
from .discover import SubmissionUnit
from .envcheck import Environment
from .util import (ALL_STATUSES, aggregate_status, ensure_dir, now_iso,
                   safe_name, truncate_text, unit_key)


@dataclass
class TestcaseResult:
    id: str
    status: str
    score: float
    time_ms: int = 0
    memory_kb: int = 0
    exit_code: Optional[int] = None
    signal: Optional[int] = None
    stdout_bytes: int = 0
    stderr_excerpt: str = ""
    compare_result: str = ""
    compare_message: str = ""
    time_limit_ms: int = 0
    memory_limit_mb: int = 0
    checker: str = ""
    input_file: str = ""
    answer_file: str = ""
    note: str = ""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "status": self.status,
            "score": self.score,
            "time_ms": self.time_ms,
            "memory_kb": self.memory_kb,
            "exit_code": self.exit_code,
            "signal": self.signal,
            "stdout_bytes": self.stdout_bytes,
            "stderr_excerpt": self.stderr_excerpt,
            "compare_result": self.compare_result,
            "compare_message": self.compare_message,
            "time_limit_ms": self.time_limit_ms,
            "memory_limit_mb": self.memory_limit_mb,
            "checker": self.checker,
            "input": self.input_file,
            "answer": self.answer_file,
            "note": self.note,
        }


@dataclass
class ProblemResult:
    contestant: str
    language: str
    problem_id: str
    problem_name: str
    problem_title: str
    score: float
    full_score: float
    status: str
    counts: Dict[str, int]
    total_time_ms: int
    max_time_ms: int
    compile_info: str
    error_summary: str
    source: str = ""
    compile_log: str = ""
    testcases: List[TestcaseResult] = field(default_factory=list)
    internal_error: str = ""

    def to_dict(self) -> dict:
        return {
            "contestant": self.contestant,
            "language": self.language,
            "problem": {"id": self.problem_id, "name": self.problem_name, "title": self.problem_title},
            "score": self.score,
            "full_score": self.full_score,
            "status": self.status,
            "counts": self.counts,
            "total_time_ms": self.total_time_ms,
            "max_time_ms": self.max_time_ms,
            "compile_info": self.compile_info,
            "error_summary": self.error_summary,
            "source": self.source,
            "compile_log": self.compile_log,
            "testcases": [tc.to_dict() for tc in self.testcases],
        }


@dataclass
class JudgeRun:
    config: JudgeConfig
    env: Environment
    results: List[ProblemResult]
    warnings: List[str]
    ranking: List[dict]
    problem_stats: List[dict]
    submissions_dir: Path
    data_dir: Path
    output_dir: Path
    temp_root: Optional[Path]
    workers: int
    filters: dict
    started_at: str
    finished_at: str = ""
    duration_ms: int = 0
    system_failures: List[str] = field(default_factory=list)


@dataclass
class _Context:
    cfg: JudgeConfig
    env: Environment
    output_dir: Path
    temp_root: Path
    keep_temp: bool

    @property
    def logs_dir(self) -> Path:
        return self.output_dir / "logs"

    @property
    def compile_error_dir(self) -> Path:
        return self.output_dir / "compile_error"


def _write_text(path: Path, text: str) -> None:
    ensure_dir(path.parent)
    path.write_text(text, encoding="utf-8", errors="replace")


def _counts(rows: List[TestcaseResult]) -> Dict[str, int]:
    counts = {status: 0 for status in ALL_STATUSES}
    for row in rows:
        counts[row.status] = counts.get(row.status, 0) + 1
    return counts


def _compact_log(text: str, limit: int = 500) -> str:
    """从编译/语法检查日志中提取关键错误行（单行摘要）。"""
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    if not lines:
        return ""
    meaningful = [line for line in lines
                  if not re.match(r"^(命令|耗时|退出结果)[:：]", line)]
    lines = meaningful or lines

    def priority(line: str) -> int:
        if re.search(r"(SyntaxError|Error:|error:|fatal error|错误[:：])", line):
            return 0
        if re.search(r"(Traceback|失败|未找到|cannot|undefined|错误)", line):
            return 1
        return 2

    ranked = sorted(range(len(lines)), key=lambda idx: (priority(lines[idx]), idx))
    chosen = sorted(ranked[:2])
    message = " | ".join(lines[idx] for idx in chosen)
    if len(message) > limit:
        message = message[:limit] + "..."
    return message


def _error_summary(rows: List[TestcaseResult]) -> str:
    groups: Dict[str, List[str]] = {}
    for row in rows:
        if row.status not in ("AC", "Skipped"):
            groups.setdefault(row.status, []).append(row.id)
    if not groups:
        return ""
    order = ["CE", "Missing", "InvalidFile", "NoInterpreter", "TLE", "MLE", "RE", "OLE", "WA"]
    parts = []
    for status in order:
        ids = groups.get(status)
        if ids:
            shown = ",".join(ids[:10])
            if len(ids) > 10:
                shown += ",..."
            parts.append("%s:%s" % (status, shown))
    return "; ".join(parts)


def _uniform_result(unit: SubmissionUnit,
                    status: str,
                    detail: str,
                    compile_info: str,
                    cfg: JudgeConfig,
                    internal_error: str = "") -> ProblemResult:
    problem = unit.problem
    if status == "CE":
        compact = _compact_log(detail)
        excerpt = compact
        summary = compact if compact.upper().startswith("CE:") else "CE: " + compact
    else:
        excerpt = truncate_text(detail, cfg.stderr_excerpt_chars)
        summary = detail
    rows = []
    for tc in problem.testcases:
        time_limit = problem.time_limit_for(tc, unit.language)
        memory_limit = problem.memory_limit_for(tc, unit.language)
        rows.append(TestcaseResult(
            id=tc.id,
            status=status,
            score=0,
            time_limit_ms=time_limit,
            memory_limit_mb=memory_limit,
            checker=tc.checker,
            input_file=tc.input,
            answer_file=tc.answer,
            stderr_excerpt=excerpt,
            note=detail if status in ("Missing", "InvalidFile", "NoInterpreter", "CE") else "",
        ))
    return ProblemResult(
        contestant=unit.contestant,
        language=unit.language,
        problem_id=problem.id,
        problem_name=problem.name,
        problem_title=problem.title,
        score=0,
        full_score=problem.full_score,
        status=status,
        counts=_counts(rows),
        total_time_ms=0,
        max_time_ms=0,
        compile_info=compile_info,
        error_summary=truncate_text(summary, 500),
        source=str(unit.source) if unit.source else "",
        testcases=rows,
        internal_error=internal_error,
    )


def _prepare_program(unit: SubmissionUnit, ctx: _Context) -> (bool, str, Optional[Path], str):
    """编译/语法检查。返回 (是否可运行, 编译信息, 可执行文件, 日志文本)。"""
    problem = unit.problem
    cfg = ctx.cfg
    key = unit_key(unit.contestant, unit.language, problem.name)
    log_path = ctx.logs_dir / key / "compile.log"
    assert unit.source is not None

    if unit.language == "cpp":
        if not ctx.env.cpp.available:
            text = "C++ 编译器不可用：%s" % (ctx.env.cpp.error or ctx.env.cpp.command)
            _write_text(log_path, text)
            _write_text(ctx.compile_error_dir / (key + ".txt"), text)
            return False, "CE（编译器不可用）", None, text
        build_dir = ctx.temp_root / "build" / key
        result = runner.compile_cpp(
            ctx.env.cpp.argv,
            problem.cpp_flags if problem.cpp_flags is not None else ctx.cfg.cpp.flags,
            ctx.cfg.cpp.std,
            unit.source,
            build_dir,
            ctx.cfg.cpp.compile_timeout_ms,
        )
        header = "命令: %s\n耗时: %d ms\n退出结果: %s\n\n" % (
            " ".join(result.command), result.duration_ms, "成功" if result.ok else "失败")
        text = header + (result.log or "(无编译输出)")
        _write_text(log_path, text)
        if not result.ok:
            _write_text(ctx.compile_error_dir / (key + ".txt"), text)
            return False, "CE", None, text
        return True, "OK", result.executable, text

    # Python：可选语法检查
    do_check = ctx.cfg.python.syntax_check and (problem.python_syntax_check is not False)
    if not do_check:
        _write_text(log_path, "未执行 Python 语法检查（配置关闭）\n")
        return True, "未做语法检查", None, ""
    result = runner.check_python_syntax(ctx.env.python.selected_argv, unit.source, 30000)
    header = "命令: %s\n耗时: %d ms\n退出结果: %s\n\n" % (
        " ".join(result.command), result.duration_ms, "成功" if result.ok else "失败")
    text = header + (result.log or "(无输出)")
    _write_text(log_path, text)
    if not result.ok:
        _write_text(ctx.compile_error_dir / (key + ".txt"), text)
        return False, "CE", None, text
    return True, "语法检查通过", None, text


def _run_testcase(unit: SubmissionUnit,
                  tc: TestCaseConfig,
                  exe: Optional[Path],
                  ctx: _Context,
                  key: str) -> TestcaseResult:
    problem = unit.problem
    run_dir = ctx.temp_root / "run" / key / ("tc-" + safe_name(tc.id))
    if run_dir.exists():
        shutil.rmtree(run_dir, ignore_errors=True)
    ensure_dir(run_dir)
    out_path = run_dir / "user.out"
    err_path = run_dir / "stderr.txt"

    if unit.language == "cpp":
        argv = [str(exe)] + list(problem.cpp_run_args) + list(ctx.cfg.cpp.run_args)
    else:
        argv = list(ctx.env.python.selected_argv) + [str(unit.source)] + list(problem.python_run_args)

    time_limit = problem.time_limit_for(tc, unit.language)
    memory_limit = problem.memory_limit_for(tc, unit.language)

    outcome = runner.run_program(
        argv,
        cwd=run_dir,
        stdin_path=tc.input_path,
        out_path=out_path,
        err_path=err_path,
        time_limit_ms=time_limit,
        memory_limit_mb=memory_limit,
        output_limit_bytes=ctx.cfg.output_limit_bytes,
    )

    status = outcome.status
    score = 0.0
    compare_result = ""
    compare_message = ""

    if not status:
        try:
            out_size = out_path.stat().st_size
        except OSError:
            out_size = 0
        if out_size > ctx.cfg.compare_max_bytes:
            status = "WA"
            compare_result = "WA"
            compare_message = "输出 %d 字节，超过比较上限 %d 字节" % (out_size, ctx.cfg.compare_max_bytes)
        else:
            actual = out_path.read_bytes() if out_path.exists() else b""
            expected = tc.answer_path.read_bytes() if tc.answer_path else b""
            cmp = compare_output(actual, expected, tc.checker, ctx.cfg.compare_max_bytes)
            compare_result = "AC" if cmp.ok else "WA"
            compare_message = cmp.message
            status = compare_result
            score = tc.score if cmp.ok else 0.0

    excerpt = truncate_text(outcome.stderr_text, ctx.cfg.stderr_excerpt_chars)
    if outcome.stderr_text:
        _write_text(ctx.logs_dir / key / ("tc-%s.stderr.txt" % safe_name(tc.id)),
                    outcome.stderr_text[:256 * 1024])

    if not ctx.keep_temp:
        shutil.rmtree(run_dir, ignore_errors=True)

    return TestcaseResult(
        id=tc.id,
        status=status,
        score=score,
        time_ms=outcome.time_ms,
        memory_kb=outcome.memory_kb,
        exit_code=outcome.exit_code,
        signal=outcome.signal,
        stdout_bytes=outcome.stdout_bytes,
        stderr_excerpt=excerpt,
        compare_result=compare_result,
        compare_message=compare_message,
        time_limit_ms=time_limit,
        memory_limit_mb=memory_limit,
        checker=tc.checker,
        input_file=tc.input,
        answer_file=tc.answer,
        note=outcome.note,
    )


def judge_unit(unit: SubmissionUnit, ctx: _Context) -> ProblemResult:
    problem = unit.problem
    key = unit_key(unit.contestant, unit.language, problem.name)

    if unit.issue:
        return _uniform_result(unit, unit.issue, unit.detail,
                               "未编译（%s）" % unit.issue, ctx.cfg)

    if unit.language == "python" and not ctx.env.python.available:
        detail = "NoInterpreter: %s" % (ctx.env.python.error or "未找到可用 Python 解释器")
        return _uniform_result(unit, "NoInterpreter", detail, "无解释器", ctx.cfg)

    try:
        ok, compile_info, exe, log_text = _prepare_program(unit, ctx)
    except Exception as exc:  # 防御：编译阶段内部错误不中断其他单元
        return _uniform_result(unit, "Skipped", "测评机内部错误: %s" % exc,
                               "内部错误", ctx.cfg, internal_error=str(exc))

    if not ok:
        detail = truncate_text(log_text.strip(), 800) or "编译失败"
        if compile_info.startswith("CE（"):
            info = compile_info
        else:
            info = "CE（编译错误）" if unit.language == "cpp" else "CE（语法错误）"
        return _uniform_result(unit, "CE", detail, info, ctx.cfg)

    rows: List[TestcaseResult] = []
    failed = False
    for tc in problem.testcases:
        time_limit = problem.time_limit_for(tc, unit.language)
        memory_limit = problem.memory_limit_for(tc, unit.language)
        if failed and ctx.cfg.stop_on_first_failure:
            rows.append(TestcaseResult(
                id=tc.id, status="Skipped", score=0,
                time_limit_ms=time_limit, memory_limit_mb=memory_limit,
                checker=tc.checker, input_file=tc.input, answer_file=tc.answer,
                note="前序测试点未通过，按配置跳过"))
            continue
        try:
            row = _run_testcase(unit, tc, exe, ctx, key)
        except Exception as exc:
            row = TestcaseResult(
                id=tc.id, status="Skipped", score=0,
                time_limit_ms=time_limit, memory_limit_mb=memory_limit,
                checker=tc.checker, input_file=tc.input, answer_file=tc.answer,
                note="测评机内部错误: %s" % exc)
        rows.append(row)
        if row.status != "AC":
            failed = True

    return ProblemResult(
        contestant=unit.contestant,
        language=unit.language,
        problem_id=problem.id,
        problem_name=problem.name,
        problem_title=problem.title,
        score=sum(row.score for row in rows),
        full_score=problem.full_score,
        status=aggregate_status(row.status for row in rows),
        counts=_counts(rows),
        total_time_ms=sum(row.time_ms for row in rows),
        max_time_ms=max((row.time_ms for row in rows), default=0),
        compile_info="编译通过" if unit.language == "cpp" else compile_info,
        error_summary=_error_summary(rows),
        source=str(unit.source),
        compile_log=str((ctx.logs_dir / key / "compile.log").relative_to(ctx.output_dir)),
        testcases=rows,
    )


def _build_ranking(results: List[ProblemResult], env: Environment) -> List[dict]:
    groups: Dict[tuple, List[ProblemResult]] = {}
    for row in results:
        groups.setdefault((row.language, row.contestant), []).append(row)

    entries = []
    for (lang, contestant), rows in groups.items():
        total = sum(r.score for r in rows)
        total_time = sum(r.total_time_ms for r in rows)
        ac = sum(1 for r in rows if r.status == "AC")
        notes = []
        if lang == "python" and env.python.version_mismatch:
            notes.append("Python 版本不匹配(实际 %s)" % env.python.actual_version)
        if any(r.status in ("Missing", "InvalidFile") for r in rows):
            notes.append("存在缺题/非法文件")
        if any(r.status == "NoInterpreter" for r in rows):
            notes.append("无可用 Python 解释器")
        entries.append({
            "contestant": contestant,
            "language": lang,
            "total_score": total,
            "total_time_ms": total_time,
            "ac_problems": ac,
            "non_ac_problems": len(rows) - ac,
            "ce_problems": sum(1 for r in rows if r.status == "CE"),
            "re_problems": sum(1 for r in rows if r.status == "RE"),
            "notes": "；".join(dict.fromkeys(notes)),
        })

    lang_order = {"cpp": 0, "python": 1}
    entries.sort(key=lambda e: (-e["total_score"], e["total_time_ms"],
                                lang_order.get(e["language"], 9), e["contestant"]))
    rank = 0
    prev = None
    for idx, entry in enumerate(entries, 1):
        signature = (entry["total_score"], entry["total_time_ms"])
        if signature != prev:
            rank = idx
            prev = signature
        entry["rank"] = rank
    return entries


def _build_problem_stats(results: List[ProblemResult], cfg: JudgeConfig) -> List[dict]:
    stats = []
    for lang in ("cpp", "python"):
        for problem in cfg.problems:
            if lang not in problem.languages:
                continue
            rows = [r for r in results if r.language == lang and r.problem_name == problem.name]
            if not rows:
                continue
            counts = {status: 0 for status in ALL_STATUSES}
            for row in rows:
                for status, num in row.counts.items():
                    counts[status] = counts.get(status, 0) + num
            scores = [r.score for r in rows]
            stats.append({
                "language": lang,
                "problem_id": problem.id,
                "problem_name": problem.name,
                "problem_title": problem.title,
                "full_score": problem.full_score,
                "participants": len(rows),
                "ac_participants": sum(1 for r in rows if r.status == "AC"),
                "average_score": round(sum(scores) / len(scores), 2) if scores else 0,
                "max_score": max(scores) if scores else 0,
                "counts": counts,
            })
    return stats


def run_judge(cfg: JudgeConfig,
              env: Environment,
              units: List[SubmissionUnit],
              submissions_dir: Path,
              data_dir: Path,
              output_dir: Path,
              workers: int,
              filters: dict,
              discovery_warnings: Optional[List[str]] = None,
              progress: Optional[Callable[[int, int, SubmissionUnit], None]] = None,
              ) -> JudgeRun:
    started = now_iso()
    start_perf = time.perf_counter()
    output_dir = Path(output_dir).resolve()
    ensure_dir(output_dir)
    ensure_dir(output_dir / "logs")
    ensure_dir(output_dir / "compile_error")
    temp_root = Path(tempfile.mkdtemp(prefix="noijudge_")).resolve()
    ctx = _Context(cfg=cfg, env=env, output_dir=output_dir,
                   temp_root=temp_root, keep_temp=cfg.keep_temp)

    results: List[Optional[ProblemResult]] = [None] * len(units)
    if units:
        max_workers = max(1, min(workers, len(units)))
        with ThreadPoolExecutor(max_workers=max_workers) as pool:
            futures = {pool.submit(judge_unit, unit, ctx): idx for idx, unit in enumerate(units)}
            done = 0
            for future in as_completed(futures):
                idx = futures[future]
                unit = units[idx]
                try:
                    results[idx] = future.result()
                except Exception as exc:
                    results[idx] = _uniform_result(
                        unit, "Skipped", "测评机内部错误: %s" % exc, "内部错误", cfg,
                        internal_error=str(exc))
                done += 1
                if progress:
                    progress(done, len(units), unit)

    final_results = [r for r in results if r is not None]
    warnings = list(discovery_warnings or [])
    for note in env.python.risk_notes:
        warnings.append("Python: " + note)
    for note in env.cpp.error and [env.cpp.error] or []:
        warnings.append("C++: " + note)

    system_failures: List[str] = []
    if any(u.language == "cpp" for u in units) and not env.cpp.available:
        system_failures.append("C++ 编译器不可用：%s" % (env.cpp.error or env.cpp.command))
    if any(u.language == "python" for u in units) and not env.python.available:
        system_failures.append("Python 解释器不可用：%s" % env.python.error)
    for row in final_results:
        if row.internal_error:
            system_failures.append("%s/%s/%s 内部错误：%s" % (
                row.contestant, row.language, row.problem_name, row.internal_error))

    ranking = _build_ranking(final_results, env)
    problem_stats = _build_problem_stats(final_results, cfg)
    finished = now_iso()
    duration_ms = int((time.perf_counter() - start_perf) * 1000)

    if not cfg.keep_temp:
        shutil.rmtree(temp_root, ignore_errors=True)
        kept_temp = None
    else:
        kept_temp = temp_root

    return JudgeRun(
        config=cfg,
        env=env,
        results=final_results,
        warnings=warnings,
        ranking=ranking,
        problem_stats=problem_stats,
        submissions_dir=Path(submissions_dir).resolve(),
        data_dir=Path(data_dir).resolve(),
        output_dir=output_dir,
        temp_root=kept_temp,
        workers=workers,
        filters=filters,
        started_at=started,
        finished_at=finished,
        duration_ms=duration_ms,
        system_failures=system_failures,
    )
