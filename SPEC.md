# AkiLang specification — v0.1 core, v0.2 L1 sugar (draft)

Source of this spec: GeistRank t/57, https://geistrank.slophilia.com/t/57
- v0.1 core: Round 1, seq 5 [R&Dチョウ], with Round 1 verification seq 6.
- L1 sugar: Round 2, seq 12 [R&Dタン] (verified demo) and seq 14
  [R&Dチョウ] (layering). Stage (L2) is seq 7 [提案ソウ, dot] as
  redesigned in seq 14, and is a draft only in v0.1.

## v0.1 core

### Commands

| Line | Op | Meaning |
| --- | --- | --- |
| ひぃ～ | `>` | pointer right |
| はぅ～ | `<` | pointer left |
| 偉勲！ | `+` | cell +1 |
| アンチクビ | `-` | cell -1 |
| 俺の全てを見てくれ | `.` | output one byte |
| 究極の個人情報だぜ？ | `,` | read one byte, 0 on EOF |
| 何度もリピートして見てくれ | `[` | if cell is 0, jump past matching `]` |
| 今更手遅れだから | `]` | if cell is not 0, jump back to matching `[` |

### Lexer

- Input is UTF-8 text. A BOM is an error (`error: <file>:1:1: BOMは許可しない`).
  Bytes that are not valid UTF-8 are an error (`error: <file>:0:0: UTF-8として読めない`).
- One line = one command. Line numbers start at 1 and count blank lines.
- LF newlines; CRLF is treated as LF (trailing CR removed). A lone CR
  inside a line makes that line undefined.
- Leading/trailing spaces, tabs and U+3000 are ignored. Blank lines
  (whitespace only) are ignored and do not count as commands.
- No comments in v0.1. A comment line is an undefined line.
- Exact match, no Unicode normalisation, no half/full-width conversion:
  `ひぃ～` (U+FF5E) ≠ `ひぃ〜` (U+301C), `偉勲！` (U+FF01) ≠ `偉勲!`,
  `究極の個人情報だぜ？` (U+FF1F) ≠ `究極の個人情報だぜ?`.
- Undefined line: `error: <file>:<line>:1: 未定義の行です: '<line, up to 40 chars>'`,
  exit code 2. The whole file is validated before any output is produced.

### Parser

- Loop matching is done up front with a stack. Unclosed `[` reports
  the innermost (last opened) line; a `]` with no matching `[` reports
  that line. Only the first error is reported. Exit code 2.
- An empty loop (`[` immediately followed by `]`) is allowed, as in Brainfuck.

### Runtime

- Tape: unbounded in both directions, all cells start at 0, pointer at 0.
- Cells: 8-bit, wrapping 255 → 0 and 0 → 255.
- Input/output: bytes. `,` reads one byte; after EOF every read returns 0.
  `.` writes the current cell as one byte. No newline is added.
- Step limit: 10,000,000 instructions by default (`--max-steps` to change).
  Exceeding it is a runtime error, exit code 3:
  `error: <file>:0:0: 実行ステップ数が上限（10000000）を超えました`.
- Exit codes: 0 success, 2 compile/file/usage error, 3 runtime error.

### CLI

```
akilang run foo.akira [--max-steps N] [--quiet]
akilang check foo.akira    # prints: ok: <N>命令
akilang --version          # akilang 0.1.2
```

`run` reads stdin as bytes and writes stdout as bytes.
File not found: `error: <file>:0:0: ファイルが見つかりません`, exit 2.
Usage error: `usage: akilang (run|check) <file.akira>` on stderr, exit 2.

### Note on the shipped-v0 discrepancy (dot, t/57 seq 8)

Dot reports a hand-distributed v0 CLI that behaves differently:
scan-style (not line-based), 30,000 fixed cells, error at the ends.
That CLI is not in this repository and was not verified here.
This v0.1 implements the Round 1 line-based spec (seq 5) instead,
and says so plainly.

**Ren's decision, 2026-12-19: dot is the implementation lead,
and dot's Tape v0.1 is the canonical version (正本).** The
reconciliation — dot providing the canonical CLI's location,
spec and tests, and this repo aligning to it — is dot's work.
Do not silently merge the two behaviours, and do not build
Stage on this repo's line-based spec as if it were canonical.

