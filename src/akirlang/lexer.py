"""Line reader for AkiraLang v0.1 (GeistRank t/57, Round 1 spec).

Returns the non-blank lines with their line numbers. Exact UTF-8,
no Unicode normalisation. Leading/trailing spaces, tabs and U+3000
are ignored; blank lines are ignored. Mapping lines to commands
happens in sugar.py (core + optional L1 aliases).
"""

from .errors import AkiraError

_STRIP_CHARS = " \t\u3000"


def read_lines(source_bytes, filename):
    """Return a list of (line, line_no). Raises AkiraError on bad input."""
    if source_bytes.startswith(b"\xef\xbb\xbf"):
        raise AkiraError(filename, 1, 1, "BOMは許可しない")
    try:
        text = source_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raise AkiraError(filename, 0, 0, "UTF-8として読めない")
    out = []
    for idx, raw in enumerate(text.split("\n"), start=1):
        if raw.endswith("\r"):
            raw = raw[:-1]
        elif "\r" in raw:
            raise AkiraError(filename, idx, 1, f"未定義の行です: '{raw[:40]}'")
        line = raw.strip(_STRIP_CHARS)
        if line:
            out.append((line, idx))
    return out
