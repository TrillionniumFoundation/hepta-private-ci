"""Causal drum-hit to beat triggers on all 23 MDB Drums recordings, zero fit.

The class annotations, not waveforms, supply the observations. No evaluation
beat file is opened in the prediction stage. Python 3.11+, standard library.
No corpus content is distributed. See the original attribution and license.
"""
import argparse
from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path
from statistics import mean, median
from urllib.parse import quote
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
PROTOCOL = "3da3078b391f8aba193470fcf9372a2f8aeeff27841cd129cd62718561301beb"
SOURCES = "a8888b168053ea027adf4ba3d9d3cf0b3adb3b6926ff40bc203d55281dcbc184"
NS = 1_000_000_000
MS = NS//1000
CLOCK = .25
FIXED = (0,70,125,180,250,330,400,500)
ARMS = ("renewal","ema","tempo_ema","ready","boundary","reset","two_ema",
        *("fixed_"+str(ms) for ms in FIXED))


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def sealed(obj):
    return sha(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode())


def lock(name,expected):
    b=(ROOT/("event_refractory_"+name+".json")).read_bytes()
    check(sha(b)==expected,"protocol or source inventory changed")
    return json.loads(b)


def raw(data, inventory, item, download):
    file=data/item["path"]
    if not file.is_file() and download:
        url="https://raw.githubusercontent.com/"+inventory["repo"]+"/"+inventory["commit"]+"/"+quote(item["path"])
        with urlopen(url,timeout=30) as r:
            b=r.read(item["size"]+1)
    else:
        b=file.read_bytes()
    check(len(b)==item["size"],"source length "+item["path"])
    obj=b"blob "+str(len(b)).encode()+b"\0"+b
    check(hashlib.sha1(obj).hexdigest()==item["sha"],"git blob mismatch "+item["path"])
    if not file.is_file():
        file.parent.mkdir(parents=True,exist_ok=True)
        with file.open("xb") as out:
            out.write(b)
    return b


def records(b):
    prev=-1
    for line in b.decode("utf-8").splitlines():
        token,symbol=line.split()
        ts=Decimal(token)*NS
        check(ts==int(ts) and ts>=prev and ts>=0,"unsorted or inexact timestamp")
        prev=int(ts)
        yield prev,symbol


def flow(state,h,t,coupled=True):
    # dA/ds=0.5-(0.5+h)A, dB/ds=.75(.75h+.25hA-B).
    # t is dimensionless. This task uses only h=0 (elapsed) or h=1 (impulse).
    a,b=state
    speed=.5+h
    a0=.5/speed
    b0=h*(.75+.25*a0)
    da,db=math.exp(-speed*t),math.exp(-.75*t)
    cross=.75*.25*h*(a-a0)*(db-da)/(speed-.75) if coupled else 0.
    u,v=a0+(a-a0)*da,b0+(b-b0)*db+cross
    check(1/3-1e-13<=u<=1+1e-13 and -1e-13<=v<=1+1e-13,"state domain")
    return u,v


def cooldown(state):
    # Consequence of the precommitted gate. No target or fit. The exact
    # score is monotone under no new trigger, so one crossing is sufficient.
    lo,hi=0.,4.
    for _ in range(55):
        mid=(lo+hi)/2
        a,b=flow(state,0.,mid/CLOCK)
        if a*(1-b)<.5:
            lo=mid
        else:
            hi=mid
    return hi


class Trigger:
    def __init__(self,mode):
        self.mode=mode
        self.prev=None
        self.state=(1.,0.)
        self.load=0.
        self.period=.5
        self.wait=None
        self.waits=[]

    def accept(self,time):
        mode=self.mode
        gap=None if self.prev is None else time-self.prev
        check(gap is None or gap>0,"duplicate candidate")
        age=0. if gap is None else gap/NS
        if mode.startswith("fixed_"):
            fire=gap is None or gap>=int(mode[6:])*MS
        elif mode=="tempo_ema":
            fire=gap is None or age>=max(.125,.65*self.period)
            if fire and gap is not None:
                duration=age/max(1,round(age/self.period))
                self.period=.8*self.period+.2*min(1.,max(.25,duration))
        elif mode=="ema":
            load=self.load*2**(-age/CLOCK)
            fire=1-load>=.5
            if fire:
                self.load=load+.75*(1-load)
        else:
            a,b=flow(self.state,0.,age/CLOCK)
            gate=a if mode=="ready" else (1-b if mode=="boundary" else a*(1-b))
            fire=gate>=.5
            if mode=="renewal" and gap is not None:
                check(fire==(age>=self.wait),"adaptive cooldown equivalence failed")
            if fire:
                before=(1.,0.) if mode=="reset" else (a,b)
                self.state=flow(before,1.,1.,coupled=mode!="two_ema")
                if mode=="renewal":
                    self.wait=cooldown(self.state)
                    self.waits.append(self.wait)
        if fire:
            self.prev=time
        return fire


def infer(candidates):
    models={m:Trigger(m) for m in ARMS}
    out={m:[] for m in ARMS}
    for t in candidates:
        for k,model in models.items():
            if model.accept(t):
                out[k].append(t)
    return out,models["renewal"].waits


