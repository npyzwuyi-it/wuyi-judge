"""提交收集：扫描语言目录、准考证号目录与题目源文件。"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .config import MAX_SOURCE_BYTES, JudgeConfig, ProblemConfig
from .util import ConfigError

NON_SOURCE_SUFFIXES = {
    ".in", ".out", ".ans", ".exe", ".pyc", ".pyo", ".obj", ".o", ".dll",
    ".ilk", ".pdb", ".zip", ".rar", ".7z", ".tar", ".gz", ".txt", ".log",
}
SOURCE_SUFFIXES = {".cpp", ".cc", ".cxx", ".c", ".py", ".pyw"}


@dataclass
class SubmissionUnit:
    contestant: str
    language: str
    problem: ProblemConfig
    source: Optional[Path] = None
    issue: Optional[str] = None          # Missing / InvalidFile
    detail: str = ""
    warnings: List[str] = field(default_factory=list)


def classify_language_dir(name: str) -> Optional[str]:
    norm = re.sub(r"\s+", " ", name.strip().lower().replace("_", " ").replace("-", " "))
    if norm in ("c language", "c", "c++", "cpp", "c plus plus", "c/c++", "c/cpp"):
        return "cpp"
    if norm in ("python", "python3", "py", "python 3"):
        return "python"
    return None


def _natural_key(text: str):
    return [int(part) if part.isdigit() else part.lower()
            for part in re.split(r"(\d+)", str(text))]


def _issue(unit: SubmissionUnit, status: str, detail: str) -> SubmissionUnit:
    unit.issue = status
    unit.detail = detail
    unit.source = None
    return unit


def _scan_dir(directory: Path) -> Tuple[Dict[str, Path], List[str]]:
    """返回 文件名 -> 路径（仅普通文件）与警告列表。"""
    files: Dict[str, Path] = {}
    warnings: List[str] = []
    try:
        entries = sorted(directory.iterdir(), key=lambda p: p.name.lower())
    except OSError as exc:
        warnings.append("无法读取目录 %s: %s" % (directory, exc))
        return files, warnings
    for entry in entries:
        if entry.is_file():
            files[entry.name] = entry
        elif entry.is_dir():
            warnings.append("忽略子目录: %s" % entry)
    return files, warnings


def discover(cfg: JudgeConfig,
             submissions_dir: Path,
             languages: Optional[List[str]] = None,
             contestants: Optional[List[str]] = None,
             problems: Optional[List[ProblemConfig]] = None,
             ) -> Tuple[List[SubmissionUnit], List[str]]:
    submissions_dir = Path(submissions_dir).resolve()
    if not submissions_dir.is_dir():
        raise ConfigError("提交目录不存在或不是目录: %s" % submissions_dir)

    warnings: List[str] = []
    lang_filter = languages or ["cpp", "python"]
    problem_filter = problems or cfg.problems
    contestant_filter = set(contestants or [])

    # 语言目录（兼容 C language / C++ 两种命名）
    lang_dirs: Dict[str, List[Path]] = {"cpp": [], "python": []}
    unknown_dirs: List[str] = []
    for entry in sorted(submissions_dir.iterdir(), key=lambda p: p.name.lower()):
        if entry.is_dir():
            lang = classify_language_dir(entry.name)
            if lang is None:
                unknown_dirs.append(entry.name)
            elif lang in lang_dirs and lang in lang_filter:
                lang_dirs[lang].append(entry)
        else:
            warnings.append("忽略提交根目录下的文件: %s" % entry.name)

    if unknown_dirs:
        warnings.append("未识别的语言目录（已忽略）: %s" % ", ".join(unknown_dirs))
    for lang in ("cpp", "python"):
        if len(lang_dirs[lang]) > 1:
            warnings.append("%s 存在多个等价语言目录（将合并读取）: %s" % (
                lang, ", ".join(d.name for d in lang_dirs[lang])))

    available_langs = [lang for lang in ("cpp", "python") if lang in lang_filter]
    if not any(lang_dirs[lang] for lang in available_langs):
        warnings.append("提交目录下没有找到可用的语言目录（C language / C++ / Python）")

    units: List[SubmissionUnit] = []
    for lang in available_langs:
        dirs = lang_dirs.get(lang) or []
        if not dirs:
            continue
        problems_for_lang = [p for p in problem_filter if lang in p.languages]
        if not problems_for_lang:
            continue

        # 合并多个等价目录中的准考证号（同一选手可能分散在 C language 与 C++ 中）
        contestant_dirs: Dict[str, List[Path]] = {}
        for root in dirs:
            for entry in sorted(root.iterdir(), key=lambda p: p.name.lower()):
                if entry.is_dir():
                    contestant_dirs.setdefault(entry.name, []).append(entry)
                else:
                    warnings.append("忽略 %s 下的文件: %s" % (root.name, entry.name))

        selected = sorted(contestant_dirs, key=_natural_key)
        if contestant_filter:
            selected = [c for c in selected if c in contestant_filter]
        if not selected and contestant_filter:
            warnings.append("%s 目录下没有匹配的准考证号: %s" % (
                "/".join(d.name for d in dirs), ", ".join(sorted(contestant_filter))))

        all_problem_names = {p.name for p in cfg.problems}
        for contestant in selected:
            seen_files: Dict[str, Path] = {}
            scan_warnings: List[str] = []
            for directory in contestant_dirs[contestant]:
                files, part_warnings = _scan_dir(directory)
                scan_warnings.extend(part_warnings)
                for fname, fpath in files.items():
                    seen_files.setdefault(fname, fpath)
            warnings.extend(scan_warnings)
            unit_warnings: List[str] = []

            # 非源文件与无法对应题目的文件：记录警告
            for fname, fpath in seen_files.items():
                suffix = fpath.suffix.lower()
                if suffix in NON_SOURCE_SUFFIXES:
                    warnings.append("忽略非源文件（%s）: %s" % (suffix, fpath))
                elif fpath.stem not in all_problem_names:
                    warnings.append("无法对应任何题目的文件（已忽略）: %s" % fpath)

            for problem in problems_for_lang:
                ext = cfg.cpp.extension if lang == "cpp" else cfg.python.extension
                expected = problem.name + ext
                unit = SubmissionUnit(contestant=contestant, language=lang, problem=problem)
                unit.warnings = list(unit_warnings)

                if expected in seen_files:
                    src = seen_files[expected]
                    try:
                        size = src.stat().st_size
                    except OSError as exc:
                        units.append(_issue(unit, "InvalidFile", "无法读取源文件: %s" % exc))
                        continue
                    if size > MAX_SOURCE_BYTES:
                        units.append(_issue(
                            unit, "InvalidFile",
                            "FileTooLarge(OLE): %s 大小 %d 字节，超过 %d 字节限制" % (
                                expected, size, MAX_SOURCE_BYTES)))
                    elif size == 0:
                        unit.source = src
                        units.append(unit)
                    else:
                        unit.source = src
                        units.append(unit)
                    continue

                # 未找到精确文件名：判断是缺题还是文件名/扩展名不合规
                reason = None
                found_name = None
                for fname, fpath in seen_files.items():
                    suffix = fpath.suffix.lower()
                    looks_like_source = suffix in SOURCE_SUFFIXES or suffix == ""
                    if looks_like_source and fpath.stem.lower() == problem.name.lower():
                        reason = "文件名/扩展名不符合要求：应为 %s，发现 %s" % (expected, fname)
                        found_name = fname
                        break
                if reason is None:
                    reason = "缺少源文件：%s" % expected
                    units.append(_issue(unit, "Missing", reason))
                else:
                    hint = ""
                    suffix = Path(found_name).suffix.lower()
                    if lang == "cpp" and suffix not in (".cpp", ".cc", ".cxx"):
                        hint = "（C++ 提交必须使用 .cpp 扩展名）"
                    elif lang == "python" and suffix not in (".py", ".pyw"):
                        hint = "（Python 提交必须使用 .py 扩展名）"
                    units.append(_issue(unit, "InvalidFile", reason + hint))

    return units, warnings
