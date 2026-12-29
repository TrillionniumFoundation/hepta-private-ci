"""Check independent readers against the earlier continuous optimizer trace."""
from pathlib import Path
import base64
import hashlib
import json
import ast
import zlib

ROOT=Path(__file__).resolve().parent
SEEDS=[2963,2965,2967]
BITS=[0,4,8,12,16,23]


def need(x,what):
    if not x:
        raise ValueError(what)


def get(n):
    p=ROOT/n
    if not p.exists():
        p=ROOT/Path(n).name
    b=p.read_bytes()
    return json.loads(zlib.decompress(base64.b64decode(b.strip(),validate=True)))


def stable(r):
    return {k:v for k,v in r.items() if k not in ('wall','cpu','cpu_ns','wall_ns','ladder')}



def verify():
    prev=get("../work544/control544.b64")
    now=get("control547.b64")
    dispatch=json.loads((ROOT/"dispatch547.json").read_bytes())
    def sh(v):
        return hashlib.sha256(v).hexdigest()
    script=(ROOT/"control547.py").read_bytes()
    receipt=(ROOT/"control547.b64").read_bytes()
    need(sh(script)==dispatch["source"] and sh(receipt)==dispatch["artifact"],"job inputs")
    need([p["state"] for p in dispatch["phases"]]==["PLANNED","REMOTE_TERMINAL","COLLECTED"],"collection")
    child,=[ast.literal_eval(n.value) for n in ast.parse(script).body
            if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=="CHILD"]
    need(sh(child.encode())==now["child_sha"],"worker")
    need(now["schema"]=="P547-v1" and prev["phase"]==now["phase"]=="complete","finish")
    need(prev["source"]==now["source"] and prev["chapters"]==now["chapters"],"data")
    need(now["exit_codes"]==[0,0,0] and all(x>0 for x in now["elapsed_ns"]) and now["repeated"],"independent repeat")
    need(all(now["saved"][k]==now["restored"][k] for k in ("python","torch","numpy")),"runtime")
    rows=[]
    for seed,a,b,r in zip(SEEDS,prev["runs"],now["saved"]["result"],now["restored"]["result"],strict=True):
        target=a["follow"]
        need(a["seed"]==seed and r["feed"]==target["feed"] and r["sampler"]==b["sampler"],"next inputs")
        need(r["arm"]==target["arms"]["keep"]==target["arms"]["reopen"],"paired traces")
        need(b["weight"]==a["ladder"]["target"]==r["arm"][1][0][1],"exact initial")
        need(all(len(bytes.fromhex(b[k]))==32 for k in ["packet","weight","adam","rng","sampler"]),"digests")
        sizes=b["attempts"]
        need(len(sizes)==3 and all(len(x)==3 and all(v>0 for v in x) for x in sizes),"codec comparison")
        need([x.index(min(x)) for x in sizes]==b["chosen"],"unbiased minimum")
        need(sizes[0][0]==a["ladder"]["raw"] and sizes[1][0]==r["arm"][1][0][2][1],"checkpoint")
        total=sum(min(x) for x in sizes)
        need(total+b["header"]==b["size"],"wire bytes")
        rows.append(dict(seed=seed,raw_weights=sizes[0][0],raw_adam=sizes[1][0],raw_cpu_rng=sizes[2][0],
            encoded_weights=min(sizes[0]),encoded_adam=min(sizes[1]),encoded_cpu_rng=min(sizes[2]),
            original_bytes=sum(x[0] for x in sizes),zlib=sum(x[1] for x in sizes),shuffled=sum(x[2] for x in sizes),
            selected=total,metadata=b["header"],packet=b["size"],codec=b["chosen"],prior_preview=a["ladder"]["stages"][2]["wire"],
            exact_updates=100,targets=51200))
    totals={k:sum(r[k] for r in rows) for k in rows[0] if k not in ("seed","codec")}
    totals["body_drop"]=1-totals["selected"]/totals["original_bytes"]
    totals["full_drop_with_same_header"]=1-totals["packet"]/(totals["original_bytes"]+totals["metadata"])
    return dict(rows=rows,totals=totals,readers=2,checkpoint_comparisons=24,elapsed_ns=now["elapsed_ns"],
                environment_equal_to_previous=all(now["saved"][k]==prev[k] for k in ("python","torch","numpy")),
                unit="one set of 3 snapshots, 100 updates per seed per reader",independent_operators=False)


if __name__=="__main__":
    print(json.dumps(verify(),sort_keys=True,indent=2))
