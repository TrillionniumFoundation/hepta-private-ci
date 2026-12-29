"""Compare paired optimizer continuation and weight-only controls."""
from pathlib import Path
import base64
import hashlib
import json
import math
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
    old=get("../work539/control539.b64")
    new=get("control544.b64")
    need(old["phase"]==new["phase"]=="complete" and new["schema"]=="P544-control-v1","finish")
    need(hashlib.sha256((ROOT/"control544.py").read_bytes()).hexdigest()=="2ebedb0e7cbeaf2b9e73e49356db1aacfe12c98713f530835042b8110a23a75c","protocol")
    need(old["source"]==new["source"] and old["chapters"]==new["chapters"],"data")
    rows=[]
    for seed,a,b in zip(SEEDS,old["runs"],new["runs"],strict=True):
        need(b["seed"]==seed and stable(a)==stable({k:v for k,v in b.items() if k!="follow"}),"training")
        ref=b["ladder"]
        need(ref=={k:v for k,v in a["ladder"].items() if k!="transfer"},"prior endpoints")
        f=b["follow"]
        need(f["updates"]==100 and f["targets"]==51200 and len(bytes.fromhex(f["feed"]))==32,"follow")
        arms=f["arms"]
        need(set(arms)=={"keep","reopen","exact_reset","preview_reset"},"plan")
        need(arms["keep"]==arms["reopen"],"same continuation")
        k=arms["keep"][1]
        size=k[0][2][1]
        need(size==2*ref["raw"]+11*4,"moments plus tensor step counters")
        for name,(digest,trace) in arms.items():
            need(len(bytes.fromhex(digest))==32 and [x[0] for x in trace]==[0,1,25,100],"trace")
            p=ref["stages"][2 if name=="preview_reset" else -1]
            need(trace[0][1]==p["digest"] and trace[0][3:]==p["loss"],"initial")
            for step,w,(m,n),val,test in trace:
                need(len(bytes.fromhex(w))==len(bytes.fromhex(m))==32 and
                     all(math.isfinite(x) and x>0 for x in (val,test)),"observations")
                expected=0 if step==0 and name.endswith("_reset") else size
                need(expected==n,"state cost")
        def diff(x,y):
            return [[r[0],r[1]==s[1],r[3]-s[3],r[4]-s[4]]
                for r,s in zip(arms[x][1],arms[y][1],strict=True)]
        rows.append(dict(seed=seed,raw=ref["raw"],optimizer=size,preview=ref["stages"][2]["wire"],
            complete=ref["stages"][-1]["wire"],control_loss=[z[3:] for z in k],
            reset_minus_restore=diff("exact_reset","reopen"),prefix_minus_reset=diff("preview_reset","exact_reset"),
            prefix_minus_restore=diff("preview_reset","reopen"),resume_equal=True))
    need(len({a["follow"]["feed"] for a in new["runs"]})==3,"distinct seeds")
    totals={k:sum(x[k] for x in rows) for k in ("optimizer","raw","preview","complete")}
    totals.update(steps=1200,targets=614400,arms=12,matched_restarts=3)
    return dict(rows=rows,totals=totals,scope="same process, new objects, controlled GRU32",
                exact_endpoints_seen_before=True,production=False)


if __name__=="__main__":
    print(json.dumps(verify(),sort_keys=True,indent=2))
