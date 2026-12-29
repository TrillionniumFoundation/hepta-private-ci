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
    prev=get("../work542/native542.b64")
    now=get("native546.b64")
    need(now["phase"]==prev["phase"]=="complete" and now["complete"] and now["removed"],"completion")
    need(now["schema"]=="P546-v1" and now["pre"]==prev["pre"],"inputs")
    need(now["program"]==hashlib.sha256((ROOT/"buffer546.py").read_bytes()).hexdigest(),"python")
    need(hashlib.sha256((ROOT/"store545c.rs").read_bytes()).hexdigest()=="377c1882f9675eacd6291e7834ac8fe7321cc38a020df0f933f855a6f4104665","rust")
    need(now["native_sha"]=="619dbc81d01510ab81e515eba007dc345bfb53d4b422d0c6d9a907c833adeba1","adapter")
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
        need(not native["local_index"] and native["upstream_receipt"] and not native["production_authority"],"scope")
        files=native["manifests"]
        wire=[0]+[s["wire"] for s in a["stages"]]
        sizes=[100352]+[y-x for x,y in zip(wire,wire[1:])]
        need(len(files)==7 and [f["size"] for f in files]==sizes,"layer lengths")
        need(files[0]["sha"]==a["base"] and len({f["id"] for f in files})==7,"identity")
        for f in files:
            need(len(bytes.fromhex(f["id"]))==len(bytes.fromhex(f["sha"]))==32,"descriptor")
            need(f["chunks"]==(f["size"]+16383)//16384 and f["encoded"]==222+36*f["chunks"],"manifest encoding")
        env=len(b"fp01/v1 little-f32 9 4 4 4 4 7 16384\n")+104
        need(native["environment_bytes"]==env,"environment")
        legacy=a["transfer"]["native"]
        for f,j in zip(files,legacy["manifests"],strict=True):
            need(f["id"]!=j["id"] and dict(f,id=j["id"])==j,"identical layers, new environment")
        owners=native["owners"]
        need([v[0] for v in owners]==[0,3,6],"owner order")
        pins=[bytes.fromhex(v[1]) for v in owners]
        need(all(len(p)==224 for p in pins),"owner width")
        need(len({p[160:192] for p in pins})==1,"stable environment")
        need(len({p[192:] for p in pins})==len({p[128:160] for p in pins})==3,"versions")
        need(len({p[i:i+64] for p in pins for i in (0,64)})==6,"TCV1 and TCV2")
        need(len({bytes.fromhex(v[2]) for v in owners})==3,"serialized versions")
        def prefix(n):
            ff=files[:n]
            count=sum(f["chunks"] for f in ff)
            body=sum(f["size"] for f in ff)
            encoded=sum(f["encoded"] for f in ff)
            return [n+1,count+1,body+env+encoded+258+(n+count+2)*32]
        req=[("add",[0],1)]*2+[("add",[1,2,3],4)]*2+[("read",list(range(4)),4)]
        req+=[("add",[4,5,6],7)]*2+[("read",list(range(n)),7) for n in (7,4,1)]
        for r,(op,keys,n) in zip(native["log"],req,strict=True):
            need(r[:-1]==[op,keys]+prefix(n) and r[-1]>0,"native counters")
        need(native["retained"] and native["release"]==legacy["release"],"same complete scan charges")
        need([i[:-1] for i in native["log"]]==[i[:-1] for i in legacy["log"]],"same operations")
        need([v[1] for v in native["owners"]]!=[v[1] for v in legacy["owners"]],"adapter identity")
        rlogs=native["release"]
        model_reads=scan=scan_read=scan_write=0
        by_level={}
        for (op,keys,_),(l,count,payload,chunks,v1,v2) in zip(req,rlogs,strict=True):
            need(l==keys[-1] and count==1 and chunks==prefix(l+1)[1],"scan")
            need(payload==env+sum(sizes[:l+1]),"reserved bytes")
            need(0<v1==owners[l//3][-1]<v2,"version sizes")
            need(by_level.setdefault(l,[v1,v2])==[v1,v2],"repeat bytes")
            scan+=payload
            if op=="read":
                model_reads+=payload-env
                scan_read+=payload
            else:
                scan_write+=payload
        need(native["readbacks"]==legacy["readbacks"],"native readback")
        expected=[[n,a["stages"][n-1]["digest"],a["stages"][n-1]["loss"]] for n in (3,6,3)]
        need(native["readbacks"]==expected+[[0,a["base"],a["before"]]],"scores")
        result.append(dict(seed=seed,prior=sizes[0],preview=wire[3],stream=wire[6],logical_bytes=[prefix(n)[-1] for n in (1,4,7)],
            chunks=prefix(7)[1],manifests=len(files)+1,payload=sum(sizes)+env,encoded=sum(f["encoded"] for f in files)+258,
            rows_charge=32*sum(prefix(7)[:2]),duplicate_writes=3,reopens=4,score_pairs=4,
            scan_bytes=scan,scan_on_write=scan_write,scan_on_read=scan_read,prior_second_read=model_reads,second_read=0,
            stream_to_loader=model_reads,peak_payload_bytes=max(r[2] for r in rlogs),
            env=env,tcv2=sum(r[1] for r in by_level.values()),owner=3*224,versions=3,scans=len(rlogs),
            tcv1_sizes=[r[0] for r in by_level.values()],tcv2_sizes=[r[1] for r in by_level.values()],
            native_process_ns=[r[-1] for r in native["log"]]))
    totals={k:sum(r[k] for r in result) for k in result[0] if k not in ("seed","native_process_ns","logical_bytes","tcv1_sizes","tcv2_sizes","peak_payload_bytes")}
    totals["logical_bytes"]=[sum(r["logical_bytes"][i] for r in result) for i in range(3)]
    totals["peak_payload_bytes"]=max(r["peak_payload_bytes"] for r in result)
    before=totals["scan_on_read"]+totals["prior_second_read"]
    totals["prior_total_read"]=before
    totals["fraction_reduction"]=1-totals["scan_on_read"]/before
    return dict(rows=result,totals=totals,network=False,production_activation=False)


if __name__=="__main__":
    print(json.dumps(check(),sort_keys=True,indent=2))
