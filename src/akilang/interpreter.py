"""Execute the canonical Tape with streamed byte I/O."""
from .errors import AkiraError

TAPE_SIZE = 30_000
DEFAULT_MAX_STEPS = 1_000_000
MAX_STEPS = 10_000_000


def run(code, jumps, stdin, stdout, filename, max_steps=DEFAULT_MAX_STEPS):
    tape = bytearray(TAPE_SIZE)
    pc = ptr = steps = 0
    while pc < len(code):
        op, line, col = code[pc]
        if steps >= max_steps:
            raise AkiraError(filename, line, col,
                             f"実行上限 {max_steps} 命令に到達", code=3)
        steps += 1
        if op == ">":
            ptr += 1
            if ptr == TAPE_SIZE:
                raise AkiraError(filename, line, col, "テープ右端を超えました", code=3)
        elif op == "<":
            if ptr == 0:
                raise AkiraError(filename, line, col, "テープ左端を超えました", code=3)
            ptr -= 1
        elif op == "+":
            tape[ptr] = (tape[ptr] + 1) & 255
        elif op == "-":
            tape[ptr] = (tape[ptr] - 1) & 255
        elif op == ".":
            stdout.write(bytes((tape[ptr],)))
            stdout.flush()
        elif op == ",":
            value = stdin.read(1)
            tape[ptr] = value[0] if value else 0
        elif op == "[" and tape[ptr] == 0:
            pc = jumps[pc]
        elif op == "]" and tape[ptr] != 0:
            pc = jumps[pc]
        pc += 1
