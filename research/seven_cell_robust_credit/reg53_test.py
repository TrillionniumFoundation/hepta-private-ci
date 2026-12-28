"""Separate reference by exhaustive label prefixes and a signed arithmetic oracle."""
from itertools import product
from pathlib import Path
import json
import random
import sys

from lineage_rule import D,GRID,fit,predict
from lineage_source import check,digest,wire
from reg50_score import readlock
from reg50_source import SITES,sample
from reg53_bound import INVALID,M,MAX,decide,load


def arithmetic(native):
    handles,step,drop=load(native)
    check(handles)
    rng=random.Random(5337021)
    def test(p,q,l,r):
        if p<=D and q<=D and max(l,r)<=4*M:
            expected=max((q-y)**2-(p-y)**2+M+z for y,z in ((0,l),(D,r)))
        else:
            expected=INVALID
        check(step(p,q,l,r)==expected)
        return int(expected==INVALID)
    count=bad=0
    for row in product(*[[0,1,D//2,D-1,D,D+1,INVALID]]*2,
                       *[[0,1,M,4*M-1,4*M,4*M+1,INVALID]]*2):
        bad+=test(*row)
        count+=1
    for _ in range(12000):
        bad+=test(rng.randrange(D+1),rng.randrange(D+1),rng.randrange(4*M+1),rng.randrange(4*M+1))
        count+=1
    whole=0
    for n in range(1,7):
        for cap in product((0,1,MAX-1,MAX),repeat=n):
            answer=min(sum(cap[:i]+cap[i+1:]) for i in range(n))
            check(decide(cap,drop)==answer)
            whole+=1
    rejected=[(0,0,0),(0,0,7),(1,2,2),(2,0,1),(2,1,1),(3,1,2),
              (MAX+1,MAX+1,1),(INVALID,1,6),(INVALID,INVALID,6),(1,1,INVALID)]
    check(all(drop(*v)==INVALID for v in rejected))
    return dict(steps=count,invalid=bad,drops=whole,bad_drops=len(rejected))


def enumerate_one(p,q,h,w,x,z):
    outcomes=[]
    for size in (0,1,2,3):
        for labels in product((0,1),repeat=size):
            a,b=x,z
            gain=0
            for t in labels:
                key=(h,w,a,b)
                gain+=(q[key]-D*t)**2-(p[key]-D*t)**2
                a,b=b,t
            outcomes.append(gain)
    check(len(outcomes)==15)
    check(min(outcomes)==min(outcomes[-8:]) and max(outcomes)==max(outcomes[-8:]))
    return min(outcomes),max(outcomes)


def forecast(r,model,k):
    b,d=r["mix"][k] if k in r["mix"] else (GRID[r["choice"][k]],1)
    table={}
    for state in product(range(24),[0,1],[0,1],[0,1]):
        ps=predict(model,state)
        v=sum(x*y for x,y in zip(ps,b,strict=True))
        table[state]=(2*v+d)//(2*d)
    check(digest(list(table.values()))==r["maps"][k])
    return table


def run(ab,lock,native):
    test=arithmetic(native)
    root=Path(__file__).resolve().parent
    document=json.loads((root/"reg53_bound.json").read_bytes())
    actual=json.loads((root/"reg50_rows.json").read_bytes())
    check(digest(document)=="384eba565f8ab54193572c8f6ea0191a6e7a8b02596952d19007f93ced34ebd1")
    check(digest(actual)=="6a8a81f0bd42bb12cc3640a1159c5b93a6410e5b3093ed47f29d409573e687fc")
    observed={r["site"]+str(r["g"]):r["loss"] for r in actual}
    meta,table=readlock(lock)
    paths=pairs=0
    for g in (2,3,4):
        for s in SITES:
            phase,_=sample(ab,s,g)
            r=table[s,g]
            model=fit(phase["A"])
            check(digest(phase)==r["ab"])
            p=forecast(r,model,"new")
            key=s+str(g)
            for k,(distance,minimum,maximum) in document["record"][key]["control"].items():
                q=forecast(r,model,k)
                check(sum(p[z]!=q[z] for z in p)==distance)
                seq=[enumerate_one(p,q,h,w,b,y) for day in phase["B"][-7:] for h,w,a,b,y in day]
                check(len(seq)==168)
                check([sum(v) for v in zip(*seq,strict=True)]==[minimum,maximum])
                check(minimum<=observed[key][k]-observed[key]["new"]<=maximum)
                paths+=15*len(seq)
                pairs+=1
        keys={s:meta["registry"][f"{s}-{g}-AB.json"]["normalized"] for s in SITES}
        unique=sorted(min(k for k,v in keys.items() if v==z) for z in set(keys.values()))
        check(document["stages"]["canonical"+str(g)]["sites"]==unique)
    output={}
    for name,row in document["stages"].items():
        cells=[s+name[-1] for s in row["sites"]]
        actual_margins={}
        for k,v in row["caps"].items():
            upper_list=[document["record"][c]["control"][k][2] for c in cells]
            actual_gain=[observed[c][k]-observed[c]["new"] for c in cells]
            def floor(seq):
                return min([sum(seq)]+[sum(seq[:i]+seq[i+1:]) for i in range(len(seq))])
            actual_margins[k]=floor(actual_gain)
            check(floor(upper_list)==v and actual_margins[k]<=v)
        possible=min(row["caps"].values())>0
        check(possible==(row["action"]=="NeedsEvaluation"))
        if not possible:
            check(min(actual_margins.values())<=0)
        output[name]=dict(proceed=possible,observed=actual_margins)
    return dict(test=test,bounds=pairs,prefixes=paths,check=output)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(*map(Path,sys.argv[1:]))))
