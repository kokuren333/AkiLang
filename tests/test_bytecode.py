"""Inspect bytes produced by the existing package CLI."""
import os
from pathlib import Path
import struct
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
OPEN = "何度もリピートして見てくれ"
CLOSE = "はっきり言って俺後悔してる…だけどもう…今更手遅れだから"
BANNER = "今日も俺、恥ずかしい姿いっぱい晒すよ？"
INC = "ギンギンに勃起させちゃうんだぜ？"
NO_TARGET = 0xFFFFFFFF


def invoke(tmp, source, *args):
    path = tmp / "program.aki"
    path.write_text(source, encoding="utf-8")
    return subprocess.run(
        [sys.executable, "-m", "akilang", "compile", str(path), *args],
        stdin=subprocess.DEVNULL, capture_output=True, check=False, timeout=4,
        env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
    )


def decode(raw):
    magic, count = struct.unpack_from("<4sI", raw)
    assert magic == b"AKI1"
    assert len(raw) == 8 + 17 * count
    return list(struct.iter_unpack("<BIIII", raw[8:]))


def test_compile_empty_source(tmp_path):
    result = invoke(tmp_path, "# empty program\n")
    assert result.returncode == 0 and result.stderr == b""
    assert result.stdout == b"AKI1\x00\x00\x00\x00"


def test_compile_opcode_order_and_coordinates(tmp_path):
    source = ("# test\n山本太郎三島由紀夫\n" + INC + "\n"
              + "勃起しそうになるのをこらえながら\n俺の全てを見てくれ\n"
              + "男のオナニーは究極の個人情報だぜ？\n" + OPEN + "\n" + CLOSE)
    result = invoke(tmp_path, source)
    assert result.returncode == 0 and result.stderr == b""
    code = decode(result.stdout)
    assert [row[0] for row in code] == list(range(1, 9))
    assert [row[1] for row in code] == [NO_TARGET] * 6 + [8, 7]
    assert [row[2:4] for row in code] == [(2, 1), (2, 5)] + [
        (line, 1) for line in range(3, 9)
    ]
    assert all(row[4] == 0 for row in code)


def test_compile_nested_loop_addresses(tmp_path):
    result = invoke(tmp_path, OPEN + "\n" + OPEN + INC + CLOSE + "\n" + CLOSE)
    assert result.returncode == 0
    code = decode(result.stdout)
    assert [row[:2] for row in code] == [
        (7, 5), (7, 4), (3, NO_TARGET), (8, 2), (8, 1)
    ]
    assert code[2][2:4] == (2, len(OPEN) + 1)


def test_compile_to_file_with_legacy_tokens(tmp_path):
    source = "ひぃ～はぅ～偉勲！アンチクビ究極の個人情報だぜ？"
    artifact = tmp_path / "out.aki1"
    result = invoke(tmp_path, source, "-o", str(artifact))
    assert result.returncode == 0 and result.stdout == result.stderr == b""
    assert decode(artifact.read_bytes()) == [
        (op, NO_TARGET, 1, col, 0)
        for op, col in zip([1, 2, 3, 4, 6], [1, 4, 7, 10, 15])
    ]
    assert invoke(tmp_path, source, "-o", "-").stdout == artifact.read_bytes()


def test_compile_banner_alias_and_invalid_input(tmp_path):
    alias = "どんどん俺の恥ずかしい記事が執筆されて、投稿されちまう……"
    result = invoke(tmp_path, "# comment\n" + BANNER + "\n" + alias)
    assert result.returncode == 0 and result.stderr == b""
    assert decode(result.stdout) == [(5, NO_TARGET, 3, 1, 0)]
    artifact = tmp_path / "preserved.aki1"
    artifact.write_bytes(b"keep")
    for source in (alias, OPEN, "偉勲!", CLOSE):
        invalid = invoke(tmp_path, source, "-o", str(artifact))
        assert invalid.returncode == 2 and invalid.stdout == b"" and invalid.stderr
        assert artifact.read_bytes() == b"keep"


def test_compile_refuses_source_as_output(tmp_path):
    path = tmp_path / "program.aki"
    result = invoke(tmp_path, INC, "-o", str(path))
    assert result.returncode == 2 and result.stdout == b""
    assert path.read_text(encoding="utf-8") == INC
