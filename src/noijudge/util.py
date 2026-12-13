"""通用工具：状态常量、路径、文本处理。"""
from __future__ import annotations

import hashlib
import re
import shutil
import time
from pathlib import Path
from typing import Iterable, List, Optional

ALL_STATUSES = [
    "AC", "WA", "TLE", "MLE", "RE", "CE", "OLE",
    "Missing", "InvalidFile", "NoInterpreter", "Skipped",
]

# 题目状态严重程度：CE > Missing/InvalidFile/NoInterpreter > TLE/MLE/RE/OLE > WA > AC
STATUS_RANK = {
    "AC": 0,
    "WA": 1,
    "OLE": 2,
    "RE": 3,
    "MLE": 4,
    "TLE": 5,
    "InvalidFile": 6,
    "Missing": 6,
    "NoInterpreter": 6,
    "CE": 7,
    "Skipped": -1,
}

# 同等级内的稳定次序（用于汇总时消除不确定性）
STATUS_TIE = {
    "AC": 0,
    "WA": 1,
    "OLE": 2,
    "RE": 3,
    "MLE": 4,
    "TLE": 5,
    "InvalidFile": 6,
    "Missing": 7,
    "NoInterpreter": 8,
    "CE": 9,
    "Skipped": -1,
}


class ConfigError(Exception):
    """配置/数据校验错误，携带全部错误信息。"""

    def __init__(self, errors):
        if isinstance(errors, str):
            errors = [errors]
        self.errors = list(errors)
        super().__init__("; ".join(self.errors))


def now_iso() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def ensure_dir(path) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def fmt_score(value: float) -> str:
    """分数输出：整数不带小数点。"""
    try:
        f = float(value)
    except (TypeError, ValueError):
        return str(value)
    if abs(f - round(f)) < 1e-9:
        return str(int(round(f)))
    return ("%g" % f)


def aggregate_status(statuses: Iterable[str]) -> str:
    relevant = [s for s in statuses if s != "Skipped"]
    if not relevant:
        return "Skipped"
    return max(relevant, key=lambda s: (STATUS_RANK.get(s, 1), STATUS_TIE.get(s, 1)))


def truncate_text(text: str, limit: int, marker: str = "\n...[已截断]") -> str:
    if text is None:
        return ""
    if limit <= 0 or len(text) <= limit:
        return text
    return text[:limit] + marker


def decode_bytes(data: bytes) -> str:
    for enc in ("utf-8", "gbk", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def read_text(path, limit: Optional[int] = None) -> str:
    data = Path(path).read_bytes()
    if limit is not None:
        data = data[:limit]
    return decode_bytes(data)


def safe_name(text: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", str(text)).strip("._")
    return cleaned or "x"


def unit_key(*parts: str) -> str:
    """生成稳定且唯一的目录/文件名，避免不同准考证号清洗后冲突。"""
    joined = "__".join(str(p) for p in parts)
    digest = hashlib.sha1(joined.encode("utf-8")).hexdigest()[:8]
    return "%s__%s" % ("__".join(safe_name(p) for p in parts), digest)


def free_space_mb(path) -> float:
    p = Path(path)
    while not p.exists() and p.parent != p:
        p = p.parent
    try:
        usage = shutil.disk_usage(str(p))
        return usage.free / (1024.0 * 1024.0)
    except OSError:
        return -1.0


def parse_version(text: str) -> Optional[tuple]:
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text or "")
    if not m:
        return None
    return tuple(int(x) if x is not None else 0 for x in m.groups())


def version_str(tup) -> str:
    return ".".join(str(x) for x in tup)


def split_csv(values: Optional[List[str]]) -> List[str]:
    out: List[str] = []
    for v in values or []:
        for part in str(v).split(","):
            part = part.strip()
            if part:
                out.append(part)
    return out
