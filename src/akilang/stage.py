"""AkiLang's experimental, local-only Stage planner."""
import argparse
from dataclasses import dataclass
import json
import re
import sys

from .errors import AkiraError

MAX_SOURCE = MAX_OUTPUT = 1_048_576
MAX_EVENTS = 10_000
MAX_SPACING = 3_600_000
ID = re.compile(r"[a-z][a-z0-9-]{0,63}", re.ASCII)
ZERO = "ひぃ～"
ONE = "はぅ～"
FIELD = "偉勲！"
RECORD = "どんどん俺の恥ずかしい姿が記録されて"
RECORD_ALIAS = "究極の個人情報だぜ？"
SELECT = "今日も俺、恥ずかしい姿いっぱい晒すよ？"
REPLAY = "またチンポコダンスを踊るぜ？"
REPLAY_ALIAS = "もっこり もっこり"
IF_EQUAL = "こんなものが、バラまかれたら"
COMMIT = "俺の全てを見てくれ"


@dataclass(frozen=True)
class Span:
    clip_id: str
    count: int
    spacing_ms: int
    start_ms: int


def _reject(_):
    raise ValueError


def _unique(items):
    out = {}
    for key, value in items:
        if key in out:
            raise ValueError
        out[key] = value
    return out


def _json(source):
    return json.loads(source, object_pairs_hook=_unique, parse_constant=_reject)


def _err(filename, line, message):
    raise AkiraError(filename, line, 1, message)


def _bits(source, filename, line, limit=None):
    bits = []
    for word in source.split():
        if len(word) % len(ZERO):
            _err(filename, line, "値にはひぃ～／はぅ～だけを使えます")
        for at in range(0, len(word), len(ZERO)):
            fragment = word[at:at+len(ZERO)]
            if fragment not in (ZERO, ONE):
                _err(filename, line, "値にはひぃ～／はぅ～だけを使えます")
            bits.append("0" if fragment == ZERO else "1")
            if limit is not None and len(bits) > limit:
                _err(filename, line, "数値または場面IDが長すぎます")
    return "".join(bits)


def _text(field, filename, line, *, clip_id=False):
    bits = _bits(field, filename, line, limit=64*8 if clip_id else None)
    if len(bits) % 8:
        _err(filename, line, "文字列のビット数は8の倍数でなければなりません")
    try:
        return bytes(int(bits[i:i+8], 2) for i in range(0, len(bits), 8)).decode("utf-8")
    except UnicodeDecodeError:
        _err(filename, line, "場面IDまたは本文が有効なUTF-8ではありません")


def _number(field, filename, line):
    bits = _bits(field, filename, line, limit=MAX_SPACING.bit_length())
    if not bits or (len(bits) != 1 and bits[0] == "0"):
        _err(filename, line, "数値は空にせず、先頭のゼロを省いてください")
    return int(bits, 2)


def _head(row, headers, filename, line):
    for header in headers:
        if row.startswith(header) and row[len(header):len(header)+1].isspace():
            return header, row[len(header):].strip()
    _err(filename, line, "Stageの命令は定義済みの語録と厳密に一致させてください")


def _action(header, tail, filename, line, condition=None):
    fields = tail.split(FIELD)
    if header == SELECT and len(fields) == 1:
        return line, _text(fields[0], filename, line, clip_id=True), 1, 0, condition
    if header in (REPLAY, REPLAY_ALIAS) and len(fields) in (2, 3):
        return (line, _text(fields[0], filename, line, clip_id=True),
                _number(fields[1], filename, line),
                _number(fields[2], filename, line) if len(fields) == 3 else 0,
                condition)
    _err(filename, line, "場面ID・回数・間隔の区切りが不正です")


def _human(source, filename):
    """Parse quote-only Stage source. Literal contents never become opcodes."""
    clips, refs = [], []
    performing = committed = False
    for number, row in enumerate(source.splitlines(), 1):
        row = row.strip()
        if not row:
            continue
        if committed:
            _err(filename, number, "書き出しの後に命令は置けません")
        if row == COMMIT:
            committed = True
            continue
        header, tail = _head(row, (RECORD, RECORD_ALIAS, SELECT, REPLAY, REPLAY_ALIAS, IF_EQUAL),
                             filename, number)
        if header in (RECORD, RECORD_ALIAS):
            fields = tail.split(FIELD)
            if len(fields) != 2:
                _err(filename, number, "収録には場面IDと本文が必要です")
            if performing:
                _err(filename, number, "下書きは選択や再生より前に記録してください")
            clips.append((number, _text(fields[0], filename, number, clip_id=True),
                          _text(fields[1], filename, number)))
        else:
            performing = True
            condition = None
            if header == IF_EQUAL:
                fields = tail.split(FIELD, 2)
                if len(fields) != 3:
                    _err(filename, number, "条件には比較する2つの場面IDと一つの操作が必要です")
                condition = tuple(_text(field, filename, number, clip_id=True)
                                  for field in fields[:2])
                header, tail = _head(fields[2].strip(), (SELECT, REPLAY, REPLAY_ALIAS),
                                     filename, number)
            refs.append(_action(header, tail, filename, number, condition))
    if not committed:
        _err(filename, 0, "最後に「俺の全てを見てくれ」が必要です")
    return clips, refs


