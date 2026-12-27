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
        raise ValueError("delayed memory receipt mismatch")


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
                        lambda_index=chosen,correct_per_block=hits))
    check(out[0]["correct_per_block"]==[4]*48)
    arm=out[5]["correct_per_block"]
    mem=out[1]["correct_per_block"]
    return out,passes([v-4 for v in arm]) and passes([v-w for v,w in zip(arm,mem,strict=True)])


def run():
    from fork_panel import panel,scores
    def read(n):
        return (ROOT/n).read_bytes()
    cfg=json.loads(read("fork_lock.json"))
    device=json.loads(read("fork_device.json"))
    log=json.loads(read("fork_receipt.json"))
    check(cfg["panel"]==panel()==device["inputs"])
    check(sha(read("fork_panel.py"))==cfg["panel_sha256"])
    check(sha(read("fork_forward.py"))==cfg["worker_sha256"])
    check(log["submissions"]==1 and log["run_source"]==log["source"])
    check(log["outcome"]["compute_succeeded"] and log["release"]=="released" and log["stopped"])
    check(not log["missing"] and log["request"]=="T4" and "T4" in device["gpu"] and not device["tf32"])
    cards=[]
    digest=[]
    for i,key in enumerate(("0.1B","0.5B","1B")):
        record=device["models"][key]
        pin=cfg["models"][key]
        check(record["payloads"]==pin["payloads"] and record["parameters"]==pin["scalars"])
        check(record["device"].startswith("cuda") and record["peak_bytes"]>0)
        check(len(record["probes"])==4)
        for j,t in enumerate((0,4,12,32)):
            part=base64.b64decode(read(f"fork_{i}_{t}.b64").strip(),validate=True)
            probe=record["probes"][j]
            check(probe["delay"]==t and probe["sha256"]==sha(part))
            cards.append(part)
            digest.append(independent(part))
    full=b"".join(cards)
    check(len(full)==device["bytes"] and sha(full)==device["sha256"])
    files={"fork_scores.bin":full,"fork_device.json":read("fork_device.json")}
    for entry in log["artifacts"]:
        v=files.pop(entry["name"])
        check(entry["bytes"]==len(v) and entry["sha256"]==sha(v))
    check(not files)
    result=scores(full)
    for rows in result.values():
        for case in rows:
            arms,status=digest.pop(0)
            check(case["passes"]==status)
            for i,item in enumerate(arms):
                check(all(case[k][i]==v for k,v in item.items()))
    check(not digest)
    return result


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":"),allow_nan=False))