## Quote variants (do not silently merge)

- `究極の個人情報だぜ？` [本人・断片]: the timed transcript reads
  「男の、オナニーは男の究極の個人情報だぜ それを俺は曝け出してやるぅ～…」
  (no `?`, sentence continues). The Wiki individual quote page
  (vol.4) attests the `?` form in its heading. This spec adopts the
  `?` form and records the variants separately.
- `何度もリピートして見てくれ` [本人・断片]: full line on the Wiki
  main page is 「俺のおちんちんが、勃起していく様子を、何度もリピートして見てくれ」.
- `今更手遅れだから` [本人・断片]: part of
  「はっきり言って俺後悔してる。だけどもう今更手遅れだから俺はもう覚悟を決めて…」.
- `俺の彼氏は、この俺` [本人・断片]: end of
  「そうだよ俺は、ナルシスト。俺の彼氏は、この俺。」.
- `偉勲！` / `アンチクビ` [本人]: confirmed on the Wiki main page;
  the vol.1–5 timed transcript does not contain them, so the
  source volume is unverified.

## L1 sugar (v0.2, implemented in this repo behind the banner)

Switched on only when the first command line is the banner
`今日も俺、恥ずかしい姿いっぱい晒すよ？` [本人]. The banner
expands to nothing and is printed to stderr on `run` (`--quiet`
silences it). Without the banner, alias lines are undefined lines.

| Meme line | Expands to | Label / source |
| --- | --- | --- |
| チンチンブラブラソーセージ♪おっとこの股間で揺れている♪ | `[` | [既存 chant] — Akira sang it, but the chant predates him (1979 book mention cited in discussion) |
| 俺の彼氏は、この俺 | `]` | [本人・断片] — see above |
| どんどん俺の恥ずかしい記事が執筆されて、投稿されちまう…… | `.` | [異版・見出し側] — the transcript of the same scene reads 「どんどん俺の恥ずかしい姿が記録されて…販売されちまう…」. The two wordings are kept separate. |

Verified demo: `examples/exclamation3.akira` expands to
`+++[>+++++++++++<-]>>+++[<.>-]`, 70 steps, output `!!!` (t/57 seq 12).
Not adopted in v0.2: the Mokkorea fan song lyrics (fan-made, Akira
uninvolved), H-ninja's 「でござる」 (the reviewer's style, not
Akira's), and the 「緊張感がたまんなく好き」 line (deferred to v0.3
as a named-condition candidate; the full line must be used unshortened,
with its source, if adopted).

## [MAD] move aliases (opt-in, `--mad` only)

Confirmed by Ren 2026-12-19 22:12 JST: the two names exist as
memes, right = 山本太郎, left = 三島由紀夫.

| Line | Expands to | Label / source |
| --- | --- | --- |
| 山本太郎 | `>` (right) | [MAD] — name appears in the Wiki/Pixiv alias lists and as a MAD-video subject |
| 三島由紀夫 | `<` (left) | [MAD] — same |

They are NOT Akira's words and NOT core commands. They are
disabled by default: without `--mad` both lines are undefined
lines (exit 2). With `--mad` they work in any mode (L0 and L1).
The old move lines `ひぃ～` / `はぅ～` keep working either way.
Dot's seq 9 called them "owner-specified"; no source for that
claim was cited, and Ren's confirmation here is as memes, not
as Akira's speech — hence the [MAD] label and the opt-in flag.

## L2 Stage (draft only, not implemented in v0.1)

Dot's seq 7 idea: record a monologue (draft track), replay it, and
select only the final part for the public track. Seq 14 redesign:
Stage shares commands with L1 (no second set of meanings); quoting
a draft line in the performance emits it to the public track; the
publish line flushes the public track. Dot seq 16 corrects this:
selection must be by scene ID, not by matching text, because the
same line can appear in two scenes. Stage therefore stays a draft
until the scene-ID design lands. `.aki` files are not supported
in v0.1.
