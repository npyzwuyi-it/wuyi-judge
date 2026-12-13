"""环境探测：C++ 编译器与 Python 解释器（版本、路径、匹配情况）。"""
from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .config import JudgeConfig
from .util import decode_bytes, now_iso, parse_version, version_str

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

PROBE_CODE = "import sys; print(tuple(sys.version_info[:3])); print(sys.executable)"


@dataclass
class CandidateProbe:
    spec: str
    argv: List[str]
    found: bool = False
    version: Optional[str] = None
    version_tuple: Optional[tuple] = None
    executable: Optional[str] = None
    error: str = ""

    def to_dict(self) -> dict:
        return {
            "spec": self.spec,
            "argv": self.argv,
            "found": self.found,
            "version": self.version,
            "executable": self.executable,
            "error": self.error,
        }


@dataclass
class PythonEnv:
    available: bool = False
    target_version: str = "3.7"
    target_tuple: tuple = (3, 7)
    actual_version: Optional[str] = None
    actual_tuple: Optional[tuple] = None
    executable: Optional[str] = None
    selected_spec: Optional[str] = None
    selected_argv: List[str] = field(default_factory=list)
    manual_override: bool = False
    exact_match: bool = False
    version_mismatch: bool = False
    fallback: bool = False
    require_exact_version: bool = False
    allow_version_mismatch: bool = True
    syntax_check: bool = True
    candidates: List[CandidateProbe] = field(default_factory=list)
    risk_notes: List[str] = field(default_factory=list)
    error: str = ""


@dataclass
class CppEnv:
    available: bool = False
    command: str = "g++"
    argv: List[str] = field(default_factory=lambda: ["g++"])
    path: Optional[str] = None
    version: Optional[str] = None
    std: str = "c++14"
    flags: List[str] = field(default_factory=lambda: ["-O2"])
    error: str = ""


@dataclass
class Environment:
    cpp: CppEnv
    python: PythonEnv
    host: Dict[str, str] = field(default_factory=dict)


def _run_probe(argv: List[str], timeout: float = 10.0) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        argv,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        creationflags=CREATE_NO_WINDOW,
        env=env,
    )


def _split_command(text: str) -> List[str]:
    # 支持带空格的解释器/编译器绝对路径（整串即为可执行文件）
    candidate = text.strip().strip("\"'")
    if candidate and os.path.isfile(candidate):
        return [candidate]
    try:
        parts = shlex.split(text, posix=(os.name != "nt"))
    except ValueError:
        parts = text.split()
    return [p.strip("\"'") for p in parts if p.strip("\"'")]


def probe_python_candidate(spec: str) -> CandidateProbe:
    argv = _split_command(spec)
    probe = CandidateProbe(spec=spec, argv=argv)
    if not argv:
        probe.error = "候选命令为空"
        return probe
    try:
        proc = _run_probe(argv + ["-c", PROBE_CODE], timeout=10)
    except FileNotFoundError:
        probe.error = "命令不存在"
        return probe
    except subprocess.TimeoutExpired:
        probe.error = "探测超时"
        return probe
    except OSError as exc:
        probe.error = "启动失败: %s" % exc
        return probe

    out = decode_bytes(proc.stdout)
    err = decode_bytes(proc.stderr)
    if proc.returncode == 0:
        lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
        if lines:
            m = re.search(r"\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)", lines[0])
            if m:
                probe.version_tuple = tuple(int(x) for x in m.groups())
                probe.version = version_str(probe.version_tuple)
        if len(lines) >= 2:
            probe.executable = lines[1]
        if probe.version_tuple is None:
            probe.error = "无法解析版本输出: %s" % out.strip()[:200]
            return probe
        probe.found = True
        if not probe.executable:
            probe.executable = shutil.which(argv[0])
        return probe

    # 有些平台 py 启动器对 -c 的报错信息较隐晦，再尝试 --version
    try:
        proc2 = _run_probe(argv + ["--version"], timeout=10)
        text = decode_bytes(proc2.stdout) + decode_bytes(proc2.stderr)
        ver = parse_version(text)
        if proc2.returncode == 0 and ver:
            probe.version_tuple = ver
            probe.version = version_str(ver)
            probe.found = True
            probe.executable = shutil.which(argv[0])
            return probe
    except Exception:
        pass
    probe.error = (err or out).strip()[:300] or ("退出码 %d" % proc.returncode)
    return probe


