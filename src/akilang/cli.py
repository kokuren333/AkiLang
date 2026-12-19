"""CLI for AkiLang.

    akilang run foo.aki [--max-steps N] [--quiet]
    akilang check foo.aki
    akilang compile foo.aki [-o out.aki1]
    akilang --version

--mad remains accepted as a no-op for old command lines.

Exit codes: 0 success, 2 compile/file/usage error, 3 runtime error.
Errors go to stderr as: error: <file>:<line>:<col>: <message>
The banner line, when present, is printed to stderr (never stdout),
unless --quiet is given.
"""

import argparse
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from . import __version__
from .bytecode import encode
from .errors import AkiraError
from .interpreter import MAX_STEPS, run
from .lexer import SOURCE_LIMIT, read_lines
from .parser import compile_ops
from .sugar import BANNER, tokenize


def _load(filename):
    try:
        with open(filename, "rb") as f:
            source = f.read(SOURCE_LIMIT + 1)
    except FileNotFoundError:
        raise AkiraError(filename, 0, 0, "ファイルが見つかりません")
    except OSError as exc:
        raise AkiraError(filename, 0, 0, f"ファイルが読めません: {exc}")
    lines = read_lines(source, filename)
    tokens, sugar = tokenize(lines, filename)
    ops, jumps = compile_ops(tokens, filename)
    return ops, jumps, sugar


def _write_bytecode(filename, output, blob):
    if output in (None, "-"):
        sys.stdout.buffer.write(blob)
        sys.stdout.buffer.flush()
        return
    destination = Path(output)
    if destination.resolve() == Path(filename).resolve():
        raise AkiraError(filename, 0, 0, "ソースと出力先を同じにできません")
    temporary = None
    try:
        with NamedTemporaryFile(mode="wb", dir=destination.parent,
                                prefix=".aki-compile-", delete=False) as f:
            temporary = Path(f.name)
            f.write(blob)
        temporary.replace(destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _compile_cli(argv):
    parser = argparse.ArgumentParser(prog="akilang compile")
    parser.add_argument("file")
    parser.add_argument("-o", "--output", help="bytecode path; default: stdout")
    args = parser.parse_args(argv)
    try:
        ops, jumps, _sugar = _load(args.file)
        _write_bytecode(args.file, args.output, encode(ops, jumps))
    except AkiraError as exc:
        print(exc.format(), file=sys.stderr)
        return exc.code
    except (OSError, RuntimeError) as exc:
        print(AkiraError(args.file, 0, 0, f"バイトコードを書けません: {exc}").format(),
              file=sys.stderr)
        return 2
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "compile":
        return _compile_cli(argv[1:])
    if argv == ["--version"]:
        print(f"akilang {__version__}")
        return 0
    if argv and argv[0] == "stage":
        from .stage import main as stage_main
        return stage_main(argv[1:])
    if len(argv) >= 2 and argv[0] in ("run", "check"):
        command = argv[0]
        args = argv[1:]
        max_steps = None
        quiet = False
        files = []
        i = 0
        while i < len(args):
            if args[i] == "--max-steps" and i + 1 < len(args):
                try:
                    max_steps = int(args[i + 1])
                except ValueError:
                    print("usage: akilang (run|check|compile) <file>", file=sys.stderr)
                    return 2
                if not 1 <= max_steps <= MAX_STEPS:
                    print(f"--max-steps は1～{MAX_STEPS}で指定してください", file=sys.stderr)
                    return 2
                i += 2
            elif args[i] == "--quiet":
                quiet = True
                i += 1
            elif args[i] == "--mad":
                pass  # Retained for old command lines; directions are always enabled.
                i += 1
            else:
                files.append(args[i])
                i += 1
        if len(files) != 1:
            print("usage: akilang (run|check|compile) <file>", file=sys.stderr)
            return 2
        filename = files[0]
        try:
            kwargs = {} if max_steps is None else {"max_steps": max_steps}
            ops, jumps, sugar = _load(filename)
            if command == "check":
                print(f"ok: {len(ops)}命令")
                return 0
            if sugar and not quiet:
                print(BANNER, file=sys.stderr)
            run(ops, jumps, sys.stdin.buffer, sys.stdout.buffer, filename, **kwargs)
            return 0
        except AkiraError as exc:
            print(exc.format(), file=sys.stderr)
            return exc.code
        except OSError as exc:
            print(AkiraError(filename, 0, 0, f"標準I/O: {exc}", code=3).format(),
                  file=sys.stderr)
            return 3
    print("usage: akilang (run|check|compile) <file>", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
