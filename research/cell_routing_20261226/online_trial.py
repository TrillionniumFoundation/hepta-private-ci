"""Score a chronological window, preserving paired expert states and observations."""
from collections import Counter
from math import fsum
from pathlib import Path
from struct import unpack
import json
import sys

from block_calibration import project
from context_reference import scores
from histogram_link import partition,source
from histogram_mix import blend,readback,states
from histogram_mix_report import SCOPE
from histogram_worker import SEEDS,SIZE,sha
from massive_panel import body,digest,require
from online_router import LABELS,Stream
from online_window import LANGS

PANEL="33be19534589ab6abcd0bafd7aadf3215125da26effb737eaa45a9ac0d568d81"
MERGED="655cdad50f3ade48d9ce69fbe71360eac626df9c3a57706dd76eab5a67b997f8"


def grid(src,folder):
    plan,parts=partition(src,96,2)
    require(plan.scope==SCOPE,"split")
    logs=[json.loads((folder/f"worker{i}.json").read_bytes()) for i in (0,1)]
    readback(logs,SCOPE)
    arms=[states(v,folder/f"model{i}.bin") for i,v in enumerate(logs)]
    history=json.loads((folder/"histogram_mix.json").read_bytes())
    require([r["seed"] for r in history]==list(SEEDS),"merged sequence")
    raw=(folder/"joint.bin").read_bytes()
    require(sha(raw)==MERGED and len(raw)==len(SEEDS)*SIZE,"merged weights")
    center={}
    for i,r in enumerate(history):
        data=raw[i*SIZE:(i+1)*SIZE]
        require(sha(data)==r["merged"],"merged model")
        center[r["seed"]]=unpack("<672d",data)
    support=[Counter((a,b) for a,b,y in z) for z in parts]
    out={"joint":{},"split":{}}
    for a in LABELS:
        for b in LABELS:
            p=(a,b)
            n,m=(z[p] for z in support)
            beta=(m+1)/(n+m+2)
            def dist(w):
                return project(scores(w,28,8,a,b))
            def avg(v):
                return [fsum(z[j] for z in v)/len(v) for j in LABELS]
            out["split"][p]=avg([blend(dist(arms[0][i]),dist(arms[1][i]),beta) for i in SEEDS])
            out["joint"][p]=avg([dist(center[i]) for i in SEEDS])
    return parts[0]+parts[1],out


def compare(src,folder,window,manifest):
    require(sha(manifest.read_bytes())==PANEL,"manifest")
    train,grids=grid(src,folder)
    data=json.loads(window.read_bytes())
    details=json.loads(manifest.read_bytes())["aligned"]
    require(set(details)==set(data)==set(LANGS),"languages")
    output={}
    for lang in LANGS:
        d=details[lang]
        require(d["texts"]==digest(data[lang]) and d["rows"]==len(data[lang]),"sources")
        exp=Stream(train,grids)
        for text in data[lang]:
            exp.request(text)
        s=exp.score()
        require((s["events"],s["starts"])==(d["events"],d["starts"]),"event accounting")
        output[lang]=s
        print(lang,d["rows"],d["events"],d["starts"],s["passed"],file=sys.stderr,flush=True)
    return dict(window=PANEL,train=digest(train),seeds=list(SEEDS),joint=MERGED,
                grids={k:digest(sorted(z.items())) for k,z in grids.items()},results=output,
                passed=all(s["passed"] for s in output.values()))


if __name__=="__main__":
    sys.stdout.buffer.write(body(compare(source(sys.argv[1]),*map(Path,sys.argv[2:])))+b"\n")
