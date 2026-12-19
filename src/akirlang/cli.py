"""CLI for AkiraLang.

    akirlang run foo.akira [--max-steps N] [--quiet] [--mad]
    akirlang check foo.akira [--mad]
    akirlang --version

--mad enables the opt-in [MAD] move aliases: 山本太郎 = right,
三島由紀夫 = left. Without it those lines are undefined lines.

Exit codes: 0 success, 2 compile/file/usage error, 3 runtime error.
Errors go to stderr as: error: <file>:<line>:<col>: <message>
The banner line, when present, is printed to stderr (never stdout),
unless --quiet is given.
"""

import sys

from . import __version__
from .errors import AkiraError
from .interpreter import run
from .lexer import read_lines
from .parser import build_jumps
from .sugar import BANNER, resolve


def _load(filename, mad=False):
    try:
        with open(filename, "rb") as f:
            source = f.read()
    except FileNotFoundError:
        raise AkiraError(filename, 0, 0, "ファイルが見つかりません")
    except OSError as exc:
        raise AkiraError(filename, 0, 0, f"ファイルが読めません: {exc}")
    lines = read_lines(source, filename)
    ops, sugar = resolve(lines, filename, mad=mad)
    jumps = build_jumps(ops, filename)
    return ops, jumps, sugar


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["--version"]:
        print(f"akirlang {__version__}")
        return 0
    if len(argv) >= 2 and argv[0] in ("run", "check"):
        command = argv[0]
        args = argv[1:]
        max_steps = None
        quiet = False
        mad = False
        files = []
        i = 0
        while i < len(args):
            if args[i] == "--max-steps" and i + 1 < len(args):
                try:
                    max_steps = int(args[i + 1])
                except ValueError:
                    print("usage: akirlang (run|check) <file.akira>", file=sys.stderr)
                    return 2
                i += 2
            elif args[i] == "--quiet":
                quiet = True
                i += 1
            elif args[i] == "--mad":
                mad = True
                i += 1
            else:
                files.append(args[i])
                i += 1
        if len(files) != 1:
            print("usage: akirlang (run|check) <file.akira>", file=sys.stderr)
            return 2
        filename = files[0]
        try:
            kwargs = {} if max_steps is None else {"max_steps": max_steps}
            ops, jumps, sugar = _load(filename, mad=mad)
            if command == "check":
                print(f"ok: {len(ops)}命令")
                return 0
            if sugar and not quiet:
                print(BANNER, file=sys.stderr)
            # Only consume stdin when the program actually reads input,
            # so `run` on a program with no `,` does not block on a tty.
            stdin_bytes = (
                sys.stdin.buffer.read() if any(op == "," for op, _ in ops) else b""
            )
            out = run(ops, jumps, stdin_bytes, filename, **kwargs)
            sys.stdout.buffer.write(out)
            sys.stdout.buffer.flush()
            return 0
        except AkiraError as exc:
            print(exc.format(), file=sys.stderr)
            return exc.code
    print("usage: akirlang (run|check) <file.akira>", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
