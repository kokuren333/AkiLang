"""Deterministic Stage frame fixture export (not a video encoder)."""
import io
import json
from math import gcd
import os
import re
import stat
import zipfile

FRAME_PREFIX = b"P6\n16 16\n255\n"
COLOR = re.compile(rb"#[0-9A-Fa-f]{6}\n")
MAX_FRAME_CLIPS = 256
MAX_CACHE_ARCHIVE = 4 * 1024 * 1024
MAX_CACHE_MANIFEST = 3 * 1024 * 1024
FRAME_BYTES = len(FRAME_PREFIX) + 16 * 16 * 3
CACHE_ID = re.compile(r"[a-z][a-z0-9-]{0,63}", re.ASCII)


def _unique_pairs(pairs):
    out = dict(pairs)
    if len(out) != len(pairs):
        raise ValueError("duplicate cache manifest key")
    return out


def _previous(path, wanted):
    """Read only bounded stored entries for current IDs; never extract files."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0))
        with os.fdopen(fd, "rb") as handle:
            attrs = os.fstat(handle.fileno())
            if not stat.S_ISREG(attrs.st_mode) or attrs.st_size > MAX_CACHE_ARCHIVE:
                return {}
            raw = handle.read(MAX_CACHE_ARCHIVE + 1)
        if len(raw) > MAX_CACHE_ARCHIVE:
            return {}
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            infos = archive.infolist()
            entries = {entry.filename: entry for entry in infos}
            if (not 1 <= len(infos) <= 1 + MAX_FRAME_CLIPS or len(entries) != len(infos)
                    or any(entry.orig_filename != entry.filename
                           or entry.compress_type != zipfile.ZIP_STORED
                           or entry.compress_size != entry.file_size
                           or entry.flag_bits != 0 for entry in infos)):
                return {}
            meta = entries.get("manifest.json")
            if meta is None or not 0 < meta.file_size <= MAX_CACHE_MANIFEST:
                return {}
            manifest = json.loads(archive.read(meta).decode("utf-8"), object_pairs_hook=_unique_pairs)
            if (type(manifest) is not dict or type(manifest.get("version")) is not int
                    or manifest["version"] not in (1, 2)
                    or any(type(manifest.get(key)) is not int or manifest[key] != 16
                           for key in ("width", "height"))
                    or type(manifest.get("frames")) is not dict):
                return {}
            frames = manifest["frames"]
            if len(entries) != 1 + len(frames) or any(
                not CACHE_ID.fullmatch(key) or name != "frames/" + key + ".ppm"
                or name not in entries or entries[name].file_size != FRAME_BYTES
                for key, name in frames.items()
            ):
                return {}
            return {key: archive.read(entries[frames[key]]) for key in wanted if key in frames}
    except (OSError, ValueError, RuntimeError, EOFError, OverflowError, zipfile.BadZipFile):
        return {}


def _matches(ppm, rgb):
    # The exact number of disjoint matches covers the entire bounded payload.
    # Do not construct the expected raster before deciding whether to reuse.
    return (len(ppm) == FRAME_BYTES and ppm.startswith(FRAME_PREFIX)
            and ppm.count(rgb, len(FRAME_PREFIX)) == 16 * 16)


def _timeline(events, fps, duration_ms, invalid):
    if (not re.fullmatch(r"[1-9][0-9]{0,6}/[1-9][0-9]{0,6}", fps)
            or not re.fullmatch(r"[1-9][0-9]{0,6}", duration_ms)):
        invalid("fpsは正の整数比P/Q、尺は正の整数ミリ秒で指定してください")
    numerator, denominator = map(int, fps.split("/"))
    duration = int(duration_ms)
    if (max(numerator, denominator) > 1_000_000 or numerator > 240 * denominator
            or duration > 3_600_000):
        invalid("fpsの各項（100万）、fps（240）、尺（360万ms）のいずれかが上限を超えます")
    if not events or events[-1]["at_ms"] >= duration:
        invalid("固定fpsには、明示した尺より前の公開場面が必要です。尺以降の場面は指定できません")
    common = gcd(numerator, denominator)
    numerator //= common
    denominator //= common
    divisor = 1000 * denominator

    def ceiling_index(ms):
        return (ms * numerator + divisor - 1) // divisor

    frame_count = ceiling_index(duration)
    transitions = {}
    for event in events:
        frame = ceiling_index(event["at_ms"])
        if frame < frame_count:
            transitions[frame] = event["id"]

    ranges = []
    for start, clip_id in transitions.items():
        if ranges and ranges[-1]["id"] == clip_id:
            continue
        if ranges:
            ranges[-1]["end_frame"] = start
        ranges.append({"start_frame": start, "end_frame": frame_count, "id": clip_id})
    return {"fps": {"numerator": numerator, "denominator": denominator},
            "duration_ms": duration, "frame_count": frame_count, "frame_ranges": ranges}


def bundle(bodies, spans, invalid, *, fps=None, duration_ms=None, reuse=None, stats=None):
    """Validate referenced clips, then return a single deterministic ZIP."""
    colors = {}
    events = []
    for span in spans:
        clip_id = span.clip_id
        if clip_id not in colors:
            if len(colors) >= MAX_FRAME_CLIPS:
                invalid("フレーム用の公開場面は256件までです")
            color = bodies[clip_id]
            if not COLOR.fullmatch(color):
                invalid("フレーム用の公開場面の本文はRGBの #RRGGBB で指定してください")
            colors[clip_id] = bytes.fromhex(color[1:7].decode("ascii"))
        events.extend({"id": clip_id, "at_ms": span.start_ms + i * span.spacing_ms}
                      for i in range(span.count))

    paths = {clip_id: "frames/" + clip_id + ".ppm" for clip_id in sorted(colors)}
    manifest = {"version": 1, "width": 16, "height": 16, "frames": paths, "events": events}
    if fps is not None:
        manifest["version"] = 2
        manifest["timeline"] = _timeline(events, fps, duration_ms, invalid)
    cached = _previous(reuse, paths) if reuse is not None else {}
    frames = {}
    reused = 0
    for clip_id, rgb in colors.items():
        old = cached.get(clip_id, b"")
        if _matches(old, rgb):
            frames[clip_id] = old
            reused += 1
        else:
            frames[clip_id] = FRAME_PREFIX + rgb * (16 * 16)

    payload = json.dumps(manifest, separators=(",", ":")).encode("ascii") + b"\n"
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, mode="w") as output:
        for name, content in [("manifest.json", payload), *(
            (name, frames[clip_id]) for clip_id, name in paths.items()
        )]:
            entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            output.writestr(entry, content)
    if stats is not None:
        stats.update(drawn=len(frames) - reused, reused=reused)
    return stream.getvalue()
