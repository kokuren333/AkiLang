"""CLI regressions for canonical Tape and the existing L1 extension.

Run: python3 -m pytest tests/ -q
The CLI is exercised through `python3 -m akilang` so the exact
error format and exit codes are covered, not just the internals.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
EXAMPLES = ROOT / "examples"

CORE = {
    ">": "山本太郎",
    "<": "三島由紀夫",
    "+": "偉勲！",
    "-": "アンチクビ",
    ".": "俺の全てを見てくれ",
    ",": "究極の個人情報だぜ？",
    "[": "何度もリピートして見てくれ",
    "]": "今更手遅れだから",
}


def bf_to_akira(bf):
    return "\n".join(CORE[c] for c in bf) + "\n"


def run_cli(args, inp=b"", cwd=None):
    env = {"PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"}
    return subprocess.run(
        [sys.executable, "-m", "akilang", *args],
        input=inp, capture_output=True, env=env, cwd=cwd or ROOT,
    )


def run_prog(bf, inp=b"", extra=None):
    import tempfile, os
    with tempfile.NamedTemporaryFile(
        "w", suffix=".akira", delete=False, encoding="utf-8"
    ) as f:
        f.write(bf_to_akira(bf))
        path = f.name
    try:
        return run_cli(["run", *(extra or []), path], inp=inp)
    finally:
        os.unlink(path)


def test_cat(tmp_path):
    r = run_cli(["run", str(EXAMPLES / "cat.akira")], inp=b"AB")
    assert r.returncode == 0 and r.stdout == b"AB"


def test_cat_empty():
    r = run_cli(["run", str(EXAMPLES / "cat.akira")], inp=b"")
    assert r.returncode == 0 and r.stdout == b""


def test_cat_nul_stops():
    r = run_cli(["run", str(EXAMPLES / "cat.akira")], inp=b"A\x00B")
    assert r.returncode == 0 and r.stdout == b"A"


def test_exclamation_demo():
    r = run_cli(["run", str(EXAMPLES / "exclamation.akira")])
    assert r.returncode == 0 and r.stdout == b"!"


def test_exclamation3_demo_l1():
    # Banner line enables the L1 alias layer; banner goes to stderr.
    r = run_cli(["run", str(EXAMPLES / "exclamation3.akira")])
    assert r.returncode == 0 and r.stdout == b"!!!"
    assert "今日も俺、恥ずかしい姿いっぱい晒すよ？".encode() in r.stderr


def test_empty_program():
    r = run_prog("")
    assert r.returncode == 0 and r.stdout == b""


def test_wrap_255_to_0():
    r = run_prog("+" * 255 + ".+.")
    assert r.returncode == 0 and r.stdout == b"\xff\x00"


def test_wrap_0_to_255():
    r = run_prog("-.")
    assert r.returncode == 0 and r.stdout == b"\xff"


def test_nested_loop_6():
    r = run_prog("++[>+++<-]>.")
    assert r.returncode == 0 and r.stdout == b"\x06"


def test_left_edge_rejected():
    r = run_prog("<+.>>+.")
    assert r.returncode == 3 and r.stdout == b""
    assert "テープ左端".encode() in r.stderr


def test_right_edge_rejected():
    r = run_prog(">" * 30_000)
    assert r.returncode == 3 and r.stdout == b""
    assert "テープ右端".encode() in r.stderr


def test_eof_is_zero():
    r = run_prog(",.")
    assert r.returncode == 0 and r.stdout == b"\x00"


def test_unclosed_loop_reports_inner():
    # "[[.]": the inner [ is closed by ], so the remaining unclosed
    # loop is the outer one on line 1. (The thread's T14 wording
    # "inner" is inconsistent here; the rule is "innermost remaining".)
    r = run_prog("[[.]")
    assert r.returncode == 2
    assert b":1:1:" in r.stderr
    # With no closing ] at all, the innermost opened [ (line 2) is reported.
    r2 = run_prog("[[.")
    assert r2.returncode == 2 and b":2:1:" in r2.stderr


def test_unmatched_close():
    r = run_prog("]")
    assert r.returncode == 2


def test_undefined_wave_dash_variant():
    import tempfile, os
    with tempfile.NamedTemporaryFile(
        "w", suffix=".akira", delete=False, encoding="utf-8"
    ) as f:
        f.write("ひぃ〜\n")  # U+301C, not U+FF5E
        path = f.name
    try:
        r = run_cli(["run", path])
    finally:
        os.unlink(path)
    assert r.returncode == 2 and r.stdout == b""


def test_check_reports_count():
    r = run_cli(["check", str(EXAMPLES / "exclamation.akira")])
    assert r.returncode == 0 and r.stdout.strip() == "ok: 21命令".encode()


def test_step_limit():
    r = run_prog("+[.]", extra=["--max-steps", "100"])
    assert r.returncode == 3


def test_version():
    r = run_cli(["--version"])
    assert r.returncode == 0 and r.stdout.strip() == b"akilang 0.1.2"


def test_mad_directions_available_by_default():
    r = run_cli(["run", str(EXAMPLES / "mad.akira")])
    assert r.returncode == 0 and r.stdout == b"\x01\x01"


def test_mad_aliases_enabled():
    r = run_cli(["run", "--mad", str(EXAMPLES / "mad.akira")])
    assert r.returncode == 0 and r.stdout == b"\x01\x01"


def test_mad_check_enabled():
    r = run_cli(["check", "--mad", str(EXAMPLES / "mad.akira")])
    assert r.returncode == 0 and r.stdout.strip() == "ok: 6命令".encode()


def test_alias_without_banner_is_error():
    import tempfile, os
    with tempfile.NamedTemporaryFile(
        "w", suffix=".akira", delete=False, encoding="utf-8"
    ) as f:
        f.write("俺の彼氏は、この俺\n")
        path = f.name
    try:
        r = run_cli(["run", path])
    finally:
        os.unlink(path)
    assert r.returncode == 2


def run_source(tmp_path, text, *, check=False):
    path = tmp_path / "scan.aki"
    path.write_text(text, encoding="utf-8")
    return run_cli(["check" if check else "run", str(path)])


def test_scan_adjacent_legacy_tokens_and_comment(tmp_path):
    r = run_source(tmp_path, "  # ひぃ～\u3000\nひぃ～はぅ～偉勲！\u3000俺の全てを見てくれ\n")
    assert r.returncode == 0 and r.stdout == bytes((1,))


def test_position_of_second_unknown_token(tmp_path):
    r = run_source(tmp_path, "偉勲！偉勲!\n")
    assert r.returncode == 2 and r.stdout == b"" and b":1:4:" in r.stderr


def test_program_validated_before_output(tmp_path):
    r = run_source(tmp_path, "偉勲！俺の全てを見てくれ!?\n")
    assert r.returncode == 2 and r.stdout == b""


def test_output_survives_runtime_error(tmp_path):
    r = run_source(tmp_path, "偉勲！俺の全てを見てくれ三島由紀夫\n")
    assert r.returncode == 3 and r.stdout == bytes((1,))


def test_bom_is_not_a_command(tmp_path):
    r = run_source(tmp_path, "﻿偉勲！\n")
    assert r.returncode == 2 and b":1:1:" in r.stderr


def test_preferred_aki_example():
    r = run_cli(["run", str(EXAMPLES / "hello.aki")])
    assert r.returncode == 0 and r.stdout == b"A"


def test_valid_step_range():
    for n in ("0", "10000001"):
        r = run_cli(["run", "--max-steps", n, str(EXAMPLES / "hello.aki")])
        assert r.returncode == 2 and r.stdout == b""

# Explicit canonical spellings for lexical regression coverage. Keep the
# historical CORE mapping above to also execute the old programs.
REFRESHED = {
    **CORE,
    "+": "ギンギンに勃起させちゃうんだぜ？",
    "-": "勃起しそうになるのをこらえながら",
    ",": "男のオナニーは究極の個人情報だぜ？",
    "]": "はっきり言って俺後悔してる…だけどもう…今更手遅れだから",
}


def test_refreshed_loop_and_wrap(tmp_path):
    path = tmp_path / "refreshed.aki"
    path.write_text("".join(REFRESHED[op] for op in "-.+.++[>+<-]>."), encoding="utf-8")
    r = run_cli(["run", str(path)])
    assert r.returncode == 0 and r.stdout == bytes((255, 0, 2))


def test_refreshed_input_and_end_of_file(tmp_path):
    path = tmp_path / "refreshed.aki"
    path.write_text("".join(REFRESHED[op] for op in ",.,."), encoding="utf-8")
    r = run_cli(["run", str(path)], inp=bytes((254,)))
    assert r.returncode == 0 and r.stdout == bytes((254, 0))


def test_legacy_and_refreshed_tokens_mix(tmp_path):
    source = REFRESHED["+"] + CORE["+"] + REFRESHED["-"] + CORE["."]
    r = run_source(tmp_path, source)
    assert r.returncode == 0 and r.stdout == bytes((1,))


def test_long_tokens_reject_near_matches(tmp_path):
    variations = (
        REFRESHED["+"].replace("？", "?"),
        REFRESHED["+"].replace("ギ", "キ\u3099", 1),
        REFRESHED["-"].replace("こらえ", "堪え"),
        REFRESHED[","].replace("？", "?"),
        REFRESHED["]"].replace("…", "...", 1),
    )
    for wrong in variations:
        r = run_source(tmp_path, REFRESHED["+"] + wrong)
        location = f":1:{len(REFRESHED['+']) + 1}:".encode()
        assert r.returncode == 2 and r.stdout == b"" and location in r.stderr
