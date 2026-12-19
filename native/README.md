# Native Tape bytecode runner (experimental AKI1)

```sh
cc -std=c99 -O2 native/aki_vm.c -o aki-vm
./aki-vm my-program.aki1 --max-steps 1000000
python3 native/test_vm.py ./aki-vm
```

Only the development tests require Python. The executable runs a local AKI1
image without Python or the AkiLang source parser and uses binary stdin/stdout.
It accepts 1 to 10,000,000 execution steps (default 1,000,000), a tape of
30,000 initially zero bytes, wraparound cells, and EOF as byte zero. It writes
and flushes each output byte. Bad images and argument errors return 2;
execution errors return 3 and retain already emitted output. Runtime diagnostic
locations are original line/column stored in the image; the filename is the
bytecode path, since AKI1 does not include the original filename.

## AKI1 encoding

Header: four literal bytes `AKI1`, then an unsigned 32-bit little-endian
instruction count. Each record is exactly 17 bytes: one opcode byte followed
by four unsigned 32-bit little-endian values: jump target, 1-based line,
1-based column, reserved (must be zero). Opcodes 1–8 correspond, in order,
to `> < + - . , [ ]`. Ordinary instructions use target 0xffffffff. The
opening bracket targets the instruction after the matching closing bracket;
the closing bracket targets the first instruction after the matching opening
bracket. The VM independently validates targets against actual nesting and
rejects trailing bytes, unknown opcodes, invalid positions, and malformed or
truncated records before executing anything. The record count cannot exceed
1,048,576. The format is experimental; it is not platform machine code.
