"""Emit the AkiLang AKI1 unoptimized Tape bytecode format."""
import struct


HEADER = struct.Struct("<4sI")
RECORD = struct.Struct("<BIIII")
OPCODE = {symbol: value for value, symbol in enumerate("><+-.,[]", 1)}
NO_TARGET = (1 << 32) - 1


def encode(code, jumps):
    """Encode validated parser output (op, line, col), without running it."""
    output = bytearray(HEADER.size + len(code) * RECORD.size)
    HEADER.pack_into(output, 0, b"AKI1", len(code))
    for i, (op, line, column) in enumerate(code):
        target = jumps[i] + 1 if op in "[]" else NO_TARGET
        RECORD.pack_into(output, HEADER.size + i * RECORD.size,
                         OPCODE[op], target, line, column, 0)
    return output
