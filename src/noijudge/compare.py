"""输出比较：默认忽略行末空格与文末空行，支持严格比较。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List

from .util import decode_bytes


@dataclass
class CompareResult:
    ok: bool
    message: str = ""

    def to_dict(self) -> dict:
        return {"result": "AC" if self.ok else "WA", "message": self.message}


def _normalize(data: bytes) -> List[bytes]:
    lines = data.split(b"\n")
    norm = [line.rstrip(b" \t\r") for line in lines]
    while norm and norm[-1] == b"":
        norm.pop()
    return norm


def _snippet(line: bytes, limit: int = 60) -> str:
    text = decode_bytes(line)
    if len(text) > limit:
        text = text[:limit] + "..."
    return text.replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t")


def _diff_message(expected: List[bytes], actual: List[bytes]) -> str:
    total = max(len(expected), len(actual))
    for idx in range(total):
        exp = expected[idx] if idx < len(expected) else None
        act = actual[idx] if idx < len(actual) else None
        if exp != act:
            if exp is None:
                return "第 %d 行：期望已无输出，实际为 %r" % (idx + 1, _snippet(act or b""))
            if act is None:
                return "第 %d 行：期望 %r，实际输出已结束" % (idx + 1, _snippet(exp))
            return "第 %d 行不同：期望 %r，实际 %r" % (idx + 1, _snippet(exp), _snippet(act))
    return "输出不同"


def compare_output(actual: bytes, expected: bytes, checker: str,
                   max_bytes: int = 16 * 1024 * 1024) -> CompareResult:
    if len(actual) > max_bytes or len(expected) > max_bytes:
        return CompareResult(False, "输出过大，超过比较上限 %d 字节" % max_bytes)
    if checker == "strict":
        if actual == expected:
            return CompareResult(True, "")
        return CompareResult(False, _diff_message(expected.split(b"\n"), actual.split(b"\n")))

    exp_lines = _normalize(expected)
    act_lines = _normalize(actual)
    if exp_lines == act_lines:
        return CompareResult(True, "")
    if not act_lines and exp_lines:
        return CompareResult(False, "输出为空（或仅含空白），期望 %d 行" % len(exp_lines))
    return CompareResult(False, _diff_message(exp_lines, act_lines))
