#!/usr/bin/env python3
"""Test a compiler/VM pair against the released Tape CLI; stdlib only."""
import argparse
from dataclasses import dataclass
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile

CORE = dict(zip("><+-.,[]", (
    "山本太郎", "三島由紀夫", "ギンギンに勃起させちゃうんだぜ？",
    "勃起しそうになるのをこらえながら", "俺の全てを見てくれ",
    "男のオナニーは究極の個人情報だぜ？", "何度もリピートして見てくれ",
    "はっきり言って俺後悔してる…だけどもう…今更手遅れだから",
)))
OPCODE = {op: i for i, op in enumerate(CORE, 1)}
BANNER = "今日も俺、恥ずかしい姿いっぱい晒すよ？"
DIAGNOSTIC = re.compile(rb"^error: .*:(\d+):(\d+): [^\n]+$", re.MULTILINE)


def source(ops):
    return "\n".join(CORE[op] for op in ops) + "\n"


@dataclass(frozen=True)
class Case:
    name: str
    source: str
    output: bytes = b""
    input: bytes = b""
    fuel: int = 1_000_000
    rc: int = 0
    position: tuple[int, int] | None = None


CASES = [
    Case("empty", "\n   # blank program\n"),
    Case("binary-io-eof", source(",.,.,."), b"\x00\xff\x00", b"\x00\xff"),
    Case("repeat", source(",>,<[>.<-]"), b"AAA", b"\x03A"),
    Case("wrap-both-ways", source("-+.-."), b"\x00\xff"),
    Case("skip-nested", source("[[<]]+."), b"\x01"),
    Case("nested-loop", source("++[>++[>+<-]<-]>>."), b"\x04"),
    Case("left-after-write", source("+.<"), b"\x01", rc=3, position=(3, 1)),
    Case("right-last-cell", source(">" * 29999 + "+."), b"\x01"),
    Case("right-one-too-far", source(">" * 30000), rc=3, position=(30000, 1)),
    Case("fuel-exact", source("+."), b"\x01", fuel=2),
    Case("fuel-before-next", source("+.."), b"\x01", fuel=2, rc=3, position=(3, 1)),
    Case("loop-back-fuel", source("+[>+<]"), fuel=6, rc=3, position=(3, 1)),
    Case("zero-loop-fuel", source("[<]+."), b"\x01", fuel=3),
    Case("unicode-column", "# test\r\n  " + CORE["."] + "　" + CORE["<"] + "\r\n",
         b"\x00", rc=3, position=(2, 4 + len(CORE["."]))),
    Case("legacy-plus-minus-directions", "偉勲！ひぃ～偉勲！はぅ～アンチクビ\n" + CORE["."], b"\x00"),
    Case("l1-aliases",
         BANNER + "\n偉勲！\nチンチンブラブラソーセージ♪おっとこの股間で揺れている♪\n"
         "どんどん俺の恥ずかしい記事が執筆されて、投稿されちまう……\nアンチクビ\n俺の彼氏は、この俺\n",
         b"\x01"),
    Case("unclosed-rejected", source("[+"), rc=2, position=(1, 1)),
    Case("unexpected-close-rejected", source(".]"), rc=2, position=(2, 1)),
    Case("unknown-rejected", source(".") + "  未定義\n", rc=2, position=(2, 3)),
]

WIRE_EXAMPLE = Case("wire-example", source("+[[]]"), fuel=6, rc=3, position=(4, 1))
# Outer close at PC4 jumps to PC2; inner close at PC3 jumps to itself,
# but only when executing with nonzero current cell.
WIRE_JUMPS = (0xFFFFFFFF, 5, 4, 3, 2)


def run(argv, *, stdin=b"", repo=None):
    env = dict(os.environ)
    if repo is not None:
        env["PYTHONPATH"] = str(repo / "src")
        env["PYTHONNOUSERSITE"] = "1"
    return subprocess.run(argv, cwd=repo, env=env, input=stdin,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def pos(stderr):
    found = DIAGNOSTIC.search(stderr)
    return tuple(map(int, found.groups())) if found else None


def result(proc):
    return (proc.returncode, proc.stdout, pos(proc.stderr))


def check_wire(image):
    data = image.read_bytes()
    require(data[:4] == b"AKI1", "incorrect magic")
    n, = struct.unpack_from("<I", data, 4)
    require(n == 5 and len(data) == 8 + n * 17, "incorrect instruction count or file size")
    for i, ((code, jump, line, col, reserved), op, expected_jump) in enumerate(
        zip(struct.iter_unpack("<BIIII", data[8:]), "+[[]]", WIRE_JUMPS), 1
    ):
        require((code, jump, line, col, reserved) == (OPCODE[op], expected_jump, i, 1, 0),
                f"record {i}: {(code, jump, line, col, reserved)}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reference", type=Path, required=True, help="Checkout of reference interpreter")
    p.add_argument("--candidate", type=Path, help="Checkout with compile command")
    p.add_argument("--vm", type=Path, help="Native VM binary")
    p.add_argument("--reference-only", action="store_true", help="Validate expected fixtures, not equivalence")
    args = p.parse_args()
    if not args.reference_only and (not args.candidate or not args.vm):
        p.error("--candidate and --vm required unless --reference-only was set")
    reference = args.reference.resolve()
    candidate = args.candidate.resolve() if args.candidate else None
    vm = args.vm.resolve() if args.vm else None
    python = [sys.executable, "-m", "akilang"]
    with tempfile.TemporaryDirectory(prefix="aki-differential-") as tmp:
        for case in [*CASES, WIRE_EXAMPLE]:
            src = Path(tmp) / (case.name + ".aki")
            dst = src.with_suffix(".akib")
            src.write_bytes(case.source.encode("utf-8"))
            target = (case.rc, case.output, case.position)
            ref = run(python + ["run", str(src), "--quiet", "--max-steps", str(case.fuel)],
                      stdin=case.input, repo=reference)
            require(result(ref) == target, f"{case.name} reference: expected {target}, got {result(ref)}")
            if args.reference_only:
                continue
            comp = run(python + ["compile", str(src), "-o", str(dst)], repo=candidate)
            if case.rc == 2:
                require(result(comp) == target and not dst.exists(),
                        f"{case.name}: compiler did not reject without an output file: {comp.stderr!r}")
                continue
            require(comp.returncode == 0 and not comp.stdout and dst.is_file(),
                    f"{case.name}: compilation failed: {comp.stderr!r}")
            if case is WIRE_EXAMPLE:
                check_wire(dst)
            native = run([str(vm), str(dst), "--max-steps", str(case.fuel)], stdin=case.input)
            require(result(native) == result(ref),
                    f"{case.name}: reference={result(ref)}, native={result(native)}; {native.stderr!r}")
    print(f"{len(CASES) + 1} cases: " + ("reference fixtures only" if args.reference_only
                                         else "Tape vs compile/native VM (including AKI1 wire check)"))


if __name__ == "__main__":
    main()
