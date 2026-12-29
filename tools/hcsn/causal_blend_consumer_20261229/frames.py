"""Reconstruct sealed panel outputs. Use the first three distinct eight-bit prefixes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
os.environ["OPENBLAS_NUM_THREADS"]="1"
sys.dont_write_bytecode=True
import numpy as np
HERE=Path(__file__).resolve().parent
BLEND=HERE.with_name("causal_risk_blend_20261229")
sys.path.insert(0,str(BLEND))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def need(x,msg):
    if not x:
        raise ValueError(msg)


index=(BLEND/"SHA256SUMS").read_bytes()
need(sha(index)=="4ae8ed68ba8aeae977038e2a3e2f4bc3a0092dc44d37a0c6cb952f89804b9041","blend archive")
for line in index.decode().splitlines():
    pin,name=line.split("  ")
    need(sha((BLEND/name).read_bytes())==pin,name)
import compare_heads as c
from supplement import STEM,RISK,WIDTH,native,Stem


def sources():
    c.sources()
    rows=json.loads((STEM/"panel.json").read_bytes())
    held=json.loads((STEM/"reserve.json").read_bytes())
    raw=json.loads((RISK/"public_panel.json").read_bytes())
    old={(r["repo"],r["workflow"]) for r in held+raw}
    used={k for r in raw for k in r["run_ids"]}|{e[1] for r in held for e in r["events"]}
    choices=[]
    unique=set()
    for i,r in enumerate(rows):
        if (r["repo"],r["workflow"]) in old or any(e[1] in used for e in r["events"]):
            continue
        key=tuple(e[2] for e in r["events"][:8])
        if key not in unique:
            unique.add(key)
            choices.append(i)
        if len(choices)==3:
            break
    need(len(choices)==3,"three disjoint workflows")
    return rows,choices


def run(name):
    rows,choices=sources()
    x=np.zeros((len(rows),15,32),"f")
    x[:,:,0]=2*np.array([[e[2] for e in r["events"][:15]] for r in rows])-1
    path=STEM/"results"/name
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        engine=native.Native(tmp)
        start=time.monotonic()
        model=Stem.load(path/"weights.npz")
        fields=json.loads((path/"manifest.json").read_bytes())
        need(model.materialize()==fields,"model")
        h,_=model.run(x,native=engine)
        scores=model.predict(h).reshape(len(rows),15,28)
        seconds=time.monotonic()-start
        with np.load(path/"panel.npz",allow_pickle=False) as a:
            need(np.array_equal(scores[:,:,8].astype(float),a["model"]), "archived PRED")
        subset=np.ascontiguousarray(scores[choices,:9],dtype=">f4")
        need(np.isfinite(subset).all() and np.max(abs(subset))<=8 and
             np.all((0<=subset[:,:,8]) & (subset[:,:,8]<=1)), "output range")
        wire=subset.tobytes()
        meta=dict(name=name, selected_workflows=choices, full_score_check=63*15,
                  held_against_both_evaluation_panels=True,
                  archived_predictions_sha256=sha((path/"panel.npz").read_bytes()),
                  f32_model=fields["sha256"], frame_sha256=sha(wire), next_request_frames=18,
                  source_task_frames=9, native=engine.report, seconds=seconds, gpu=False,
                  backprop_steps=0, optimizer_steps=0)
        return wire,meta


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--new",type=Path,required=True)
    a=p.parse_args()
    a.new.mkdir(mode=0o700,exist_ok=False)
    for name in WIDTH:
        wire,report=run(name)
        with (a.new/(name+".hex")).open("x") as f: print(wire.hex(),file=f)
        with (a.new/(name+".json")).open("x") as f: print(json.dumps(report,indent=2),file=f)
        print(report,flush=True)