def prediction_stage(path,inventory,download):
    flows={}
    count=hits=unique=0
    checks=0
    recovery=[]
    for item in inventory["files"]:
        if "/class/" not in item["path"]:
            continue
        name=Path(item["path"]).name.removesuffix("_class.txt")
        times=[]
        for t,symbol in records(raw(path,inventory,item,download)):
            count+=1
            if symbol in ("KD","SD"):
                hits+=1
                if not times or t!=times[-1]:
                    times.append(t)
        unique+=len(times)
        predictions,waits=infer(times)
        flows[name]=predictions
        recovery.extend(waits)
        # Prefix replay without any lookahead. Include the empty prefix.
        for at in sorted({0,len(times)//3,2*len(times)//3,len(times)}):
            prefix,_=infer(times[:at])
            limit=times[at-1] if at else -1
            for k in ARMS:
                check(prefix[k]==[t for t in predictions[k] if t<=limit],"prefix mismatch")
                checks+=1
    check(len(flows)==23,"track coverage")
    info=dict(songs=len(flows),all_annotations=count,kick_snare_rows=hits,
              candidates=unique,merged_equal_onsets=hits-unique,arms=list(ARMS),prefix_checks=checks,
              prediction_commitment_sha256=sealed(flows),
              renewal_equivalence_checks=unique-sum(bool(p["fixed_0"]) for p in flows.values()),
              implied_cooldown_ms=dict(minimum=min(recovery)*1e3,median=median(recovery)*1e3,
                                       maximum=max(recovery)*1e3))
    return flows,info


def pairs(pred,target,tol):
    # Sorted times with common tolerance. Earliest compatible pair maximizes
    # match cardinality, not necessarily minimum absolute total error.
    i=j=tp=0
    while i<len(pred) and j<len(target):
        d=pred[i]-target[j]
        if abs(d)<=tol:
            tp+=1
            i+=1
            j+=1
        elif d<0:
            i+=1
        else:
            j+=1
    return tp,len(pred)-tp,len(target)-tp


def metrics(tally):
    tp,fp,fn=tally
    return dict(tp=tp,fp=fp,fn=fn,precision=tp/max(1,tp+fp),recall=tp/max(1,tp+fn),
                f1=2*tp/max(1,2*tp+fp+fn))


def short(times):
    return sum(b-a<125*MS for a,b in zip(times,times[1:]))


def score(predictions,targets,ms):
    song={}
    for name,pred in predictions.items():
        song[name]={m:metrics(pairs(pred[m],targets[name],ms*MS)) for m in ARMS}
    summary={}
    for m in ARMS:
        rows=[s[m] for s in song.values()]
        stats=metrics(tuple(sum(r[k] for r in rows) for k in ("tp","fp","fn")))
        delta=[s["renewal"]["f1"]-s[m]["f1"] for s in song.values()]
        summary[m]=dict(macro_f1=mean(r["f1"] for r in rows),micro=stats,
                        n_triggers=stats["tp"]+stats["fp"],
                        under125ms=sum(short(p[m]) for p in predictions.values()),
                        renewal_minus_arm=dict(macro_delta=mean(delta),median_delta=median(delta),
                            wins=sum(x>0 for x in delta),ties=sum(x==0 for x in delta),
                            losses=sum(x<0 for x in delta)))
    return dict(ms=ms,summary=summary,by_song_f1={k:{m:t["f1"] for m,t in v.items()} for k,v in song.items()})


def run(args):
    protocol=lock("protocol",PROTOCOL)
    inventory=lock("sources",SOURCES)
    check(protocol["fixed_ms"]==list(FIXED) and protocol["clock_seconds"]==CLOCK,"protocol mismatch")
    flows,prediction=prediction_stage(args.data,inventory,args.download)
    report=dict(schema="hepta.drum-refractory.v1",source_sha256=SOURCES,protocol_sha256=PROTOCOL,
                runner_sha256=sha(Path(__file__).read_bytes()),prediction=prediction,
                fitted_samples=0,optimizer_steps=0,targets_used_for_inference=0)
    print("Predictions sealed",prediction["prediction_commitment_sha256"],flush=True)
    if args.predict_only:
        return report
    targets={}
    for item in inventory["files"]:
        if "/beats/" not in item["path"]:
            continue
        name=Path(item["path"]).name.removesuffix("_MIX.beats")
        targets[name]=[t for t,_ in records(raw(args.data,inventory,item,args.download))]
    check(set(flows)==set(targets),"unpaired songs")
    intervals=[b-a for ts in targets.values() for a,b in zip(ts,ts[1:])]
    report.update(reference=dict(beats=sum(map(len,targets.values())),
                                under125ms=sum(short(t) for t in targets.values()),
                                shortest_ms=min(intervals)/MS,median_ms=median(intervals)/MS),
                  primary=score(flows,targets,70),secondary=score(flows,targets,30))
    check(sealed(flows)==prediction["prediction_commitment_sha256"],"prediction mutation")
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data",type=Path,required=True,help="root directory of pinned MDBDrums checkout")
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--predict-only",action="store_true")
    parser.add_argument("--download",action="store_true",help="obtain missing pinned annotations from GitHub")
    args=parser.parse_args()
    check(not args.out.exists(),"new output path required")
    report=run(args)
    with args.out.open("x") as out:
        json.dump(report,out,indent=2,allow_nan=False)
        out.write("\n")
