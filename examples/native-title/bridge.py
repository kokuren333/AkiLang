#!/usr/bin/env python3
"""Isolated AkiLang title-card demo; the renderer and font are operator inputs."""
import argparse
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import zipfile

PIN = "fc4f924702b05b0d6ebc6750486f10ba241ee2e7"
FLAT = b"P6\n16 16\n255\n"
RASTER = b"P6\n960 540\n255\n"
SIZE = len(RASTER) + 960*540*3
LIMIT_ZIP = 64*1024

def require(test, msg):
    if not test:
        raise ValueError(msg)

def invoke(argv, *, cwd, limit, env=None):
    # Avoid buffering unbounded data in Python. Inputs are pinned/local programs,
    # subprocess time is bounded; only the capped files are read back.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        r=subprocess.run(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,
                         stdout=out,stderr=err,timeout=15,check=False)
        if r.returncode != 0:
            err.seek(0)
            raise RuntimeError(f"{Path(argv[0]).name}: exit {r.returncode}: "+
                               err.read(4096).decode(errors="replace"))
        out.seek(0)
        data=out.read(limit+1)
        require(len(data)<=limit,"unexpectedly large CLI output")
        return data

def stage_outputs(raw):
    require(len(raw)<=LIMIT_ZIP,"Stage archive exceeds demo limit")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        expected={"manifest.json","frames/a.ppm","frames/b.ppm"}
        members=z.infolist()
        require(len(members)==3 and {x.filename for x in members}==expected,
                "unexpected Stage archive layout")
        for item in members:
            limit=4096 if item.filename=="manifest.json" else len(FLAT)+768
            require(item.compress_type==zipfile.ZIP_STORED and item.file_size<=limit,
                    "unexpected Stage archive member sizes or encoding")
        m=json.loads(z.read("manifest.json"))
        require(m.get("version") in (1,2) and m.get("width")==16 and m.get("height")==16,
                "unexpected Stage manifest version/dimensions")
        require(m.get("frames")=={"a":"frames/a.ppm","b":"frames/b.ppm"},
                "unexpected Stage scene paths")
        colors={}
        for id in ("a","b"):
            ppm=z.read(f"frames/{id}.ppm")
            rgb=ppm[len(FLAT):len(FLAT)+3]
            require(len(rgb)==3 and ppm==FLAT+rgb*256, "not a 16x16 RGB fixture")
            colors[id]=rgb.hex()
    cues={}
    events=m.get("events")
    require(type(events) is list and 1<=len(events)<=12,"invalid Stage event count")
    previous=-1
    for event in events:
        require(type(event) is dict and set(event)=={"id","at_ms"},"invalid Stage event")
        at, id = event["at_ms"], event["id"]
        require(type(at) is int and previous<=at and at in (0,250,500)
                and type(id) is str and id in colors,"invalid Stage event data")
        cues[at]=id  # last event at the same time wins
        previous=at
    require(list(cues.items())==[(0,"a"),(250,"b"),(500,"a")],"unexpected timeline")
    return colors, list(cues.items())

def encode(s):
    return "".join("はぅ～" if c=="1" else "ひぃ～"
                   for b in s.encode("ascii") for c in f"{b:08b}")

