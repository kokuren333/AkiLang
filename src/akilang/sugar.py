"""Command resolution: L0 core (v0.1) and the optional L1 alias layer (v0.2 draft).

L0 core lines (exact match, code points pinned):
  ひぃ～ (～ U+FF5E) = >, はぅ～ = <, 偉勲！ (！ U+FF01) = +,
  アンチクビ = -, 俺の全てを見てくれ = .,
  究極の個人情報だぜ？ (？ U+FF1F) = ,,
  何度もリピートして見てくれ = [, 今更手遅れだから = ]

L1 is switched on ONLY by the banner line as the first command line:
  今日も俺、恥ずかしい姿いっぱい晒すよ？  -> no-op (enables L1)
L1 aliases (from the verified Round 2 demo, GeistRank t/57 seq 12):
  チンチンブラブラソーセージ♪おっとこの股間で揺れている♪ -> [  [既存 chant]
  俺の彼氏は、この俺 -> ]  [本人・断片]
  どんどん俺の恥ずかしい記事が執筆されて、投稿されちまう…… -> .  [異版・見出し側]
Without the banner, an alias line is an undefined line (error).
The 山本太郎 / 三島由紀夫 names from t/57 seq 9 are NOT in this
table: their "owner-specified" claim has no source and Ren has not
confirmed them. See SPEC.md.
"""

from .errors import AkiraError

BANNER = "今日も俺、恥ずかしい姿いっぱい晒すよ？"

CORE = {
    "ひぃ～": ">",
    "はぅ～": "<",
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

# [MAD] aliases, opt-in only via --mad (see SPEC.md).
# Confirmed by Ren 2026-12-19 22:12 JST as memes, right = Yamamoto,
# left = Mishima. They are NOT Akira's words: the names appear in the
# Wiki/Pixiv alias lists and as MAD-video subjects.
MAD_ALIASES = {
    "山本太郎": ">",
    "三島由紀夫": "<",
}


def resolve(lines, filename, mad=False):
    """Map [(line, line_no)] to [(op, line_no)] plus a sugar flag.

    The banner line itself expands to nothing. Returns (ops, sugar).
    """
    if not lines:
        return [], False
    sugar = lines[0][0] == BANNER
    ops = []
    for line, lineno in lines:
        if line == BANNER:
            if lineno == lines[0][1] and sugar:
                continue  # banner: enables L1, expands to nothing
            raise AkiraError(filename, lineno, 1, f"未定義の行です: '{line[:40]}'")
        op = CORE.get(line)
        if op is None and sugar:
            op = ALIASES.get(line)
        if op is None and mad:
            op = MAD_ALIASES.get(line)
        if op is None:
            raise AkiraError(filename, lineno, 1, f"未定義の行です: '{line[:40]}'")
        ops.append((op, lineno))
    return ops, sugar
