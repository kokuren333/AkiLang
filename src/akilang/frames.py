"""Deterministic Stage frame fixture export (not a video encoder)."""
import io
import json
from math import gcd
import re
import zipfile

FRAME_PREFIX = b"P6\n16 16\n255\n"
COLOR = re.compile(rb"#[0-9A-Fa-f]{6}\n")
MAX_FRAME_CLIPS = 256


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


def bundle(bodies, spans, invalid, *, fps=None, duration_ms=None):
    """Validate referenced clips, then return a single deterministic ZIP."""
    frames = {}
    events = []
    for span in spans:
        clip_id = span.clip_id
        if clip_id not in frames:
            if len(frames) >= MAX_FRAME_CLIPS:
                invalid("フレーム用の公開場面は256件までです")
            color = bodies[clip_id]
            if not COLOR.fullmatch(color):
                invalid("フレーム用の公開場面の本文はRGBの #RRGGBB で指定してください")
            frames[clip_id] = FRAME_PREFIX + bytes.fromhex(color[1:7].decode("ascii")) * 256
        events.extend({"id": clip_id, "at_ms": span.start_ms + i * span.spacing_ms}
                      for i in range(span.count))

    paths = {clip_id: "frames/" + clip_id + ".ppm" for clip_id in sorted(frames)}
    manifest = {"version": 1, "width": 16, "height": 16, "frames": paths, "events": events}
    if fps is not None:
        manifest["version"] = 2
        manifest["timeline"] = _timeline(events, fps, duration_ms, invalid)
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
    return stream.getvalue()
