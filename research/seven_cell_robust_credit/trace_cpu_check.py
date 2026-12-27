"""Recompute binary predictions with scalar indexing and exact score tests."""
import base64
import hashlib
import json
import math
from pathlib import Path
import struct

ROOT=Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check(ok):
    if not ok:
        raise ValueError("paired memory receipt mismatch")


def passes(values):
    n=len(values)
    s=sum(values)
    t=sum(v*v for v in values)
    # 48 independent nuisance blocks. Each gain is an integer divided by 8.
    return 10*s>8*n and 4*(n-1)*s*s>49*(n*t-s*s)


def independent(raw):
    check(len(raw)==46080)
    def calls(method,r,b,q):
        offset=4*(((method*3+r)*60+b)*2+q)
        data=struct.unpack_from("<4f",raw,offset*4)
        check(all(map(math.isfinite,data)))
        # Ordered lexicographically by (first, second) in {-1,+1} squared,
        # with the second sign varying fastest.
        return tuple((score>0)==bool(i & (2 if q==0 else 1))
                     for i,score in enumerate(data))
    out=[]
    for i in range(8):
        valid=[sum(sum(calls(i,r,b,q)) for b in range(12) for q in (0,1))
               for r in (0,1,2)]
        chosen=max(range(3),key=lambda j:(valid[j],j))
        bits=[[calls(i,chosen,b,q) for q in (0,1)] for b in range(12,60)]
        per_key=[sum(sum(block[q]) for block in bits) for q in (0,1)]
        hits=[sum(sum(z) for z in row) for row in bits]
        out.append(dict(correct=sum(hits),per_key=per_key,validation=valid,
                        lambda_index=chosen,blocks=hits,vector=[v for block in bits for q in block for v in q]))
    check(out[1]["blocks"]==[4]*48)
    compare=[sum(u!=v for u,v in zip(r["vector"],out[4]["vector"],strict=True)) for r in out]
    diffs=[u-v for u,v in zip(out[6]["blocks"],out[5]["blocks"],strict=True)]
    for item in out:
        del item["blocks"],item["vector"]
    return out,compare,passes(diffs)


def run():
    from trace_gap_panel import panel,scores
    read=lambda name:(ROOT/name).read_bytes()
    cfg=json.loads(read("trace_gap_lock.json"))
    device=json.loads(read("trace_cpu_device.json"))
    log=json.loads(read("trace_cpu_files.json"))
    check(cfg["panel"]==panel()==device["inputs"])
    check(sha(read("trace_gap_panel.py"))==cfg["panel_sha256"])
    check(sha(read("trace_gap_forward.py"))==cfg["worker_sha256"])
    for n,s in cfg["common"].items():
        check(sha(read(n))==s)
    check(device["device"]=="cpu" and device["code"]==sha(read("trace_cpu.py")))
    check(log["device"]=="cpu" and log["measured"] and set(log["files"])=={"scores.bin","steps.bin","device.json"})
    pieces=[]
    records=[]
    for i,key in enumerate(("0.1B","0.5B","1B")):
        entry=device["models"][key]
        pin=cfg["models"][key]
        check(entry["payloads"]==pin["payloads"] and entry["parameters"]==pin["scalars"])
        check(entry["device"]=="cpu" and min(entry["setup_ns"],entry["measure_ns"])>0)
        check(len(entry["probes"])==4)
        for j,t in enumerate((4,32,64,128)):
            v=entry["probes"][j]
            raw=base64.b64decode(read(f"cpu_scores_{i}_{t}.b64").strip(),validate=True)
            check(v["gap"]==t and v["sha256"]==sha(raw) and len(v["features"])==8)
            check(0<=v["min_exp"]<=v["max_exp"]<=t+1)
            pieces.append(raw)
            records.append(independent(raw))
    full=b"".join(pieces)
    check(sha(full)==device["sha256"] and device["bytes"]==len(full))
    files=log["files"]
    for n,v in (("scores.bin",full),("device.json",read("trace_cpu_device.json"))):
        check(files[n]["sha256"]==sha(v) and files[n]["bytes"]==len(v))
    check(files["steps.bin"]["sha256"]==device["path_sha256"])
    out=scores(full)
    for key,series in out.items():
        for pos,r in enumerate(series):
            arms,diff,passed=records.pop(0)
            for i,item in enumerate(arms):
                check(all(r[k][i]==v for k,v in item.items()))
            check(r["improves"]==passed and r["different_from_homogeneous"]==diff)
            check(r["useful"]==(arms[6]["correct"]>=308) and r["reproduces"]==(diff[6]<=4))
            e=device["models"][key]["probes"][pos]
            r["within_bound"]=max(e["max_error"],e["plain_error"])<=125/(1<<31)+1e-12
    check(not records)
    return out


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":"),allow_nan=False))
