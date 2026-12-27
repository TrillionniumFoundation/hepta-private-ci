"""Summarize receipt values. Rates remain in unpriced archive units."""
from fractions import Fraction as F
from base64 import b64decode
from pathlib import Path
from hashlib import sha256
import json
import zlib


def must(x):
    if not x:
        raise ArithmeticError("inconsistent receipt summary")


def receipt():
    base=Path(__file__).resolve().parent
    text=(base/"certificate.json").read_bytes()
    check=json.loads((base/"verification.json").read_bytes())
    must(check["certificate"]==sha256(text).hexdigest())
    box=json.loads(text)
    raw=zlib.decompress(b64decode(box["proofs"],validate=True))
    must(sha256(raw).hexdigest()==box["sha256"])
    rows=json.loads(raw)
    units={}
    for quota,prior,merged,split in rows:
        gains={}
        for name,t in (("pooled",merged),("split",split if split else merged)):
            must(all(proof[0]==proof[1] for proof in t[1]))
            gains[name]=list(map(lambda p:F(p[0]),t[1]))
            gains[name+"_dim"]=t[0]
        for j,(a,b) in enumerate(zip(gains["pooled"],gains["split"])):
            must(a<=b and (a==b or sum(bool(x) for x in quota)>1))
            if j%2==1:
                must(a<=gains["pooled"][j-1] and b<=gains["split"][j-1])
        gains["prior"]=prior
        units[tuple(quota)]=gains
    return units,box["events"]


def better(values):
    if not values:
        return None
    top=max(v[0] for v in values)
    ties=sorted(v[1:] for v in values if v[0]==top)
    return [str(top),len(ties),*ties[0]]


def entry(units,allowed):
    outcomes={}
    for key in ("pooled","split"):
        outcomes[key]=[better([(units[q][key][j],q) for q in allowed]) for j in range(6)]
    records=[]
    for j in range(6):
        scope=((0,),(1,),(0,1))[j//2]
        values=[]
        for q in allowed:
            for tag,pairs in units[q]["prior"].items():
                chosen=[pairs[d] for d in scope]
                if j%2 and any(bad for _,bad in chosen):
                    continue
                values.append((F(min(gain for gain,_ in chosen)),q,tag))
        win=better(values)
        if win:
            must(F(win[0])<=F(outcomes["pooled"][j][0]))
        records.append(win)
    outcomes["prior"]=records
    outcomes["quotas"]=len(allowed)
    gains=[]
    for j in range(6):
        delta=[(units[q]["split"][j]-units[q]["pooled"][j],q) for q in allowed]
        gains.append([sum(x>0 for x,_ in delta),better(delta)])
    outcomes["strict_detail"]=gains
    return outcomes


def compact(row):
    return dict(prior=row["prior"],split_states=row["split_dim"],pooled_states=row["pooled_dim"],
                split=list(map(str,row["split"])),pooled=list(map(str,row["pooled"])))


def report():
    units,events=receipt()
    names=["forward","reverse","common"]
    objectives=[d+suffix for d in names for suffix in ("","_safe")]
    budget={}
    anchor=units[0,0,0]["pooled"]
    for q,row in units.items():
        for key in ("pooled","split"):
            scores=row[key]
            must(all(scores[j]>=anchor[j] for j in range(6)))
            must(all(scores[j+4]<=min(scores[j],scores[j+2]) for j in (0,1)))
        if q==(0,0,0):
            continue
        for i in range(3):
            removed=q[:i]+(0,)+q[i+1:]
            must(all(a>=b for a,b in zip(row["split"],units[removed]["split"])))
    for kind in ("exact","upto"):
        budget[kind]={}
        for active in (1,2,3):
            allowed=[q for q in units if sum(x>0 for x in q)==active and (kind=="upto" or sum(q)==12)]
            budget[kind][active]=entry(units,allowed)
    focal={str(mask):compact(units[tuple(k if mask>>i&1 else 0 for i,k in enumerate((6,4,2)))])
           for mask in range(8)}
    charges={name:[[k*n,blocks+1+5*k*n] for k in range(1,13)] for name,(blocks,n,_,_) in events.items()}
    return dict(objectives=objectives,events=events,charges=charges,focal=focal,budget=budget)


if __name__=="__main__":
    print(json.dumps(report(),sort_keys=True,indent=2))
