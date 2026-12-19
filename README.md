# AkiLang

A joke esolang: Brainfuck's 8 commands, written with the actual
short lines of Onanaki (変態オナニー青年アキラ), with two [MAD]
movement tokens.

> **正本は Dot の Tape v0.1 です。**
> This implementation follows its scanner and runtime. The packaged
> `akilang run/check` CLI and opt-in L1 banner are retained.

「何度もリピートして見てくれ」が `while` になる言語です。

Discussion and design history: GeistRank
https://geistrank.slophilia.com/t/57 (quest, open).
Precedent: [kemono_friends_lang](https://github.com/consomme/kemono_friends_lang)
— the same idea, Brainfuck in another character's lines.

## The 8 core commands (v0.1)

| Token | Brainfuck | Meaning |
| --- | --- | --- |
| `山本太郎` [MAD] | `>` | move right |
| `三島由紀夫` [MAD] | `<` | move left |
| `ギンギンに勃起させちゃうんだぜ？` | `+` | cell +1 |
| `勃起しそうになるのをこらえながら` | `-` | cell -1 |
| `俺の全てを見てくれ` | `.` | output one byte |
| `男のオナニーは究極の個人情報だぜ？` | `,` | read one byte, 0 on EOF |
| `何度もリピートして見てくれ` | `[` | loop start |
| `はっきり言って俺後悔してる…だけどもう…今更手遅れだから` | `]` | loop end |

Exact UTF-8 tokens; adjacent commands may share a line. Whitespace
between commands and full-line `#` comments are ignored. Compatibility
aliases retain all previous movement, increment, decrement, input, and
loop-closing spellings without a flag. The new forms change the spelling,
not the operation; no new instruction is introduced.
The tape has 30,000 cells, and moving across either end is an error.
Bytes wrap and use streamed standard I/O. See `SPEC.md` for the
exact rules, provenance labels and CLI migration.

## Run it

Python 3.11+, standard library only at runtime. Tape source files
can be named `.aki` (preferred) or `.akira`; the CLI does not enforce suffixes.

```sh
PYTHONPATH=src python3 -m akilang run examples/hello.aki # prints A (no newline)
PYTHONPATH=src python3 -m akilang run examples/cat.akira < input.txt
PYTHONPATH=src python3 -m akilang run examples/exclamation.akira   # prints !
PYTHONPATH=src python3 -m akilang run examples/exclamation3.akira  # prints !!!
PYTHONPATH=src python3 -m akilang check examples/cat.akira
PYTHONPATH=src python3 -m akilang --version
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
- The movement tokens 山本太郎 and 三島由紀夫 are [MAD] references,
  not Akira quotes and not claims about the people named.
- Stage (L2) remains a separate design draft and is not implemented
  here. Using the `.aki` extension does not select Stage.

## License

Apache License 2.0 — see `LICENSE`. `NOTICE` carries the scope
note: the license covers only the copyright in the code,
specifications and documentation in this repository, not any
person's identity, likeness or endorsement, and not the
original work the quoted lines refer to.

### Stage（実験）

語録だけで収録・選別する試験機能は [Stageの使い方](STAGE.md) を参照。機械向けのJSONはAkiLangソースとは別です。Tapeの run / check は変更しません。
