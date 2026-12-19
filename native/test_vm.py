"""Build-independent CLI smoke tests for the AKI1 runtime; stdlib only."""
import pathlib
import struct
import subprocess
import sys
import tempfile

OPS = "><+-.,[]"
NONE = 0xffffffff


def record(op, target=NONE, line=1, column=1, reserved=0):
    if isinstance(op, str):
        op = OPS.index(op) + 1
    return struct.pack("<BIIII", op, target, line, column, reserved)


def image(*records):
    return b"AKI1" + struct.pack("<I", len(records)) + b"".join(records)


def main():
    vm = str(pathlib.Path(sys.argv[1]).resolve())
    with tempfile.TemporaryDirectory() as d:
        path = pathlib.Path(d) / "t.aki1"

        def exercise(data, *, stdin=b"", steps=1_000_000):
            path.write_bytes(data)
            return subprocess.run([vm, str(path), "--max-steps", str(steps)],
                                  input=stdin, capture_output=True, timeout=10)

        def ok(data, expected, **kwargs):
            p = exercise(data, **kwargs)
            assert (p.returncode, p.stdout, p.stderr) == (0, expected, b""), p

        ok(image(), b"")
        ok(image(record("-"), record("."), record("+"), record(".")), b"\xff\0")
        ok(image(record(","), record("."), record(","), record(".")), b"\r\0",
           stdin=b"\r")
        ok(image(record("[" , 3), record("."), record("]", 1), record(".")), b"\0",
           steps=2)
        body = image(record("+"), record("+"), record("[", 6), record("."),
                     record("-"), record("]", 3))
        ok(body, b"\2\1", steps=9)
        p = exercise(body, steps=4)
        assert p.returncode == 3 and p.stdout == b"\2" and b":1:1:" in p.stderr, p
        p = exercise(image(record("."), record("<", line=8, column=4)))
        assert p.returncode == 3 and p.stdout == b"\0" and b":8:4:" in p.stderr, p
        p = exercise(image(*([record(">")] * 29999), record(">", line=9, column=3)))
        assert p.returncode == 3 and p.stdout == b"" and b":9:3:" in p.stderr, p
        for invalid in (
            b"", b"WRNG\0\0\0\0", b"AKI1\xff\xff\xff\xff",
            image(record("."))[:-1], image() + b"\0",
            image(record(0)), image(record(".", target=0)),
            image(record(".", reserved=1)), image(record(".", line=0)),
            image(record(".", column=0)), image(record("]", 0)),
            image(record("[", 2), record(".")),
            image(record("[", 3), record(".", NONE), record("]", 2)),
        ):
            p = exercise(invalid)
            assert p.returncode == 2 and not p.stdout and p.stderr, p
    print("VM CLI tests passed")


if __name__ == "__main__":
    main()
