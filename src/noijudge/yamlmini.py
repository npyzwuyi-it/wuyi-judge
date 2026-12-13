"""极简 YAML 子集解析器（PyYAML 不可用时的回退方案）。

支持：缩进映射/列表、行内列表、引号字符串、布尔/整数/浮点/null、注释。
足以解析测评机配置文件；不支持锚点、多文档、块标量等高级特性。
"""
from __future__ import annotations

import json
from typing import Any, List, Tuple


class YamlError(Exception):
    pass


def _strip_comment(line: str) -> str:
    out = []
    quote = None
    escape = False
    i = 0
    while i < len(line):
        ch = line[i]
        if quote:
            out.append(ch)
            if escape:
                escape = False
            elif ch == "\\" and quote == '"':
                escape = True
            elif ch == quote:
                quote = None
        else:
            if ch in "\"'":
                quote = ch
                out.append(ch)
            elif ch == "#" and (not out or out[-1] in " \t"):
                break
            else:
                out.append(ch)
        i += 1
    return "".join(out)


def _find_mapping_colon(text: str) -> int:
    """返回把 text 解释为 "key: value" 时冒号的位置，找不到返回 -1。"""
    quote = None
    escape = False
    depth = 0
    for i, ch in enumerate(text):
        if quote:
            if escape:
                escape = False
            elif ch == "\\" and quote == '"':
                escape = True
            elif ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        elif ch == ":" and depth == 0:
            nxt = text[i + 1] if i + 1 < len(text) else ""
            if nxt == "" or nxt in " \t":
                return i
    return -1


def _split_inline(text: str) -> List[str]:
    parts = []
    buf = []
    quote = None
    escape = False
    depth = 0
    for ch in text:
        if quote:
            buf.append(ch)
            if escape:
                escape = False
            elif ch == "\\" and quote == '"':
                escape = True
            elif ch == quote:
                quote = None
            continue
        if ch in "\"'":
            quote = ch
            buf.append(ch)
        elif ch in "[{":
            depth += 1
            buf.append(ch)
        elif ch in "]}":
            depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _parse_scalar(text: str) -> Any:
    text = text.strip()
    if text == "":
        return None
    if (text.startswith('"') and text.endswith('"') and len(text) >= 2):
        try:
            return json.loads(text)
        except Exception:
            return text[1:-1]
    if text.startswith("'") and text.endswith("'") and len(text) >= 2:
        return text[1:-1].replace("''", "'")
    low = text.lower()
    if low in ("true", "yes", "on"):
        return True
    if low in ("false", "no", "off"):
        return False
    if low in ("null", "~"):
        return None
    if text.startswith("[") and text.endswith("]"):
        inner = text[1:-1].strip()
        if not inner:
            return []
        return [_parse_scalar(p) for p in _split_inline(inner)]
    if text.startswith("{") and text.endswith("}"):
        inner = text[1:-1].strip()
        result = {}
        if inner:
            for part in _split_inline(inner):
                idx = _find_mapping_colon(part)
                if idx < 0:
                    raise YamlError("无法解析行内映射: %s" % part)
                key = _parse_scalar(part[:idx].strip())
                result[str(key)] = _parse_scalar(part[idx + 1:].strip())
        return result
    if text[:1].isdigit() or (text[:1] in "+-" and text[1:2].isdigit()):
        try:
            if any(c in text for c in ".eE") and not text.lower().startswith("0x"):
                return float(text)
            return int(text)
        except ValueError:
            return text
    return text


class _Parser:
    def __init__(self, items: List[Tuple[int, str, int]]):
        self.items = items

    def parse(self) -> Any:
        if not self.items:
            return None
        value, idx = self._block(0, self.items[0][0])
        if idx != len(self.items):
            line = self.items[idx][2]
            raise YamlError("第 %d 行缩进无法解析" % line)
        return value

    def _block(self, idx: int, indent: int):
        if idx >= len(self.items):
            return None, idx
        content = self.items[idx][1]
        if content.startswith("-") and (content == "-" or content[1] == " "):
            return self._list(idx, indent)
        return self._map(idx, indent)

    def _list(self, idx: int, indent: int):
        result = []
        while idx < len(self.items):
            ind, content, lineno = self.items[idx]
            if ind < indent:
                break
            if ind > indent:
                raise YamlError("第 %d 行缩进异常" % lineno)
            if not (content.startswith("-") and (content == "-" or content[1] == " ")):
                break
            rest = content[1:].lstrip()
            if rest == "":
                idx += 1
                if idx < len(self.items) and self.items[idx][0] > indent:
                    value, idx = self._block(idx, self.items[idx][0])
                else:
                    value = None
                result.append(value)
                continue
            item_indent = indent + 2
            synthetic = (item_indent, rest, lineno)
            idx += 1
            following = []
            while idx < len(self.items) and self.items[idx][0] > indent:
                following.append(self.items[idx])
                idx += 1
            sub = _Parser([synthetic] + following)
            value, consumed = sub._block(0, item_indent)
            if consumed != len(sub.items):
                raise YamlError("第 %d 行列表项无法解析" % lineno)
            result.append(value)
        return result, idx

    def _map(self, idx: int, indent: int):
        result = {}
        while idx < len(self.items):
            ind, content, lineno = self.items[idx]
            if ind < indent:
                break
            if ind > indent:
                raise YamlError("第 %d 行缩进异常" % lineno)
            if content.startswith("-") and (content == "-" or content[1] == " "):
                break
            colon = _find_mapping_colon(content)
            if colon < 0:
                raise YamlError("第 %d 行缺少键值冒号: %s" % (lineno, content))
            key = _parse_scalar(content[:colon].strip())
            if not isinstance(key, (str, int, float)):
                raise YamlError("第 %d 行键名非法" % lineno)
            key = str(key)
            rest = content[colon + 1:].strip()
            if rest:
                result[key] = _parse_scalar(rest)
                idx += 1
            else:
                idx += 1
                if idx < len(self.items) and self.items[idx][0] > indent:
                    value, idx = self._block(idx, self.items[idx][0])
                    result[key] = value
                else:
                    result[key] = None
        return result, idx


def loads(text: str) -> Any:
    items = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = _strip_comment(raw.expandtabs(4)).rstrip()
        if not line.strip():
            continue
        stripped = line.strip()
        if stripped in ("---", "..."):
            continue
        indent = len(line) - len(line.lstrip(" "))
        items.append((indent, stripped, lineno))
    return _Parser(items).parse()
