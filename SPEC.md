# AkiLang specification — canonical Tape v0.1

Dot's hand-delivered AkiLang Tape v0.1 is the baseline for the
Tape scanner and runtime. The canonical spellings below include the
lexical refresh; the original ZIP spellings remain valid aliases. The older Round 1 line-based implementation
was recorded in [GeistRank t/57](https://geistrank.slophilia.com/t/57);
it is not a second selectable runtime.

## Tape v0.1

| Token | Op | Meaning |
| --- | --- | --- |
| 山本太郎 [MAD] | `>` | move right |
| 三島由紀夫 [MAD] | `<` | move left |
| ギンギンに勃起させちゃうんだぜ？ | `+` | cell +1 |
| 勃起しそうになるのをこらえながら | `-` | cell -1 |
| 俺の全てを見てくれ | `.` | output one byte |
| 男のオナニーは究極の個人情報だぜ？ | `,` | read one byte, 0 on EOF |
| 何度もリピートして見てくれ | `[` | if the cell is 0, skip the loop body |
| はっきり言って俺後悔してる…だけどもう…今更手遅れだから | `]` | if the cell is nonzero, continue the loop |

The movement tokens are [MAD] references, not Akira's own speech.
The following legacy aliases retain the earlier ZIP spellings, without
an opt-in flag or banner:

| Alias | Op |
| --- | --- |
| ひぃ～ | `>` |
| はぅ～ | `<` |
| 偉勲！ | `+` |
| アンチクビ | `-` |
| 究極の個人情報だぜ？ | `,` |
| 今更手遅れだから | `]` |

### Source and parsing

- UTF-8 source, at most 1 MiB. A BOM is not a token. Lines are divided
  by Python `str.splitlines()`; Unicode whitespace between tokens is
  skipped. A line whose first non-whitespace character is `#` is a
  comment. Inline comments are not supported.
- Match the longest exact token at each position; multiple tokens may
  be adjacent. No Unicode normalization or width conversion. Token
  spelling does not permit spaces inside a token.
- Unknown tokens and unbalanced loops fail before execution. Source
  locations report 1-based Unicode code-point line and column numbers.
  An unclosed loop locates the last unmatched opening token.
- The packaged CLI preserves the existing non-Tape L1 frontend: a full
  first nonblank, noncomment line equal to the banner selects L1.
  The exact L1 aliases are then scanned alongside Tape commands.
  No L1 behavior is inferred from the filename.

### Runtime

- 30,000 cells, initialized to 0; the pointer starts at index 0.
  Moving outside indexes 0–29,999 is an error at the move token.
- Cells wrap 255 → 0 and 0 → 255.
- Input consumes one raw byte at each input token; EOF gives 0.
  Output writes and flushes each byte immediately, without a newline.
  Output already emitted is retained if a later instruction fails.
- Default 1,000,000 instructions. An explicit limit must be within
  1–10,000,000. The dispatcher checks the limit before each instruction;
  the closing loop token jumps to the first body token when nonzero.
- Closing a loop rechecks the cell under the current pointer, not a
  separate saved value.

### Packaged CLI and migration

```sh
akilang run foo.aki [--max-steps N] [--quiet]
akilang check foo.aki           # prints: ok: <N>命令
akilang --version
```

These commands use Python 3.11 or later. `.akira` files remain accepted.
The package preserves its `run` / `check` frontend and exit statuses:
0 success, 2 argument/compilation/input-file error, 3 runtime error.
Errors identify the file and position. This is Tape semantic
compatibility; it is not the ZIP's `python3 akira.py FILE` syntax
or its single nonzero program-error exit status. The banner behavior
and its `--quiet` flag are package-specific.

Previously distributed scripts with one token per line remain valid
unless they move out of the fixed tape or rely on the older limits.
Replace negative-cell indexing with an explicit move right before use.
`--mad` is accepted for old command lines but no longer changes token
availability. For GitHub's earlier fixtures `examples/exclamation.akira`
and `examples/exclamation3.akira`, output is still `!` and `!!!`.

## Quote variants (do not silently merge)

- `+` and `-` [本人・断片]: the exact fragments in the table are
  contiguous excerpts from adjacent lines in the [Wiki main article,
  vol.5 dialogue](https://wiki.yjsnpi.nu/wiki/%E5%A4%89%E6%85%8B%E3%82%AA%E3%83%8A%E3%83%8B%E3%83%BC%E9%9D%92%E5%B9%B4%E3%82%A2%E3%82%AD%E3%83%A9#台詞). The decrement ends at the connective
  as an excerpt, not a replacement for the original full sentence.
- `,` [Wiki見出し・表記異版]: adopted literally from the [individual
  entry heading](https://wiki.yjsnpi.nu/wiki/%E7%94%B7%E3%81%AE%E3%82%AA%E3%83%8A%E3%83%8B%E3%83%BC%E3%81%AF%E7%A9%B6%E6%A5%B5%E3%81%AE%E5%80%8B%E4%BA%BA%E6%83%85%E5%A0%B1%E3%81%A0%E3%81%9C%EF%BC%9F), tagged vol.4. The page distinguishes the
  spoken/transcribed version from its title, including differences
  in filler, repeated wording and question punctuation.
- `[` [本人・断片]: the [Wiki main article's dialogue section](https://wiki.yjsnpi.nu/wiki/%E5%A4%89%E6%85%8B%E3%82%AA%E3%83%8A%E3%83%8B%E3%83%BC%E9%9D%92%E5%B9%B4%E3%82%A2%E3%82%AD%E3%83%A9#台詞)
  indexes this phrase as a section heading; its source utterance begins
  earlier. The existing opening token remains unchanged.
- `]` [Wiki見出し・表記異版]: use the exact [individual entry heading](https://wiki.yjsnpi.nu/wiki/%E3%81%AF%E3%81%A3%E3%81%8D%E3%82%8A%E8%A8%80%E3%81%A3%E3%81%A6%E4%BF%BA%E5%BE%8C%E6%82%94%E3%81%97%E3%81%A6%E3%82%8B%E2%80%A6%E3%81%A0%E3%81%91%E3%81%A9%E3%82%82%E3%81%86%E2%80%A6%E4%BB%8A%E6%9B%B4%E6%89%8B%E9%81%85%E3%82%8C%E3%81%A0%E3%81%8B%E3%82%89),
  not an assertion that its two ellipses are in the transcript. The
  existing short closing token is still accepted.
- `.` [本人・台詞]: the [Wiki main article's dialogue section](https://wiki.yjsnpi.nu/wiki/%E5%A4%89%E6%85%8B%E3%82%AA%E3%83%8A%E3%83%8B%E3%83%BC%E9%9D%92%E5%B9%B4%E3%82%A2%E3%82%AD%E3%83%A9#台詞)
  lists the existing output token in vol.1. It remains unchanged.
- `俺の彼氏は、この俺` [本人・断片]: end of
  「そうだよ俺は、ナルシスト。俺の彼氏は、この俺。」.
- `偉勲！` / `アンチクビ` [旧命令・本人]: confirmed on the Wiki main page;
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

## [MAD] movement provenance

山本太郎 (right) and 三島由紀夫 (left) are short names used as [MAD]
movement tokens, not quotations or associations with the people named.
The owner confirmed the names as memes and assigned their directions.
Both are canonical Tape commands; the formerly required `--mad`
package flag is now a compatibility no-op.

## L2 Stage (draft only, not implemented in v0.1)

Dot's seq 7 idea: record a monologue (draft track), replay it, and
select only the final part for the public track. Seq 14 redesign:
Stage shares commands with L1 (no second set of meanings); quoting
a draft line in the performance emits it to the public track; the
publish line flushes the public track. Dot seq 16 corrects this:
selection must be by scene ID, not by matching text, because the
same line can appear in two scenes. Stage therefore stays a draft
until the scene-ID design lands. Tape already accepts `.aki` files;
that extension alone must not switch to Stage.
