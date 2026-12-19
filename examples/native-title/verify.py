"""CLI check of deterministic Blend2D text and color, Python stdlib only."""
import hashlib
from pathlib import Path
import subprocess
import sys

WIDTH, HEIGHT = 960, 540
HEADER = b"P6\n960 540\n255\n"

worker = str(Path(sys.argv[1]).resolve(strict=True))
font = str(Path(sys.argv[2]).resolve(strict=True))


def run(*args):
    return subprocess.run([worker, *args], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=15, check=False)


def render(color, title):
    result = run(font, color, title)
    assert (result.returncode, result.stderr) == (0, b""), result.stderr
    assert result.stdout.startswith(HEADER)
    assert len(result.stdout) == len(HEADER) + WIDTH * HEIGHT * 3
    return result.stdout


red = render("F22450", "AKIRA")
blue = render("2168DC", "AKIRA")
variant = render("F22450", "ZAKIR")
long_title = render("F22450", "W" * 24)
assert red == render("f22450", "AKIRA")  # repeat and case-insensitive hex
assert red != blue != variant
assert red[len(HEADER):len(HEADER) + 3] != blue[len(HEADER):len(HEADER) + 3]
assert red[len(HEADER):len(HEADER) + 3] == variant[len(HEADER):len(HEADER) + 3]
assert red != variant != long_title

white = b"\xf4\xf7\xff"


def measure(image):
    rgb = memoryview(image)[len(HEADER):]
    bright = [i for i in range(WIDTH * HEIGHT) if rgb[i * 3:i * 3 + 3] == white]
    xs, ys = [i % WIDTH for i in bright], [i // WIDTH for i in bright]
    assert len(bright) > 2000
    assert 50 <= min(xs) < max(xs) <= 910
    assert 135 <= min(ys) < max(ys) <= 405
    assert abs((min(xs) + max(xs)) / 2 - WIDTH / 2) < 20
    assert abs((min(ys) + max(ys)) / 2 - HEIGHT / 2) < 20
    return len(bright)


coverage = measure(red)
assert coverage == measure(blue)
measure(variant)
measure(long_title)
for args in ((font, "XYZ000", "AKIRA"), (font, "F22450", "akira"),
             (font, "F22450", ""), (font, "F22450", "A" * 25),
             (font + ".no-such-file", "F22450", "AKIRA")):
    result = run(*args)
    assert result.returncode != 0 and not result.stdout and result.stderr

print(f"Blend2D CLI: {WIDTH}x{HEIGHT}, {coverage} solid title pixels")
for name, picture in (("red", red), ("blue", blue)):
    print(f"{name} {hashlib.sha256(picture).hexdigest()}")
