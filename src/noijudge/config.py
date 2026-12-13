"""配置加载与校验（YAML / JSON）。"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from .util import ConfigError

LANG_ALIASES = {
    "cpp": "cpp", "c++": "cpp", "cxx": "cpp", "c plus plus": "cpp",
    "c/c++": "cpp", "c": "cpp",
    "python": "python", "python3": "python", "py": "python", "python 3": "python",
}
CHECKER_ALIASES = {
    "default": "ignore_trailing_space",
    "ignore_trailing_space": "ignore_trailing_space",
    "trailing_space": "ignore_trailing_space",
    "strict": "strict",
    "exact": "strict",
}
DEFAULT_PYTHON_CANDIDATES = ["python3.7", "python3", "python", "py -3.7", "py -3"]
MAX_SOURCE_BYTES = 100 * 1024


@dataclass
class TestCaseConfig:
    id: str
    input: str
    answer: str
    score: float
    time_limit_ms: int
    memory_limit_mb: int
    checker: str
    time_limit_explicit: bool = False
    memory_limit_explicit: bool = False
    lang_time_limits: Dict[str, int] = field(default_factory=dict)
    lang_memory_limits: Dict[str, int] = field(default_factory=dict)
    input_path: Optional[Path] = None
    answer_path: Optional[Path] = None


@dataclass
class ProblemConfig:
    id: str
    name: str
    title: str
    languages: List[str]
    default_time_limit_ms: int
    default_memory_limit_mb: int
    checker: str
    testcases: List[TestCaseConfig]
    lang_time_limits: Dict[str, int] = field(default_factory=dict)
    lang_memory_limits: Dict[str, int] = field(default_factory=dict)
    cpp_flags: Optional[List[str]] = None
    cpp_run_args: List[str] = field(default_factory=list)
    python_run_args: List[str] = field(default_factory=list)
    python_syntax_check: Optional[bool] = None

    @property
    def full_score(self) -> float:
        return sum(tc.score for tc in self.testcases)

    def time_limit_for(self, tc: TestCaseConfig, language: str) -> int:
        """按语言解析测试点时限。

        优先级：测试点语言专用 > 测试点显式通用 > 题目语言专用 > 题目默认。
        """
        if language in tc.lang_time_limits:
            return tc.lang_time_limits[language]
        if tc.time_limit_explicit:
            return tc.time_limit_ms
        if language in self.lang_time_limits:
            return self.lang_time_limits[language]
        return self.default_time_limit_ms

    def memory_limit_for(self, tc: TestCaseConfig, language: str) -> int:
        """按语言解析测试点内存限制，优先级同时限。"""
        if language in tc.lang_memory_limits:
            return tc.lang_memory_limits[language]
        if tc.memory_limit_explicit:
            return tc.memory_limit_mb
        if language in self.lang_memory_limits:
            return self.lang_memory_limits[language]
        return self.default_memory_limit_mb

    def limits_summary(self) -> str:
        text = "%d ms / %d MB" % (self.default_time_limit_ms, self.default_memory_limit_mb)
        extras = []
        for language in ("cpp", "python"):
            if language in self.lang_time_limits or language in self.lang_memory_limits:
                time_limit = self.lang_time_limits.get(language, self.default_time_limit_ms)
                memory_limit = self.lang_memory_limits.get(language, self.default_memory_limit_mb)
                display = "C++" if language == "cpp" else "Python"
                extras.append("%s %d ms / %d MB" % (display, time_limit, memory_limit))
        if extras:
            text += "（" + "；".join(extras) + "）"
        return text


@dataclass
class CppConfig:
    compiler: str = "g++"
    std: str = "c++14"
    flags: List[str] = field(default_factory=lambda: ["-O2"])
    extension: str = ".cpp"
    compile_timeout_ms: int = 60000
    run_args: List[str] = field(default_factory=list)


@dataclass
class PythonConfig:
    target_version: str = "3.7"
    target_tuple: tuple = (3, 7)
    candidates: List[str] = field(default_factory=lambda: list(DEFAULT_PYTHON_CANDIDATES))
    allow_version_mismatch: bool = True
    require_exact_version: bool = False
    executable: Optional[str] = None
    syntax_check: bool = True
    extension: str = ".py"


@dataclass
class JudgeConfig:
    path: Path
    base_dir: Path
    data_dir: Optional[str]
    problems: List[ProblemConfig]
    cpp: CppConfig
    python: PythonConfig
    workers: int
    output_limit_bytes: int
    compare_max_bytes: int
    stderr_excerpt_chars: int
    stop_on_first_failure: bool
    keep_temp: bool
    min_free_mb: int
    data_path: Optional[Path] = None

    def ordered_problems(self) -> List[ProblemConfig]:
        return list(self.problems)

    def find_problem(self, token: str) -> Optional[ProblemConfig]:
        for p in self.problems:
            if token in (p.id, p.name):
                return p
        return None


def _read_config_data(path: Path) -> Any:
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".json":
        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            raise ConfigError("配置文件 JSON 解析失败: %s" % exc)
    use_pyyaml = os.environ.get("NOIJUDGE_FORCE_MINYAML") != "1"
    if use_pyyaml:
        try:
            import yaml  # type: ignore
            try:
                return yaml.safe_load(text)
            except Exception as exc:
                raise ConfigError("配置文件 YAML 解析失败: %s" % exc)
        except ImportError:
            pass
    from . import yamlmini
    try:
        return yamlmini.loads(text)
    except yamlmini.YamlError as exc:
        raise ConfigError("配置文件 YAML 解析失败: %s" % exc)


def _as_int(value, label: str, errors: List[str], default: int, minimum: int = 0) -> int:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int):
        try:
            value = int(str(value).strip())
        except (TypeError, ValueError):
            errors.append("%s 必须是整数，实际为 %r" % (label, value))
            return default
    if value < minimum:
        errors.append("%s 不能小于 %d，实际为 %d" % (label, minimum, value))
        return default
    return int(value)


def _as_number(value, label: str, errors: List[str], default: float) -> float:
    if value is None:
        return default
    if isinstance(value, bool):
        errors.append("%s 必须是数字，实际为 %r" % (label, value))
        return default
    try:
        num = float(value)
    except (TypeError, ValueError):
        errors.append("%s 必须是数字，实际为 %r" % (label, value))
        return default
    if num < 0:
        errors.append("%s 不能为负数，实际为 %s" % (label, value))
        return default
    return num


def _as_bool(value, label: str, errors: List[str], default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in ("true", "yes", "on", "1"):
        return True
    if text in ("false", "no", "off", "0"):
        return False
    errors.append("%s 必须是布尔值，实际为 %r" % (label, value))
    return default


def _as_str(value, label: str, errors: List[str], default: str = "") -> str:
    if value is None:
        return default
    if isinstance(value, (dict, list)):
        errors.append("%s 必须是字符串，实际为 %r" % (label, value))
        return default
    return str(value).strip()


def _as_str_list(value, label: str, errors: List[str], default: List[str]) -> List[str]:
    if value is None:
        return list(default)
    if isinstance(value, str):
        return [value]
    if not isinstance(value, list):
        errors.append("%s 必须是字符串列表，实际为 %r" % (label, value))
        return list(default)
    out = []
    for i, item in enumerate(value):
        if isinstance(item, (dict, list)):
            errors.append("%s[%d] 必须是字符串" % (label, i))
            continue
        out.append(str(item))
    return out


def _normalize_language(token: str) -> Optional[str]:
    return LANG_ALIASES.get(str(token).strip().lower())


def normalize_language(token: str) -> Optional[str]:
    return _normalize_language(token)


def _normalize_checker(token: str, label: str, errors: List[str]) -> str:
    key = str(token).strip().lower()
    if key not in CHECKER_ALIASES:
        errors.append("%s 非法比较方式 %r（可选 default/ignore_trailing_space/strict）" % (label, token))
        return "ignore_trailing_space"
    return CHECKER_ALIASES[key]


def _parse_language_limits(value, label: str, errors: List[str]):
    """解析 limits: {cpp: {time_limit_ms, memory_limit_mb}, python: {...}}。"""
    time_limits: Dict[str, int] = {}
    memory_limits: Dict[str, int] = {}
    if value is None:
        return time_limits, memory_limits
    if not isinstance(value, dict):
        errors.append("%s 必须是映射（按语言配置 time_limit_ms / memory_limit_mb）" % label)
        return time_limits, memory_limits
    for raw_lang, spec in value.items():
        lang = _normalize_language(str(raw_lang))
        if lang is None:
            errors.append("%s 含未知语言 %r（仅支持 cpp/python）" % (label, raw_lang))
            continue
        if spec is None:
            continue
        if not isinstance(spec, dict):
            errors.append("%s.%s 必须是映射" % (label, lang))
            continue
        for key in spec:
            if key not in ("time_limit_ms", "memory_limit_mb"):
                errors.append("%s.%s 含未知字段 %r（仅支持 time_limit_ms / memory_limit_mb）"
                              % (label, lang, key))
        if spec.get("time_limit_ms") is not None:
            time_limits[lang] = _as_int(spec.get("time_limit_ms"),
                                        "%s.%s.time_limit_ms" % (label, lang), errors, 1, 1)
        if spec.get("memory_limit_mb") is not None:
            memory_limits[lang] = _as_int(spec.get("memory_limit_mb"),
                                          "%s.%s.memory_limit_mb" % (label, lang), errors, 1, 1)
    return time_limits, memory_limits


def load_config(path) -> JudgeConfig:
    path = Path(path).resolve()
    if not path.exists():
        raise ConfigError("配置文件不存在: %s" % path)
    raw = _read_config_data(path)
    if not isinstance(raw, dict):
        raise ConfigError("配置文件根节点必须是映射（dict）")

    errors: List[str] = []
    base_dir = path.parent

    # ---- 全局设置 ----
    global_checker_raw = raw.get("checker", "ignore_trailing_space")
    if not isinstance(global_checker_raw, str):
        errors.append("checker 必须是字符串")
        global_checker_raw = "ignore_trailing_space"
    global_checker = _normalize_checker(global_checker_raw, "checker", errors)

    workers = _as_int(raw.get("workers"), "workers", errors, min(4, os.cpu_count() or 4), 1)
    output_limit_bytes = _as_int(raw.get("output_limit_bytes"), "output_limit_bytes", errors, 64 * 1024 * 1024, 1)
    compare_max_bytes = _as_int(raw.get("compare_max_bytes"), "compare_max_bytes", errors, 16 * 1024 * 1024, 1)
    stderr_excerpt_chars = _as_int(raw.get("stderr_excerpt_chars"), "stderr_excerpt_chars", errors, 2000, 0)
    stop_on_first_failure = _as_bool(raw.get("stop_on_first_failure"), "stop_on_first_failure", errors, False)
    keep_temp = _as_bool(raw.get("keep_temp"), "keep_temp", errors, False)
    min_free_mb = _as_int(raw.get("min_free_mb"), "min_free_mb", errors, 200, 0)
    data_dir = raw.get("data_dir")
    if data_dir is not None:
        data_dir = _as_str(data_dir, "data_dir", errors)

    # ---- 语言设置 ----
    languages_raw = raw.get("languages") or {}
    if not isinstance(languages_raw, dict):
        errors.append("languages 必须是映射")
        languages_raw = {}
    cpp_raw = languages_raw.get("cpp") or {}
    py_raw = languages_raw.get("python") or {}
    if not isinstance(cpp_raw, dict):
        errors.append("languages.cpp 必须是映射")
        cpp_raw = {}
    if not isinstance(py_raw, dict):
        errors.append("languages.python 必须是映射")
        py_raw = {}

    cpp = CppConfig(
        compiler=_as_str(cpp_raw.get("compiler"), "languages.cpp.compiler", errors, "g++"),
        std=_as_str(cpp_raw.get("std"), "languages.cpp.std", errors, "c++14"),
        flags=_as_str_list(cpp_raw.get("flags"), "languages.cpp.flags", errors, ["-O2"]),
        extension=_as_str(cpp_raw.get("extension"), "languages.cpp.extension", errors, ".cpp"),
        compile_timeout_ms=_as_int(cpp_raw.get("compile_timeout_ms"), "languages.cpp.compile_timeout_ms", errors, 60000, 1000),
        run_args=_as_str_list(cpp_raw.get("run_args"), "languages.cpp.run_args", errors, []),
    )
    if not cpp.extension.startswith("."):
        cpp.extension = "." + cpp.extension
    if not cpp.compiler:
        errors.append("languages.cpp.compiler 不能为空")

    py_sec = raw.get("python") or {}
    if not isinstance(py_sec, dict):
        errors.append("python 必须是映射")
        py_sec = {}
    target_version = _as_str(py_sec.get("target_version"), "python.target_version", errors, "3.7")
    if not re.match(r"^\d+\.\d+$", target_version):
        errors.append("python.target_version 必须是 major.minor 形式，例如 \"3.7\"")
        target_version = "3.7"
    target_tuple = tuple(int(x) for x in target_version.split("."))
    candidates = _as_str_list(py_sec.get("candidates"), "python.candidates", errors, DEFAULT_PYTHON_CANDIDATES)
    candidates = [c for c in candidates if c.strip()]
    if not candidates:
        errors.append("python.candidates 不能为空")
    python = PythonConfig(
        target_version=target_version,
        target_tuple=target_tuple,
        candidates=candidates,
        allow_version_mismatch=_as_bool(py_sec.get("allow_version_mismatch"), "python.allow_version_mismatch", errors, True),
        require_exact_version=_as_bool(py_sec.get("require_exact_version"), "python.require_exact_version", errors, False),
        executable=_as_str(py_sec.get("executable"), "python.executable", errors, "") or None,
        syntax_check=_as_bool(py_sec.get("syntax_check"), "python.syntax_check", errors, True),
        extension=_as_str(py_sec.get("extension"), "languages.python.extension", errors, ".py"),
    )
    if not python.extension.startswith("."):
        python.extension = "." + python.extension
    if python.require_exact_version and python.allow_version_mismatch:
        # 允许但精确版本优先；仅提示，不视为错误
        pass

    # ---- 题目 ----
    problems_raw = raw.get("problems")
    if not isinstance(problems_raw, list) or not problems_raw:
        raise ConfigError(errors + ["problems 必须是非空列表"])
    problems: List[ProblemConfig] = []
    seen_ids = set()
    seen_names = set()
    for idx, item in enumerate(problems_raw):
        prefix = "problems[%d]" % idx
        if not isinstance(item, dict):
            errors.append("%s 必须是映射" % prefix)
            continue
        pid = _as_str(item.get("id"), prefix + ".id", errors)
        name = _as_str(item.get("name"), prefix + ".name", errors)
        title = _as_str(item.get("title"), prefix + ".title", errors, name)
        if not pid:
            errors.append("%s.id 不能为空" % prefix)
        if not name:
            errors.append("%s.name 不能为空" % prefix)
        elif re.search(r"[\\/]", name) or name in (".", ".."):
            errors.append("%s.name 不能包含路径分隔符: %r" % (prefix, name))
        if pid in seen_ids:
            errors.append("%s.id 重复: %s" % (prefix, pid))
        if name in seen_names:
            errors.append("%s.name 重复: %s" % (prefix, name))
        seen_ids.add(pid)
        seen_names.add(name)

        lang_tokens = item.get("languages")
        if lang_tokens is None:
            lang_list = ["cpp", "python"]
        else:
            lang_list = []
            for token in _as_str_list(lang_tokens, prefix + ".languages", errors, []):
                norm = _normalize_language(token)
                if norm is None:
                    errors.append("%s.languages 含未知语言 %r" % (prefix, token))
                elif norm not in lang_list:
                    lang_list.append(norm)
            if not lang_list:
                errors.append("%s.languages 不能为空" % prefix)

        default_tl = _as_int(item.get("default_time_limit_ms"), prefix + ".default_time_limit_ms", errors, 1000, 1)
        default_ml = _as_int(item.get("default_memory_limit_mb"), prefix + ".default_memory_limit_mb", errors, 256, 1)
        checker = _normalize_checker(item.get("checker", global_checker), prefix + ".checker", errors)
        problem_lang_tl, problem_lang_ml = _parse_language_limits(
            item.get("limits"), prefix + ".limits", errors)

        compile_raw = item.get("compile") or {}
        if not isinstance(compile_raw, dict):
            errors.append("%s.compile 必须是映射" % prefix)
            compile_raw = {}
        cpp_flags = None
        if "cpp_flags" in compile_raw:
            cpp_flags = _as_str_list(compile_raw.get("cpp_flags"), prefix + ".compile.cpp_flags", errors, [])
        py_syntax = None
        if "python_syntax_check" in compile_raw:
            py_syntax = _as_bool(compile_raw.get("python_syntax_check"), prefix + ".compile.python_syntax_check", errors, True)
        run_raw = item.get("run") or {}
        if not isinstance(run_raw, dict):
            errors.append("%s.run 必须是映射" % prefix)
            run_raw = {}
        cpp_run_args = _as_str_list(run_raw.get("cpp_args"), prefix + ".run.cpp_args", errors, [])
        py_run_args = _as_str_list(run_raw.get("python_args"), prefix + ".run.python_args", errors, [])

        tcs_raw = item.get("testcases")
        if not isinstance(tcs_raw, list) or not tcs_raw:
            errors.append("%s.testcases 必须是非空列表" % prefix)
            tcs_raw = []
        tcs: List[TestCaseConfig] = []
        tc_ids = set()
        for t_idx, tc in enumerate(tcs_raw):
            tprefix = "%s.testcases[%d]" % (prefix, t_idx)
            if not isinstance(tc, dict):
                errors.append("%s 必须是映射" % tprefix)
                continue
            tid = _as_str(tc.get("id"), tprefix + ".id", errors, str(t_idx + 1))
            if tid in tc_ids:
                errors.append("%s.id 重复: %s" % (prefix, tid))
            tc_ids.add(tid)
            inp = _as_str(tc.get("input"), tprefix + ".input", errors)
            ans = _as_str(tc.get("answer"), tprefix + ".answer", errors)
            if not inp:
                errors.append("%s.input 不能为空" % tprefix)
            if not ans:
                errors.append("%s.answer 不能为空" % tprefix)
            tc_lang_tl, tc_lang_ml = _parse_language_limits(
                tc.get("limits"), tprefix + ".limits", errors)
            time_explicit = tc.get("time_limit_ms") is not None
            memory_explicit = tc.get("memory_limit_mb") is not None
            tcs.append(TestCaseConfig(
                id=tid,
                input=inp,
                answer=ans,
                score=_as_number(tc.get("score"), tprefix + ".score", errors, 0),
                time_limit_ms=_as_int(tc.get("time_limit_ms"), tprefix + ".time_limit_ms", errors, default_tl, 1),
                memory_limit_mb=_as_int(tc.get("memory_limit_mb"), tprefix + ".memory_limit_mb", errors, default_ml, 1),
                checker=_normalize_checker(tc.get("checker", checker), tprefix + ".checker", errors),
                time_limit_explicit=time_explicit,
                memory_limit_explicit=memory_explicit,
                lang_time_limits=tc_lang_tl,
                lang_memory_limits=tc_lang_ml,
            ))
        if tcs and sum(t.score for t in tcs) <= 0:
            errors.append("%s 的总分为 0，请检查 testcases.score" % prefix)

        problems.append(ProblemConfig(
            id=pid or name or ("P%d" % (idx + 1)),
            name=name,
            title=title or name,
            languages=lang_list,
            default_time_limit_ms=default_tl,
            default_memory_limit_mb=default_ml,
            lang_time_limits=problem_lang_tl,
            lang_memory_limits=problem_lang_ml,
            checker=checker,
            testcases=tcs,
            cpp_flags=cpp_flags,
            cpp_run_args=cpp_run_args,
            python_run_args=py_run_args,
            python_syntax_check=py_syntax,
        ))

    if errors:
        raise ConfigError(errors)

    return JudgeConfig(
        path=path,
        base_dir=base_dir,
        data_dir=data_dir,
        problems=problems,
        cpp=cpp,
        python=python,
        workers=workers,
        output_limit_bytes=output_limit_bytes,
        compare_max_bytes=compare_max_bytes,
        stderr_excerpt_chars=stderr_excerpt_chars,
        stop_on_first_failure=stop_on_first_failure,
        keep_temp=keep_temp,
        min_free_mb=min_free_mb,
    )


def default_data_dir(cfg: JudgeConfig, cli_data: Optional[str]) -> Path:
    if cli_data:
        return Path(cli_data).resolve()
    if cfg.data_dir:
        p = Path(cfg.data_dir)
        if not p.is_absolute():
            p = cfg.base_dir / p
        return p.resolve()
    return (cfg.base_dir / "data").resolve()


def resolve_data_paths(cfg: JudgeConfig, data_dir: Path) -> None:
    """把 testcase.input/answer 解析成绝对路径，缺失则抛 ConfigError。"""
    errors: List[str] = []

    def _resolve(raw: str, bases: List[Path]) -> Optional[Path]:
        p = Path(raw)
        if p.is_absolute():
            return p if p.is_file() else None
        for base in bases:
            candidate = base / p
            if candidate.is_file():
                return candidate.resolve()
        return None

    for problem in cfg.problems:
        bases = [
            data_dir / problem.name,
            data_dir,
            cfg.base_dir,
            cfg.base_dir / "data",
            cfg.base_dir / "data" / problem.name,
        ]
        for tc in problem.testcases:
            for kind, raw in (("input", tc.input), ("answer", tc.answer)):
                resolved = _resolve(raw, bases)
                if resolved is None and kind == "answer":
                    # 兼容答案文件扩展名 .out / .ans 两种常见约定
                    suffix = Path(raw).suffix.lower()
                    if suffix in (".out", ".ans"):
                        alt = Path(raw).with_suffix(".ans" if suffix == ".out" else ".out")
                        resolved = _resolve(str(alt), bases)
                if resolved is None:
                    errors.append("题目 %s 测试点 %s 的 %s 文件不存在: %s" % (problem.name, tc.id, kind, raw))
                elif kind == "input":
                    tc.input_path = resolved
                else:
                    tc.answer_path = resolved
    if errors:
        raise ConfigError(errors)
