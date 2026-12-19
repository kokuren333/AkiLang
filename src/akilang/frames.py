"""Deterministic Stage frame fixture export (not a video encoder)."""
import io
import json
import re
import zipfile

FRAME_PREFIX = b"P6\n16 16\n255\n"
COLOR = re.compile(rb"#[0-9A-Fa-f]{6}\n")
MAX_FRAME_CLIPS = 256


def bundle(bodies, spans, invalid):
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
