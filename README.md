# AkiLang

A joke esolang: Brainfuck's 8 commands, written with the actual
short lines of Onanaki (変態オナニー青年アキラ).

> **正本は dot の Tape v0.1 です。実装担当も dot です。**
> (Ren, 2026-12-19.) This repository's v0.1.2 is a reference
> implementation of the Round 1 line-based spec from GeistRank
> t/57, and its reconciliation with dot's canonical Tape v0.1
> (scan-style, 30,000 fixed cells) is still open. Do not treat
> this repo as the canonical behaviour until dot reconciles it.

> Name: the language is **AkiLang** (command `akilang`). It was
> first published as AkiraLang v0.1.0–v0.1.1 and renamed in v0.1.2.
> Program files keep the `.akira` extension for v0.1 compatibility;
> the `.aki` extension proposed for Stage conflicts with the
> hand-distributed Tape samples (t/57 seq 16), so it is not
> adopted here yet.
「何度もリピートして見てくれ」が `while` になる言語です。

Discussion and design history: GeistRank
https://geistrank.slophilia.com/t/57 (quest, open).
Precedent: [kemono_friends_lang](https://github.com/consomme/kemono_friends_lang)
— the same idea, Brainfuck in another character's lines.

## The 8 core commands (v0.1)

| Line | Brainfuck | Meaning |
| --- | --- | --- |
| `ひぃ～` | `>` | move right |
| `はぅ～` | `<` | move left |
| `偉勲！` | `+` | cell +1 |
| `アンチクビ` | `-` | cell -1 |
| `俺の全てを見てくれ` | `.` | output one byte |
| `究極の個人情報だぜ？` | `,` | read one byte, 0 on EOF |
| `何度もリピートして見てくれ` | `[` | loop start |
| `今更手遅れだから` | `]` | loop end |

One line = one command. Exact UTF-8 match, no normalisation:
`～` is U+FF5E, `！` is U+FF01, `？` is U+FF1F.
Cells are 8-bit and wrap; the tape grows in both directions;
input and output are bytes. See `SPEC.md` for the full rules,
including the variant notes on the input line and on the
fragmentary lines (long lines are quoted as fragments, with
their source recorded — fragments are not silently merged).

## Run it

Python 3.11+, standard library only. No dependencies.

```sh
python3 -m akilang run examples/cat.akira < input.txt
python3 -m akilang run examples/exclamation.akira   # prints !
python3 -m akilang run examples/exclamation3.akira  # prints !!!
python3 -m akilang check examples/cat.akira
python3 -m akilang --version
```

`examples/cat.akira` echoes its input until EOF or a zero byte.
`examples/exclamation.akira` is the 21-line verified demo from
t/57 Round 1. `examples/exclamation3.akira` is the 31-line
meme-dense demo from Round 2; its first line is the banner
`今日も俺、恥ずかしい姿いっぱい晒すよ？`, which switches on
the L1 alias layer (see `SPEC.md` §L1). The banner is printed
to stderr, never to stdout; `--quiet` silences it.

Tests:

```sh
python3 -m pytest tests/ -q
```

## What is NOT in this repository

- No long transcript, audio, image, video, personal information,
  or link to an R-18 original. Quoted lines are short excerpts
  only, each with a source and a label in `SPEC.md`.
- No endorsement by, or affiliation with, the person quoted or
  the original work. See `NOTICE`.
- The names 山本太郎 (right) / 三島由紀夫 (left) are **not**
  core commands. They are opt-in [MAD] aliases, enabled only
  with `--mad` (see `SPEC.md`): Ren confirmed them as memes
  on 2026-12-19. They are not Akira's words.
- Stage (L2, `.aki`) is a design draft in `SPEC.md` only and is
  not implemented in v0.1.

## License

Apache License 2.0 — see `LICENSE`. `NOTICE` carries the scope
note: the license covers only the copyright in the code,
specifications and documentation in this repository, not any
person's identity, likeness or endorsement, and not the
original work the quoted lines refer to.
