"""Resolve loop jumps before executing any input or output."""
from .errors import AkiraError


def compile_ops(tokens, filename):
    code = []
    jumps = {}
    stack = []
    for op, line, col in tokens:
        idx = len(code)
        code.append((op, line, col))
        if op == "[":
            stack.append((idx, line, col))
        elif op == "]":
            if not stack:
                raise AkiraError(filename, line, col, "対応するループ開始がありません")
            start, _, _ = stack.pop()
            jumps[start] = idx
            jumps[idx] = start
    if stack:
        _, line, col = stack[-1]
        raise AkiraError(filename, line, col, "ループが閉じていません")
    return code, jumps
