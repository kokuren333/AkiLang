"""Exercise Stage through the actual Python CLI, against both forms."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile


class StageCli(unittest.TestCase):
    def run_stage(self, source, *flags):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "example.aki"
            file.write_text(source, encoding="utf-8")
            return subprocess.run(
                [sys.executable, "-m", "akilang", "stage", *flags, str(file)],
                capture_output=True, timeout=5,
                env={**os.environ, "PYTHONPATH": str(root / "src")},
            )

    source = (Path(__file__).resolve().parents[1] / "examples/stage.aki").read_text(encoding="utf-8")
    typed = json.loads((Path(__file__).resolve().parents[1] / "examples/stage.json").read_text(encoding="utf-8"))

    @staticmethod
    def bits(value):
        return "".join("ひぃ～" if b == "0" else "はぅ～" for b in value)

    @classmethod
    def encode(cls, value):
        return cls.bits("".join(format(x, "08b") for x in value.encode("utf-8")))

    def test_frame_archive_parity_and_edit_scope(self):
        root = Path(__file__).resolve().parents[1]
        human = (root / "examples/stage-frames.aki").read_text(encoding="utf-8")
        typed = (root / "examples/stage-frames.json").read_text(encoding="utf-8")
        main = self.run_stage(human, "--frames")
        pretty = self.run_stage(typed, "--json", "--frames")
        self.assertEqual((main.returncode, main.stderr), (0, b""))
        self.assertEqual((pretty.returncode, pretty.stdout), (0, main.stdout))
        self.assertEqual(self.run_stage(human, "--frames").stdout, main.stdout)
        edited = self.run_stage(typed.replace("#E41F2D", "#001100"), "--json", "--frames")
        self.assertEqual(edited.returncode, 0)
        with zipfile.ZipFile(io.BytesIO(main.stdout)) as a, zipfile.ZipFile(io.BytesIO(edited.stdout)) as b:
            self.assertEqual(a.namelist(), ["manifest.json", "frames/scene-a.ppm", "frames/scene-b.ppm"])
            m = json.loads(a.read("manifest.json"))
            self.assertEqual(m["events"], [dict(id=i, at_ms=t) for i, t in [
                ("scene-a", 0), ("scene-a", 250), ("scene-b", 250),
                ("scene-a", 250), ("scene-a", 500)]])
            self.assertEqual(a.read("frames/scene-a.ppm"), b"P6\n16 16\n255\n" + bytes.fromhex("e41f2d") * 256)
            self.assertEqual([p for p in a.namelist() if a.read(p) != b.read(p)], ["frames/scene-a.ppm"])

    def test_invalid_frame_plan_never_writes_partial_archive(self):
        root = Path(__file__).resolve().parents[1]
        typed = (root / "examples/stage-frames.json").read_text(encoding="utf-8")
        for source, flags in (
            (typed.replace("#276BE7", "invalid"), ("--json", "--frames")),
            (typed, ("--json", "--frames", "--dry-run")),
        ):
            result = self.run_stage(source, *flags)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, b"")

    def test_fixed_frame_timeline_aba_raster_order(self):
        clips = [{"id": clip_id, "text": rgb} for clip_id, rgb in
                 (("a", "#EE0000"), ("b", "#0022FF"))]
        # Two replays move the cursor to 250 and 500, then a select replaces
        # the last replay at the same time. This exercises collision ordering.
        ir = dict(version=1, commit=True, clips=clips, replay=[
            dict(id="a", count=2, spacing_ms=250),
            dict(id="b", count=2, spacing_ms=250),
            dict(id="a", count=1)])
        def render():
            r = self.run_stage(json.dumps(ir), "--json", "--frames", "--fps", "8/2", "--duration-ms", "750")
            self.assertEqual((r.returncode, r.stderr), (0, b""))
            with zipfile.ZipFile(io.BytesIO(r.stdout)) as a:
                m = json.loads(a.read("manifest.json"))
                pixels = [a.read(m["frames"][span["id"]])[-3:]
                          for span in m["timeline"]["frame_ranges"]
                          for _ in range(span["start_frame"], span["end_frame"])]
                return m, pixels
        m, pixels = render()
        self.assertEqual((m["version"], m["timeline"]["frame_count"]), (2, 3))
        self.assertEqual(m["timeline"]["fps"], dict(numerator=4, denominator=1))
        self.assertEqual(pixels, [bytes.fromhex(c) for c in ["EE0000", "0022FF", "EE0000"]])
        clips[0]["text"] = "#00AA00"
        edited, edited_pixels = render()
        self.assertEqual(edited, m)
        self.assertEqual([i for i, (a, b) in enumerate(zip(pixels, edited_pixels)) if a != b], [0, 2])

    def test_fixed_frame_timeline_ntsc_and_unsampled_events(self):
        clips = [dict(id=key, text="#000000") for key in "abc"]
        ir = dict(version=1, commit=True, clips=clips, replay=[
            dict(id="a", count=2, spacing_ms=1001),
            dict(id="b", count=2, spacing_ms=98),
            dict(id="c", count=1)])
        r = self.run_stage(json.dumps(ir), "--json", "--frames", "--fps", "30000/1001",
                           "--duration-ms", "1100")
        self.assertEqual((r.returncode, r.stderr), (0, b""))
        with zipfile.ZipFile(io.BytesIO(r.stdout)) as a:
            m = json.loads(a.read("manifest.json"))
        self.assertEqual(m["events"][-1], dict(id="c", at_ms=1099))
        self.assertEqual(m["timeline"]["frame_count"], 33)
        self.assertEqual(m["timeline"]["frame_ranges"], [
            dict(id="a", start_frame=0, end_frame=30), dict(id="b", start_frame=30, end_frame=33)])

    def test_fixed_frame_invalid_options_do_not_write(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "examples/stage-frames.aki").read_text(encoding="utf-8")
        for args in (
            ("--frames", "--fps", "4/1"), ("--frames", "--duration-ms", "750"),
            ("--fps", "4/1", "--duration-ms", "750"),
            ("--frames", "--fps", "4/0", "--duration-ms", "750"),
            ("--frames", "--fps", "241/1", "--duration-ms", "750"),
            ("--frames", "--fps", "4/1", "--duration-ms", "500"),
        ):
            with self.subTest(args=args):
                r = self.run_stage(source, *args)
                self.assertNotEqual(r.returncode, 0)
                self.assertEqual(r.stdout, b"")

    def test_frame_reuse_incremental_and_stale_archives(self):
        root = Path(__file__).resolve().parents[1]
        typed = (root / "examples/stage-frames.json").read_text(encoding="utf-8")
        flags = ("--json", "--frames", "--fps", "4/1", "--duration-ms", "750")
        original = self.run_stage(typed, *flags)
        self.assertEqual((original.returncode, original.stderr), (0, b""))
        updated = typed.replace("#E41F2D", "#102030")
        full = self.run_stage(updated, *flags, "--frame-stats")
        self.assertEqual((full.returncode, json.loads(full.stderr)), (0, dict(drawn=2, reused=0)))
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "previous.zip"
            path.write_bytes(original.stdout)

            def check(source, expected, drawn, reused):
                r = self.run_stage(source, *flags, "--frame-stats", "--reuse-frames", str(path))
                self.assertEqual((r.returncode, r.stdout), (0, expected))
                self.assertEqual(json.loads(r.stderr), dict(drawn=drawn, reused=reused))

            check(typed, original.stdout, 0, 2)
            check(updated, full.stdout, 1, 1)
            truncated = original.stdout[:-12]
            path.write_bytes(truncated)
            check(updated, full.stdout, 2, 0)
            # Re-zip an entry with a valid CRC, bad data, and unchanged length.
            with zipfile.ZipFile(io.BytesIO(original.stdout)) as prev, zipfile.ZipFile(path, "w") as stale:
                for entry in prev.infolist():
                    data = prev.read(entry)
                    if entry.filename == "frames/scene-b.ppm":
                        data = data[:-1] + bytes([data[-1] ^ 1])
                    stale.writestr(entry, data)
            check(typed, original.stdout, 1, 1)
            path.unlink()
            check(typed, original.stdout, 2, 0)

    def test_same_content_but_distinct_scene(self):
        r = self.run_stage(self.source)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "本番の一言\n".encode() * 3, b""))

    def test_json_and_source_share_plan(self):
        a = self.run_stage(self.source, "--dry-run")
        b = self.run_stage(json.dumps(self.typed), "--json", "--dry-run")
        self.assertEqual((a.returncode, b.returncode, a.stdout), (0, 0, b.stdout))
        self.assertEqual(json.loads(a.stdout), dict(version=1, count=3, events=[
            dict(id="clip-b", at_ms=t) for t in (0, 250, 500)]))
        self.assertNotIn("まだ出さない下書き".encode(), a.stdout + a.stderr)

    def test_no_partial_output_on_error(self):
        for change in (
            "今日も俺、恥ずかしい姿いっぱい晒すよ？ " + self.encode("absent") + "\n俺の全てを見てくれ",
            "俺の全てを見てくれ\n" + self.source.splitlines()[0],
            "俺の全てを見てくれ\n俺の全てを見てくれ", "",
        ):
            with self.subTest(change=change):
                r = self.run_stage(self.source.replace("俺の全てを見てくれ", change))
                self.assertEqual((r.returncode, r.stdout), (2, b""))

    def test_literal_command_is_not_executed(self):
        payload = "俺の全てを見てくれ\n今日も俺、恥ずかしい姿いっぱい晒すよ？ missing"
        a = self.encode("a")
        r = self.run_stage("究極の個人情報だぜ？ "+a+" 偉勲！ "+self.encode(payload)
                           +"\n今日も俺、恥ずかしい姿いっぱい晒すよ？ "+a+"\n俺の全てを見てくれ")
        self.assertEqual((r.returncode, r.stdout), (0, (payload+"\n").encode()))

    def test_strict_schema_and_limits(self):
        for doc in ({**self.typed, "commit": 1},
                    {**self.typed, "version": True},
                    {**self.typed, "replay": [{"id": "clip-b", "count": True}]},
                    {**self.typed, "replay": [{"id": "clip-b", "count": 10001}]},
                    {**self.typed, "replay": [{"id": "clip-b", "count": 1, "spacing_ms": -1}]},
                    {**self.typed, "clips": self.typed["clips"] * 2},
                    {**self.typed, "replay": [{"id": "clip-b", "count": 1, "extra": 1}]}):
            r = self.run_stage(json.dumps(doc), "--json")
            self.assertEqual((r.returncode, r.stdout), (2, b""))

    def test_duplicate_key_and_mode_not_inferred(self):
        d = json.dumps(self.typed)
        for r in (self.run_stage(d, "--dry-run"),
                  self.run_stage(d.replace('"version": 1', '"version": 1, "version": 1'), "--json")):
            self.assertEqual((r.returncode, r.stdout), (2, b""))

    def test_plain_or_invented_syntax_and_invalid_bytes_are_rejected(self):
        for source in (self.source.replace("もっこり もっこり", "何度もリピートして見てくれ"),
                       self.source.replace("もっこり もっこり", "リプレイ"),
                       self.source.replace("もっこり もっこり", "もっこり  もっこり"),
                       self.source.replace("はぅ～", "はぅ〜", 1),
                       self.source.replace("偉勲！", "[", 1),
                       '# 私のコメント\n' + self.source,
                       'clip a "foo"\n---\n' + self.source,
                       '究極の個人情報だぜ？ '+self.encode("a")+' 偉勲！ '+self.bits("11111111")
                             +'\n俺の全てを見てくれ'):
            r = self.run_stage(source)
            self.assertEqual((r.returncode, r.stdout), (2, b""))

    def test_output_bytes_bounded_before_writing(self):
        a = self.encode("a")
        r = self.run_stage("究極の個人情報だぜ？ "+a+" 偉勲！ "+self.encode("x"*200)
                           +"\nもっこり もっこり "+a+" 偉勲！ "+self.bits(format(10000,"b"))
                           +"\n俺の全てを見てくれ")
        self.assertEqual((r.returncode, r.stdout), (2, b""))
