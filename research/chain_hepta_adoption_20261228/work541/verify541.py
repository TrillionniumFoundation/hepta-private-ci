"""Reconcile native store, FP01 layers and earlier receipt."""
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



def check():
    prev=get("../work539/layers539.b64")
    now=get("native541.b64")
    need(now["phase"]==prev["phase"]=="complete" and now["complete"] and now["removed"],"completion")
    need(now["schema"]=="P541-v1" and now["pre"]==prev["pre"],"inputs")
    need(now["program"]==hashlib.sha256((ROOT/"store541a.py").read_bytes()).hexdigest(),"python")
    need(hashlib.sha256((ROOT/"store541.rs").read_bytes()).hexdigest()=="eaa33f5b401cd8354a26218c6ece44e1588a73e6b1a3dad248a54e454b30a906","rust")
    need(now["native_sha"]=="a327fb9c60fa2f225fb314442f3d5fecc24a16afb075628356a9447fa85657d0","adapter")
    need([s["seed"] for s in now["seeds"]]==SEEDS,"seed order")
    need(list(map(stable,now["seeds"]))==list(map(stable,prev["seeds"])),"trainer")
    result=[]
    def transfer(t):
        v={k:a for k,a in t.items() if k not in ("native","records")}
        v.update(records=[r[:-1] for r in t["records"]])
        return v
    for seed,a,b in zip(SEEDS,prev["cases"],now["cases"],strict=True):
        t=b["transfer"]
        need(transfer(a["transfer"])==transfer(t),"receiver")
        need(dict(a,transfer=t)==b,"FP01")
        native=t["native"]
        need(native["local_index"] and native["upstream_receipt"] and not native["production_authority"],"scope")
        files=native["manifests"]
        wire=[0]+[s["wire"] for s in a["stages"]]
        sizes=[100352]+[y-x for x,y in zip(wire,wire[1:])]
        need(len(files)==7 and [f["size"] for f in files]==sizes,"layer lengths")
        need(files[0]["sha"]==a["base"] and len({f["id"] for f in files})==7,"identity")
        for f in files:
            need(len(bytes.fromhex(f["id"]))==len(bytes.fromhex(f["sha"]))==32,"descriptor")
            need(f["chunks"]==(f["size"]+16383)//16384 and f["encoded"]==222+36*f["chunks"],"manifest encoding")
        def prefix(n):
            ff=files[:n]
            count=sum(f["chunks"] for f in ff)
            body=sum(f["size"] for f in ff)
            encoded=sum(f["encoded"] for f in ff)
            return [n,count,body+encoded+(n+count)*32]
        req=[("add",[0],1)]*2+[("add",[1,2,3],4)]*2+[("read",list(range(4)),4)]
        req+=[("add",[4,5,6],7)]*2+[("read",list(range(n)),7) for n in (7,4,1)]
        for r,(op,keys,n) in zip(native["log"],req,strict=True):
            need(r[:-1]==[op,keys]+prefix(n) and r[-1]>0,"native counters")
        expected=[[n,a["stages"][n-1]["digest"],a["stages"][n-1]["loss"]] for n in (3,6,3)]
        need(native["readbacks"]==expected+[[0,a["base"],a["before"]]],"scores")
        result.append(dict(seed=seed,prior=sizes[0],preview=wire[3],stream=wire[6],logical_bytes=[prefix(n)[-1] for n in (1,4,7)],
            chunks=prefix(7)[1],manifests=len(files),payload=sum(sizes),encoded=sum(f["encoded"] for f in files),
            rows_charge=32*sum(prefix(7)[:2]),duplicate_writes=3,reopens=4,score_pairs=4,
            native_process_ns=[r[-1] for r in native["log"]]))
    totals={k:sum(r[k] for r in result) for k in result[0] if k not in ("seed","native_process_ns","logical_bytes")}
    totals["logical_bytes"]=[sum(r["logical_bytes"][i] for r in result) for i in range(3)]
    return dict(rows=result,totals=totals,network=False,production_activation=False)


if __name__=="__main__":
    print(json.dumps(check(),sort_keys=True,indent=2))
