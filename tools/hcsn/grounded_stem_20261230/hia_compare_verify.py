"""Independent scalar verification of the event semantics, discrete outputs and finite lower bound."""
from pathlib import Path
from collections import defaultdict
from hashlib import sha256
from copy import deepcopy
import json,sys
if __package__:
    from . import hia_compare_cases as c
else:
    import hia_compare_cases as c

HERE=Path(__file__).resolve().parent
need=c.need
ARMS=("theta","single","recent","replace","blend","split_theta","kv","kv8")
RATES=(8,14)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def nearest(domain,seq,limit):
    old=seq[:-1][-limit:]
    owner=next((i for i,n in reversed(old) if i in (1,2)),None)
    value=next((n for i,n in reversed(old) if i in (1,2,3)),None)
    terminal,m=seq[-1]
    if owner!=1+domain or old[-1]!=c.C or not (terminal==c.YES or terminal==c.YES_AT and m==value):
        return -1
    return value


def rounded(domain,seq,a):
    x=[0]*len(a)
    minute=-1
    pending=False
    for k,n in seq:
        direct=k==c.ALARM+domain
        if not direct and (k in (1,2) or sum(x)<512*len(a)):
            x=[0]*len(a)
            minute=-1
            pending=False
            continue
        if pending and (k==c.YES or k==c.YES_AT and n==minute):
            return minute
        if direct or k==c.REV:
            minute=n
        pending=k==c.ECHO
        drive=8192 if direct or pending or k in (c.REV,c.YES_AT) else 0
        x=[(rate*w+(16-rate)*drive+8)//16 for rate,w in zip(a,x,strict=True)]
    return -1


def blend(domain,seq):
    # Group bits carrying the same + or - pulse history. Scalar rails are evaluated directly.
    valid=False
    traces=[]
    for k,n in seq[:-1]:
        if k in (1,2):
            valid=k==1+domain
            if not valid:
                traces=[]
        if valid:
            traces.append(n if k in (1,2,3) else -1)
    last,said=seq[-1]
    if not valid or last not in (5,6) or seq[-2]!=c.C:
        return -1
    reconstruct=0
    for bit in range(11):
        scores=[]
        for sense in (0,1):
            fast=slow=0
            for t in traces:
                u=8192 if t>=0 and ((t>>bit)&1)==sense else 0
                fast=(fast+u+1)//2
                slow=(7*slow+u+4)//8
            scores.append(fast+slow)
        if scores[0]==scores[1]:
            return -1
        reconstruct|=int(scores[1]>scores[0])<<bit
    return reconstruct if last==5 or said==reconstruct else -1


def reference():
    rows=list(c.suite())
    labels=defaultdict(list)
    buckets=defaultdict(list)
    for i,(tag,gap,d,seq,want) in enumerate(rows):
        need(nearest(d,seq,4096)==want,"event labels")
        for key in ("kv","recent","replace"):
            labels[key].append(want)
        labels["kv8"].append(nearest(d,seq,8))
        labels["theta"].append(rounded(d,seq,RATES))
        labels["split_theta"].append(labels["theta"][-1])
        labels["single"].append(rounded(d,seq,(11,)))
        labels["blend"].append(blend(d,seq))
        for key in ("all",tag):
            buckets[key].append(i)
        if tag!="identity":
            for key in ("main","gap_"+str(gap),"positive" if want>=0 else "negative_label"):
                buckets[key].append(i)
    stats={}
    for k,x in labels.items():
        arm={}
        for group,ids in buckets.items():
            counts=[0,0,0]
            for i in ids:
                counts[0 if x[i]==rows[i][-1] else 1 if x[i]>=0 else 2]+=1
            arm[group]=counts
        stats[k]=arm
    return dict(rows=len(rows),events=sum(len(x[3]) for x in rows),suite=c.fp(rows),counts=stats,
                predictions={k:c.fp(x) for k,x in labels.items()})


def audit(data,bench,ref,base):
    need(data["schema"]=="hia.compare.v1" and bench["schema"]=="hia.compare.bench.v1","schema")
    need(not any(data[k] for k in ("real_dialogues","device_actions","production","physical_trunk_rerun")),"scope")
    need(data["pins"]==bench["pins"] and set(data["pins"])=={"turn_policy.py","causal_transformer.py",
         "causal_transformer.md","hia_action.py","turn_roles.py","turn_events.py","turn_clock.py",
         "turn_role_physical.json","hia-vm-sources.sha256"},"pins")
    need(all(digest(base/k)==v for k,v in data["pins"].items()),"frozen input")
    need(data["code"]=={k:digest(HERE/k) for k in ("hia_compare.py","hia_compare_cases.py","hia_compare_eval.py")}
         and bench["source"]==digest(HERE/"hia_compare_bench.py"),"source")
    need(all(data[k]==ref[k] for k in ("rows","events","suite")),"suite")
    score=data["score"]
    need(score["counts"]==ref["counts"] and score["predictions"]==ref["predictions"]
         and score["policy"]=={k:ref["predictions"][k] for k in ("single","theta","recent")} and
         bench["packed"]==ref["predictions"]["kv"],"parity")
    params=data["parameters"]
    from math import prod
    need(sum(prod(v["shape"]) for v in params.values())==13872 and
         sum(v["nonzero"] for v in params.values())==202,"weights")
    ctrl=data["controls"]
    need(ctrl["future_max"]==0 and ctrl["earlier_positions"]==2420 and ctrl["float_max"]<3e-6
         and ctrl["scores"]["full"]==ctrl["scores"]["fp64"]==[528,0,0]
         and ctrl["scores"]["no_ffn"]==[264,264,0] and
         all(ctrl["scores"][k]==[264,0,264] for k in ("unordered","mask_payload","no_echo","no_owner","no_minute")),
         "causality")
    pairs=[(-1,-1)]+[pair for i in range(1440) for pair in ((-1,i),(i,i))]
    need(len(set(pairs))==2881 and bench["lower"]==dict(prefixes=2881,suffixes=2,bits=12,digest=c.fp(pairs)),"states")
    need(bench["batch"]==4 and bench["repeats"]==3 and
         [r["n"] for r in bench["timing"]]==[16,64,256,1024,2048,4096],"trials")
    for trial in bench["timing"]:
        n=trial["n"]
        sizes=dict(theta=13,single=9,recent=5,split_theta=185,replace=178,blend=178,kv=384*(n+1),
                   kv8=3456,packed=2)
        need({k:v["bytes"] for k,v in trial["modes"].items()}==sizes,"storage")
        for k,v in trial["modes"].items():
            need(min(v["cpu_ns"],v["wall_ns"])>0,"timing")
            if k in ("packed","recent","kv","replace"):
                need(v["predictions"]==c.fp([703,792,-1,-1]),"timing outputs")
    for path,modes in bench["history"].items():
        seq=[(1,75) if b=="1" else c.F for b in path]+[c.C,c.Y]
        for name,value in modes.items():
            pred=rounded(0,seq,RATES) if name in ("theta","split_theta") else (
                 rounded(0,seq,(11,)) if name=="single" else nearest(0,seq,8 if name=="kv8" else 4096))
            need(value==8*int(pred==75),"memory witnesses")
    for k,bias in (("ties_up",8),("truncate",0)):
        x=(4096,1024)
        z=0
        while True:
            nxt=tuple((v*a+bias)//16 for v,a in zip(x,RATES))
            if nxt==x:
                break
            x=nxt
            z+=1
        need(bench["noise"][k]==dict(after=z,fixed=list(x),minimum_margin=sum(x)),"fixed point")
    return {k:ref["counts"][k]["main"][0] for k in ARMS}


if __name__=="__main__":
    base=Path(sys.argv[1]) if len(sys.argv)>1 else HERE
    data,bench=[json.loads((HERE/("hia_compare_"+k+".json")).read_bytes()) for k in ("results","timing")]
    ref=reference()
    print(audit(data,bench,ref,base))
    routes=[(0,"score","predictions","kv"),(0,"score","counts","single","main",0),
            (0,"controls","future_max"),(1,"lower","bits"),(1,"timing",5,"modes","kv","bytes"),
            (1,"noise","truncate","after"),(1,"history","10000","theta")]
    for path in routes:
        altered=deepcopy((data,bench))
        v=altered
        for k in path[:-1]:
            v=v[k]
        v[path[-1]]=None
        try:
            audit(*altered,ref,base)
        except ValueError:
            continue
        raise AssertionError("altered record accepted")
    print("altered records rejected",len(routes))
