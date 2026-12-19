# AKI1: AkiLang Tape bytecode

```sh
akilang compile examples/hello.aki -o hello.aki1
```

The compiler validates source exactly as `akilang check` does; it never
executes the source. Its output is deterministic for the same UTF-8
source, including 1-based source positions. An omitted `-o` or `-o -`
writes binary bytecode to stdout. The L1 opt-in banner is checked to
enable the same alias vocabulary as interpretation, but does not
become an instruction or runtime metadata; compile prints no banner.
Aliases lower to the same operations. There is no optimization.

## Wire format

All integers are unsigned and little-endian. The file contains exactly:

- Four ASCII bytes `AKI1`.
- A 32-bit instruction count N.
- Exactly N consecutive 17-byte records:

| Record offset | Bytes | Meaning |
| ---: | ---: | --- |
| 0 | 1 | Opcode |
| 1 | 4 | Jump target, or `0xffffffff` for non-loop opcodes |
| 5 | 4 | 1-based source line |
| 9 | 4 | 1-based source column in Unicode code points |
| 13 | 4 | Reserved, must be zero |

Opcode values 1 through 8 map to `>`, `<`, `+`, `-`, `.`, `,`,
`[`, `]` respectively. Jump targets are zero-based next instruction
indices: the opening instruction stores the matched closing index plus
one, and the closing instruction stores the matched opening index
plus one. N is the exit position. At `[` jump only if the current cell
is zero; at `]` jump only if it is nonzero. In all other cases proceed to
the next sequential instruction. A decoder must reject malformed
headers, records, and loops before execution.