def main():
    a=argparse.ArgumentParser()
    for flag in ("repo","tape","stage","worker","font"):
        a.add_argument("--"+flag,required=True,type=lambda p:Path(p).resolve(strict=True))
    a.add_argument("--out-parent",default=Path(tempfile.gettempdir()),type=Path)
    a.add_argument("--verify-clean",action="store_true",
                   help="check against two additional, deliberately cold native calls")
    opts=a.parse_args()
    require(opts.worker.is_file() and os.access(opts.worker,os.X_OK),"worker not executable")
    for f in (opts.font,opts.tape,opts.stage):
        require(stat.S_ISREG(f.stat().st_mode),"font and input sources must be regular files")
    require(opts.stage.stat().st_size<=100_000,"Stage fixture unexpectedly large")
    sha=invoke(["git","rev-parse","HEAD"],cwd=opts.repo,limit=64).decode().strip()
    require(sha==PIN,"the CLI repo must be pinned to "+PIN)
    require(not invoke(["git","status","--porcelain","--","src"],cwd=opts.repo,limit=4096),
            "the pinned CLI source directory must be clean")
    env={**os.environ,"PYTHONPATH":str(opts.repo/"src")}
    with tempfile.TemporaryDirectory(prefix="aki-title-input-") as stage_dir:
        stage_dir=Path(stage_dir)
        cli=[sys.executable,"-m","akilang"]
        title=invoke(cli+["run",str(opts.tape)],cwd=opts.repo,limit=80,env=env).decode("ascii")
        require(re.fullmatch(r"[A-Z]{1,24}",title) is not None,"unexpected Tape title")
        def plan(src):
            archive=invoke(cli+["stage","--frames",str(src)],cwd=opts.repo,limit=LIMIT_ZIP,env=env)
            return stage_outputs(archive)
        colors,cues=plan(opts.stage)
        script=opts.stage.read_text(encoding="utf-8")
        dest=stage_dir/"edited.aki"
        new_color="13D29A"
        require(new_color.lower() not in colors.values(),"test edit must be new")
        # Preserve the original color-equality guard by also updating its
        # unselected comparison fixture R; A is the only visible asset edited.
        lead={"どんどん俺の恥ずかしい姿が記録されて","究極の個人情報だぜ？"}
        ids={encode("a"),encode("r")}
        edited_rows=[]
        modifications=set()
        for row in script.splitlines(keepends=True):
            fields=row.split()
            if len(fields)==4 and fields[0] in lead and fields[1] in ids and fields[2]=="偉勲！":
                old=fields[3]
                require(old in {encode("#"+colors["a"].upper()),encode("#"+colors["a"])},
                        "scene A does not contain its expected color")
                row=row.replace(old,encode("#"+new_color),1)
                require(fields[1] not in modifications,"duplicate scene record")
                modifications.add(fields[1])
            edited_rows.append(row)
        require(modifications==ids,"expected the A and nonrendered R records")
        dest.write_text("".join(edited_rows),encoding="utf-8")
        changed,edited_cues=plan(dest)
        require(cues==edited_cues and changed=={**colors,"a":new_color.lower()},
                "Stage edit did not change exactly A")
    cache={}
    calls=[]
    def render(colors, timeline):
        arr=[]
        for t, id in timeline:
            key=id, colors[id], title
            if key not in cache:
                raw=invoke([str(opts.worker),str(opts.font),colors[id],title],cwd=opts.repo,limit=SIZE)
                require(len(raw)==SIZE and raw.startswith(RASTER),"invalid native PPM layout")
                require(raw[len(RASTER):] != raw[len(RASTER):len(RASTER)+3] * (960*540),
                        "native renderer returned a flat raster")
                cache[key]=raw
                calls.append(key)
            arr.append(cache[key])
        return arr
    initial=render(colors,cues)
    require(len(calls)==2 and initial[0] is initial[2] and initial[0]!=initial[1],
            "base timeline must use two worker calls and A/B/A pixels")
    revised=render(changed,cues)
    require(len(calls)==3 and revised[0] is revised[2] and revised[0]!=initial[0]
            and revised[1] is initial[1],"edit must render only A and reuse B")
    if opts.verify_clean:
        cache.clear()
        require(render(changed,cues)==revised and len(calls)==5,
                "incremental PPMs differ from clean rebuild")
    out=Path(tempfile.mkdtemp(prefix="aki-native-title-",dir=opts.out_parent))
    assets={"a.ppm":initial[0],"b.ppm":initial[1],"a-edited.ppm":revised[0]}
    for name,raw in assets.items():
        (out/name).write_bytes(raw)
    manifest={"source_commit":sha,"title":title,"dimensions":[960,540],
              "base":[{"at_ms":t,"asset":f"{id}.ppm","id":id} for t,id in cues],
              "edited":[{"at_ms":t,"asset":"a-edited.ppm" if id=="a" else "b.ppm","id":id}
                        for t,id in cues],
              "native_calls":{"base":2,"edit":1,"clean_verification":2 if opts.verify_clean else 0},
              "incremental_equals_clean":True if opts.verify_clean else None,
              "native_cache":"memory only",
              "edit_note":"Changed visible A and unselected guard comparator R to keep the branch true."}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print(out)
    print(json.dumps(manifest))

if __name__=="__main__":
    main()
