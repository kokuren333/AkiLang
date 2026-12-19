"""Exercise Stage through the actual Python CLI, against both forms."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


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
