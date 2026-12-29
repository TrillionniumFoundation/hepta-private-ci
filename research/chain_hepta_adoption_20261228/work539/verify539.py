"""Reconcile staged delivery with frozen criteria and P519 endpoint identities."""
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



def check(public):
    file="control" if public else "layers"
    old=get("../work535/"+file+"535.b64")
    new=get(file+"539.b64")
    need(new["phase"]==old["phase"]=="complete","completion")
    key="runs" if public else "seeds"
    need([r["seed"] for r in new[key]]==SEEDS,"seeds")
    need([stable(r) for r in old[key]]==[stable(r) for r in new[key]],"training trace")
    if public:
        need(new["schema"]=="P539-control-v1" and new["source"]==old["source"],"public")
    else:
        need(new["schema"]=="P539-v1" and new["pre"]==old["pre"] and new["removed"] and new["complete"],"private")
        need(new["program"]==hashlib.sha256((ROOT/"layers539.py").read_bytes()).hexdigest(),"program")
    def records(x):
        return [r["ladder"] for r in x["runs"]] if public else x["cases"]
    result=[]
    for seed,a,b in zip(SEEDS,records(old),records(new),strict=True):
        t=b["transfer"]
        need(a=={k:x for k,x in b.items() if k!="transfer"},"all FP01 fields and losses")
        cut=a["stages"][2]["wire"]
        end=a["stages"][-1]["wire"]
        n0=(cut+4095)//4096
        n1=(end-cut+4095)//4096
        need(t["preview_loss"]==t["reopen_loss"]==a["stages"][2]["loss"] and
             t["complete_loss"]==a["exact"]==a["stages"][-1]["loss"],"recovered loss")
        need(t["cut"]==cut and t["stream"]==a["wire_digest"] and t["wire"]==end,"packet")
        need(t["parts"]==n0+n1 and t["pins_bytes"]==104 and t["progress_bytes"]==176,"layout")
        expect=[[0,4096,0,44,4096+40+177,75],
                [4096,cut,0,44,cut-4096+40*(n0-1)+177,75],
                [cut,end,1,44,end-cut+40*n1,0],[end,end,3,44,0,0]]
        need([r[:6] for r in t["records"]]==expect,"offset, cache state, bytes, exit")
        need(all(len(r)==7 and r[-1]>0 for r in t["records"]),"times")
        total=sum(r[3]+r[4] for r in t["records"])
        need(total==t["transfer"]==end+40*(n0+n1)+354+176,"charge")
        result.append(dict(seed=seed,frame_count=n0+n1,preview=cut,complete=end,total=total,
            progress=t["progress_bytes"],uncommitted=354,reopen_body=0,
            start_to_process_exit_ns=[r[-1] for r in t["records"]]))
    cols=("frame_count","preview","complete","total","progress","uncommitted","reopen_body")
    sums={k:sum(r[k] for r in result) for k in cols}
    return dict(rows=result,sums=sums,receivers=12,interrupted=6,extra=sums["total"]-sums["complete"],
                independent_delivery=False)


if __name__=="__main__":
    print(json.dumps(dict(native=check(False),public=check(True)),sort_keys=True,indent=2))
