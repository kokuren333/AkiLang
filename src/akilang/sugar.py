"""Exact Tape tokens and opt-in L1 compatibility tokens."""

from .errors import AkiraError

BANNER = "今日も俺、恥ずかしい姿いっぱい晒すよ？"

CORE = {
    "山本太郎": ">",
    "三島由紀夫": "<",
    "偉勲！": "+",
    "アンチクビ": "-",
    "俺の全てを見てくれ": ".",
    "究極の個人情報だぜ？": ",",
    "何度もリピートして見てくれ": "[",
    "今更手遅れだから": "]",
}

ALIASES = {
    "チンチンブラブラソーセージ♪おっとこの股間で揺れている♪": "[",
    "俺の彼氏は、この俺": "]",
    "どんどん俺の恥ずかしい記事が執筆されて、投稿されちまう……": ".",
}

# Legacy v0 move tokens, recognized without a flag.
LEGACY_ALIASES = {"ひぃ～": ">", "はぅ～": "<"}


def tokenize(lines, filename):
    """Return an iterator of (op, line, column), and the L1 banner flag."""
    sugar = bool(lines and lines[0][0].strip() == BANNER)
    tokens = {**CORE, **LEGACY_ALIASES}
    if sugar:
        tokens.update(ALIASES)
    candidates = {}
    for token, op in sorted(tokens.items(), key=lambda item: -len(item[0])):
        candidates.setdefault(token[0], []).append((token, op))

    def scan():
        for raw, line in (lines[1:] if sugar else lines):
            i = 0
            while i < len(raw):
                if raw[i].isspace():
                    i += 1
                    continue
                for token, op in candidates.get(raw[i], ()):
                    if raw.startswith(token, i):
                        yield op, line, i + 1
                        i += len(token)
                        break
                else:
                    raise AkiraError(filename, line, i + 1,
                                     f"未定義の命令です: {raw[i:i + 15]!r}")

    return scan(), sugar
