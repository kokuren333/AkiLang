"""Loop matching for AkiraLang: stack-based, done before execution."""

from .errors import AkiraError


def build_jumps(ops, filename):
    """Return {open_index: close_index, close_index: open_index}.

    Reports only the first error found.
    """
    jumps = {}
    stack = []
    for idx, (op, lineno) in enumerate(ops):
        if op == "[":
            stack.append((idx, lineno))
        elif op == "]":
            if not stack:
                raise AkiraError(filename, lineno, 1, "対応するループ開始がありません")
            open_idx, _ = stack.pop()
            jumps[open_idx] = idx
            jumps[idx] = open_idx
    if stack:
        # Innermost unclosed loop: the last one opened.
        _, lineno = stack[-1]
        raise AkiraError(
            filename,
            lineno,
            1,
            "ループが閉じられていません（対応する「今更手遅れだから」がありません）",
        )
    return jumps
