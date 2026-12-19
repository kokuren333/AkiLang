"""Brainfuck-style runtime for AkiraLang v0.1.

Tape: unbounded in both directions (dict, unset cells are 0).
Cells: 8-bit, wrapping 255 -> 0 and 0 -> 255.
Input/output: bytes. EOF reads as 0. Step limit: 10,000,000 by default.
"""

from .errors import AkiraError

DEFAULT_MAX_STEPS = 10_000_000


def run(ops, jumps, stdin_bytes, filename, max_steps=DEFAULT_MAX_STEPS):
    tape = {}
    ptr = 0
    pc = 0
    steps = 0
    out = bytearray()
    inp = 0
    while pc < len(ops):
        steps += 1
        if steps > max_steps:
            raise AkiraError(
                filename, 0, 0,
                f"実行ステップ数が上限（{max_steps}）を超えました", code=3,
            )
        op, _lineno = ops[pc]
        if op == ">":
            ptr += 1
        elif op == "<":
            ptr -= 1
        elif op == "+":
            tape[ptr] = (tape.get(ptr, 0) + 1) & 0xFF
        elif op == "-":
            tape[ptr] = (tape.get(ptr, 0) - 1) & 0xFF
        elif op == ".":
            out.append(tape.get(ptr, 0))
        elif op == ",":
            if inp < len(stdin_bytes):
                tape[ptr] = stdin_bytes[inp]
                inp += 1
            else:
                tape[ptr] = 0
        elif op == "[":
            if tape.get(ptr, 0) == 0:
                pc = jumps[pc]
        elif op == "]":
            if tape.get(ptr, 0) != 0:
                pc = jumps[pc]
        pc += 1
    return bytes(out)