def _select_python(cfg: JudgeConfig, manual: Optional[str]) -> PythonEnv:
    py_cfg = cfg.python
    env = PythonEnv(
        target_version=py_cfg.target_version,
        target_tuple=py_cfg.target_tuple,
        require_exact_version=py_cfg.require_exact_version,
        allow_version_mismatch=py_cfg.allow_version_mismatch,
        syntax_check=py_cfg.syntax_check,
    )

    manual_spec = manual or py_cfg.executable
    probes: List[CandidateProbe] = []
    if manual_spec:
        env.manual_override = True
        probes.append(probe_python_candidate(manual_spec))
        # 仍记录自动候选的探测结果，便于报告中对照（不参与选择）
        for spec in py_cfg.candidates:
            if spec.strip() == manual_spec.strip():
                continue
            probes.append(probe_python_candidate(spec))
    else:
        for spec in py_cfg.candidates:
            probes.append(probe_python_candidate(spec))
    env.candidates = probes

    found = [p for p in probes if p.found and p.version_tuple]
    selected: Optional[CandidateProbe] = None

    if manual_spec:
        cand = probes[0]
        if cand.found:
            selected = cand
        else:
            env.error = "手动指定的 Python 解释器不可用：%s（%s）" % (manual_spec, cand.error)
    else:
        targets = [p for p in found if p.version_tuple[:2] == py_cfg.target_tuple]
        if targets:
            targets.sort(key=lambda p: (-p.version_tuple[2], probes.index(p)))
            selected = targets[0]
        elif py_cfg.require_exact_version:
            env.error = ("未找到与目标版本 %s 精确匹配的 Python 解释器，"
                         "且 require_exact_version=true，已拒绝评测 Python 题" % py_cfg.target_version)
        elif py_cfg.allow_version_mismatch:
            candidates3 = [p for p in found if p.version_tuple[0] == 3]
            if candidates3:
                candidates3.sort(key=lambda p: (-p.version_tuple[1], -p.version_tuple[2], probes.index(p)))
                selected = candidates3[0]
                env.fallback = True
            else:
                env.error = "未找到 Python 3.x 解释器，已拒绝评测 Python 题"
        else:
            env.error = ("未找到与目标版本 %s 匹配的 Python 解释器，"
                         "且未允许版本回退（allow_version_mismatch=false）" % py_cfg.target_version)

    if selected:
        env.available = True
        env.actual_tuple = selected.version_tuple
        env.actual_version = selected.version
        env.executable = selected.executable
        env.selected_spec = selected.spec
        env.selected_argv = list(selected.argv)
        env.exact_match = selected.version_tuple[:2] == py_cfg.target_tuple
        env.version_mismatch = not env.exact_match
        env.fallback = env.version_mismatch and not env.manual_override
    else:
        if not env.error:
            env.error = "未找到可用的 Python 解释器"

    env.risk_notes = _python_risk_notes(env)
    return env


def _python_risk_notes(env: PythonEnv) -> List[str]:
    notes: List[str] = []
    if not env.available:
        notes.append("未找到可用 Python 解释器：Python 题将记 NoInterpreter，C++ 题不受影响。"
                     "建议安装 Python 3.7 并加入 PATH，或用 --python 指定解释器路径。")
        return notes
    actual = env.actual_tuple
    if env.version_mismatch:
        notes.append("版本不匹配：目标 %s，实际 %s；已按配置使用实际解释器判定，不做兼容转换。"
                     % (env.target_version, env.actual_version))
    if actual < (3, 8):
        notes.append("实际解释器 < 3.8：不支持海象运算符 :=、f-string 调试语法 f\"{x=}\"。")
    if actual < (3, 9):
        notes.append("实际解释器 < 3.9：不支持内置泛型注解 list[int] / dict[str, int]。")
    if actual < (3, 10):
        notes.append("实际解释器 < 3.10：不支持 match 语句。")
    if actual[:2] > env.target_tuple[:2]:
        notes.append("实际解释器高于目标 %s：若比赛环境为 %s，使用新语法（如 3.8+ 的海象运算符）"
                     "的提交在其他机器上可能失败；本机按实际解释器结果判定。"
                     % (env.target_version, env.target_version))
    return notes


def detect_environment(cfg: JudgeConfig, python_override: Optional[str] = None) -> Environment:
    cpp_cfg = cfg.cpp
    argv = _split_command(cpp_cfg.compiler) or ["g++"]
    cpp = CppEnv(command=cpp_cfg.compiler, argv=argv, std=cpp_cfg.std, flags=list(cpp_cfg.flags))
    try:
        proc = _run_probe(argv + ["--version"])
        text = decode_bytes(proc.stdout) + decode_bytes(proc.stderr)
        if proc.returncode == 0:
            cpp.available = True
            ver = parse_version(text)
            cpp.version = version_str(ver) if ver else text.splitlines()[0].strip()
            cpp.path = shutil.which(argv[0]) or argv[0]
        else:
            cpp.error = text.strip()[:300] or ("退出码 %d" % proc.returncode)
    except FileNotFoundError:
        cpp.error = "未找到编译器命令: %s" % " ".join(argv)
    except subprocess.TimeoutExpired:
        cpp.error = "编译器探测超时"
    except OSError as exc:
        cpp.error = "编译器探测失败: %s" % exc
    if not cpp.available and not cpp.error:
        cpp.error = "编译器不可用"

    py = _select_python(cfg, python_override)
    host = {
        "platform": sys.platform,
        "os_name": os.name,
        "machine": os.environ.get("PROCESSOR_ARCHITECTURE", ""),
        "python_running": sys.executable,
        "python_running_version": version_str(sys.version_info[:3]),
    }
    return Environment(cpp=cpp, python=py, host=host)


def env_to_dict(env: Environment, cfg: JudgeConfig, paths: Dict[str, str],
                checks: Optional[Dict[str, object]] = None) -> dict:
    return {
        "generated_at": now_iso(),
        "host": env.host,
        "cpp": {
            "available": env.cpp.available,
            "command": env.cpp.command,
            "path": env.cpp.path,
            "version": env.cpp.version,
            "std": env.cpp.std,
            "flags": env.cpp.flags,
            "error": env.cpp.error,
        },
        "python": {
            "available": env.python.available,
            "target_version": env.python.target_version,
            "actual_version": env.python.actual_version,
            "executable": env.python.executable,
            "selected_candidate": env.python.selected_spec,
            "manual_override": env.python.manual_override,
            "exact_match": env.python.exact_match,
            "version_mismatch": env.python.version_mismatch,
            "fallback": env.python.fallback,
            "require_exact_version": env.python.require_exact_version,
            "allow_version_mismatch": env.python.allow_version_mismatch,
            "syntax_check": env.python.syntax_check,
            "candidates": [c.to_dict() for c in env.python.candidates],
            "risk_notes": env.python.risk_notes,
            "error": env.python.error,
        },
        "paths": paths,
        "checks": checks or {},
    }
