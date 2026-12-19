"""Read exact UTF-8 source lines for the Dot Tape scanner."""
from .errors import AkiraError

SOURCE_LIMIT = 1_048_576


def read_lines(source_bytes, filename):
    if len(source_bytes) > SOURCE_LIMIT:
        raise AkiraError(filename, 0, 0, "ソースは1 MiB以下にしてください")
    try:
        text = source_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raise AkiraError(filename, 0, 0, "UTF-8として読めない") from None
    return [(line, idx) for idx, line in enumerate(text.splitlines(), start=1)
            if line.strip() and not line.lstrip().startswith("#")]