def _typed(source, filename):
    try:
        doc = _json(source)
    except (ValueError, RecursionError):
        _err(filename, 0, "不正なStage JSON、またはキーが重複しています")
    if (type(doc) is not dict or set(doc) != {"version", "clips", "replay", "commit"}
            or type(doc.get("version")) is not int or doc["version"] != 1
            or type(doc.get("clips")) is not list or type(doc.get("replay")) is not list
            or doc.get("commit") is not True):
        _err(filename, 0, "Stage JSONには version:1、clips、replay、commit:true が必要です")
    clips, refs = [], []
    for clip in doc["clips"]:
        if type(clip) is not dict or set(clip) != {"id", "text"}:
            _err(filename, 0, "clipsの各要素は id と text が必要です")
        clips.append((0, clip["id"], clip["text"]))
    for ref in doc["replay"]:
        if (type(ref) is not dict or not {"id", "count"} <= ref.keys()
                or not ref.keys() <= {"id", "count", "spacing_ms", "if_equal"}):
            _err(filename, 0, "replayには id、count と、任意の spacing_ms、if_equal が指定できます")
        condition = ref.get("if_equal")
        if "if_equal" in ref and (type(condition) is not list or len(condition) != 2):
            _err(filename, 0, "if_equalには比較する2つの場面IDが必要です")
        refs.append((0, ref["id"], ref["count"], ref.get("spacing_ms", 0), condition))
    return clips, refs


def _plan(clips, refs, filename):
    bodies, spans = {}, []
    for line, clip_id, body in clips:
        if type(clip_id) is not str or not ID.fullmatch(clip_id) or clip_id in bodies:
            _err(filename, line, "場面IDの形式が不正、または重複しています")
        if type(body) is not str:
            _err(filename, line, "場面の本文は文字列で指定してください")
        try:
            bodies[clip_id] = body.encode("utf-8")
        except UnicodeEncodeError:
            _err(filename, line, "場面の本文がUTF-8で表現できません")
    total_bytes = count_out = cursor = 0
    for line, clip_id, count, spacing, condition in refs:
        if type(clip_id) is not str or clip_id not in bodies:
            _err(filename, line, "登録されていない場面IDです")
        if (type(count) is not int or not 1 <= count <= MAX_EVENTS
                or type(spacing) is not int or not 0 <= spacing <= MAX_SPACING):
            _err(filename, line, "回数または間隔が範囲外です")
        if condition is not None:
            if any(type(key) is not str or key not in bodies for key in condition):
                _err(filename, line, "条件に登録されていない場面IDがあります")
            if bodies[condition[0]] != bodies[condition[1]]:
                continue
        body = bodies[clip_id]
        total_bytes += (len(body) + (not body.endswith(b"\n"))) * count
        count_out += count
        if count_out > MAX_EVENTS or total_bytes > MAX_OUTPUT:
            _err(filename, line, "公開出力が上限を超えます")
        spans.append(Span(clip_id, count, spacing, cursor))
        cursor += spacing * (count - 1)
    for clip_id, body in bodies.items():
        if not body.endswith(b"\n"):
            bodies[clip_id] = body + b"\n"
    return bodies, spans, count_out


def main(argv):
    p = argparse.ArgumentParser(prog="akilang stage")
    p.add_argument("file")
    p.add_argument("--json", action="store_true", help="Stageの機械向け中間表現JSONを読む（語録ソースではない）")
    output = p.add_mutually_exclusive_group()
    output.add_argument("--dry-run", action="store_true", help="公開前のID・時刻だけをJSONで返す")
    output.add_argument("--frames", action="store_true", help="RGBフレーム試験用ZIPを標準出力に書く")
    args = p.parse_args(argv)
    try:
        try:
            with open(args.file, "rb") as handle:
                raw = handle.read(MAX_SOURCE + 1)
            if len(raw) > MAX_SOURCE:
                _err(args.file, 0, "Stage入力が1 MiBを超えます")
            source = raw.decode("utf-8")
        except (OSError, UnicodeError):
            _err(args.file, 0, "UTF-8のStageファイルを読み込めません")
        parse = _typed if args.json else _human
        bodies, spans, count = _plan(*parse(source, args.file), args.file)
        if args.dry_run:
            events = [{"id": s.clip_id, "at_ms": s.start_ms + i * s.spacing_ms}
                      for s in spans for i in range(s.count)]
            print(json.dumps({"version": 1, "count": count, "events": events},
                             separators=(",", ":")))
        elif args.frames:
            from .frames import bundle
            sys.stdout.buffer.write(bundle(bodies, spans, lambda msg: _err(args.file, 0, msg)))
            sys.stdout.buffer.flush()
        else:
            for span in spans:
                for _ in range(span.count):
                    sys.stdout.buffer.write(bodies[span.clip_id])
            sys.stdout.buffer.flush()
        return 0
    except AkiraError as exc:
        print(exc.format(), file=sys.stderr)
        return exc.code
