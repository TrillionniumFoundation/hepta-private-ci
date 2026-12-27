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
        contrasts=[]
        for b in range(12,60):
            for q in (0,1):
                offset=4*(((i*3+chosen)*60+b)*2+q)
                a,c,d,e=struct.unpack_from("<4f",raw,offset*4)
                # Check the four sufficient inequalities independently by
                # recomputing all signed margins from the four corners.
                first=(-a-c+d+e)/4
                second=(-a+c-d+e)/4
                target,other=(first,second) if q==0 else (second,first)
                bias=(a+c+d+e)/4
                cross=(a-c-d+e)/4
                if target>abs(bias)+abs(other)+abs(cross):
                    check(all(calls(i,chosen,b,q)))
                contrasts.append((bias,target,other,cross))
        metrics=dict(rms=[math.sqrt(math.fsum(v*v for v in col)/96)
                          for col in zip(*contrasts,strict=True)],
                     target_mean=math.fsum(z[1] for z in contrasts)/96,
                     oriented=sum(z[1]>0 for z in contrasts),
                     certified=sum(t>abs(a)+abs(o)+abs(d) for a,t,o,d in contrasts))
        out.append(dict(correct=sum(hits),per_key=per_key,validation=valid,
                        lambda_index=chosen,components=metrics,blocks=hits))
    check(out[0]["blocks"]==[4]*48)
    check(out[2]["blocks"]==[4]*48)
    primary=out[4]["blocks"]
    status=sum(primary)>=308 and all(
        passes([v-w for v,w in zip(primary,out[j]["blocks"],strict=True)]) for j in (0,1,3))
    return out,status


def run():
    from prefix_panel import panel,score
    def read(n):
        return (ROOT/n).read_bytes()
    cfg=json.loads(read("prefix_lock.json"))
    device=json.loads(read("prefix_device.json"))
    log=json.loads(read("prefix_receipt.json"))
    check(cfg["panel"]==panel()==device["inputs"])
    check(sha(read("prefix_panel.py"))==cfg["panel_sha256"])
    check(sha(read("prefix_forward.py"))==cfg["worker_sha256"])
    for name,value in cfg["common"].items():
        check(sha(read(name))==value)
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
            part=base64.b64decode(read(f"prefix_{i}_{t}.b64").strip(),validate=True)
            probe=record["probes"][j]
            check(probe["gap"]==t and probe["sha256"]==sha(part))
            check(probe["pairs"]==672 and probe["steps"]==t+3)
            check(len(probe["actual"])==len(probe["shadow"])==8)
            check(probe["actual"][0]==probe["shadow"][0])
            check(probe["full_forward_ns"]>0)
            w=pin["width"]
            check(probe["widths"]==[32,2*w,2*w,2*w,2*w,4*w,2*w,4])
            cards.append(part)
            digest.append(independent(part))
    full=b"".join(cards)
    check(len(full)==device["bytes"] and sha(full)==device["sha256"])
    files={"prefix_scores.bin":full,"prefix_device.json":read("prefix_device.json")}
    for entry in log["artifacts"]:
        v=files.pop(entry["name"])
        check(entry["bytes"]==len(v) and entry["sha256"]==sha(v))
    check(not files)
    result=score(full)
    for rows in result.values():
        for case in rows:
            arms,status=digest.pop(0)
            check(case["passed"]==status)
            for i,item in enumerate(arms):
                ref=item.pop("components")
                item.pop("blocks")
                direct=case["contrasts"][i]
                check(all(case[k][i]==v for k,v in item.items()))
                check(ref["oriented"]==direct["oriented"] and ref["certified"]==direct["certified"])
                check(math.isclose(ref["target_mean"],direct["target_mean"],rel_tol=1e-12,abs_tol=1e-14))
                for p,q in zip(ref["rms"],direct["rms"],strict=True):
                    check(math.isclose(p,q,rel_tol=1e-12,abs_tol=1e-14))
    check(not digest)
    return result


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True,separators=(",",":"),allow_nan=False))
