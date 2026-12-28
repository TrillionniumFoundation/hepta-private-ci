"""No pruning within the product. Reconstruct support by rational projection, not boundary traversal."""
from collections import Counter
from fractions import Fraction
from itertools import combinations,product
import json
from pathlib import Path
import sys

from lineage_source import check,digest,wire
from reg50_score import PEERS
from reg52_check import eliminate,rebuild


def interval(rows):
    low=Fraction()
    high=None
    for c,a in rows:
        if a>0:
            low=max(low,Fraction(-c,a))
        elif a<0:
            v=Fraction(c,-a)
            high=v if high is None else min(high,v)
        elif c<0:
            return None
    return low if high is None or low<=high else None


def project(rows):
    x=interval(eliminate(rows))
    if x is None:
        return None
    a,b=x.numerator,x.denominator
    y=interval([(u*b+v*a,w*b) for u,v,w in rows])
    check(y is not None)
    e,f=y.numerator,y.denominator
    check(all(u*b*f+v*a*f+w*e*b>=0 for u,v,w in rows))
    return b*f,a*f,e*b


def better(values,chosen,w,ids):
    # Try the closest integer to each exact quadratic minimum, using the first three samples.
    den,x,y=w
    def value(key):
        a,b,c=values[key]
        return a*den+b*x+c*y
    bound=value(chosen)
    for j in ids:
        a=value((j,0))
        b=value((j,1))
        c=value((j,2))
        u=c+a-2*b
        v=b-a
        check(u>=0)
        t=min(1024,max(0,-(v//u))) if u else int(v<0)*1024
        if value((j,t))<bound:
            row=tuple(p-q for p,q in zip(values[j,t],values[chosen],strict=True))
            return row
    return None


def fit(data,assign):
    cuts=[(0,1,0),(0,0,1)]
    w=(1,0,0)
    while True:
        for s,key in assign:
            cost,values,ids=data[s]
            row=better(values,key,w,ids)
            if row is not None:
                break
        else:
            return w
        check(row not in cuts)
        cuts.append(row)
        w=project(cuts)
        if w is None:
            return None


def floor(gains):
    return min([sum(gains)]+[sum(gains[:i]+gains[i+1:]) for i in range(len(gains))])


def run(root):
    source=json.loads((root/"reg52_source.json").read_bytes())
    maxima=json.loads((root/"reg52_planes.json").read_bytes())
    prior=json.loads((root/"reg52_joint.json").read_bytes())
    check(digest(source)=="3de46f73526aa2b1793686ce86ca75637414b59cbfcfa19e949262204ecf8a97")
    check(digest(maxima)=="16e1831c1cfca3aa2eedece55ad0173f77df6d6e415f29018022856269aa3073")
    check(digest(prior)=="d9941a8fb6e28ffa415f3d843b99da273ea2cfce796439b4bce8f17b64a5fb0f")
    data={}
    lists={}
    logs={}
    for s in PEERS:
        cost,values=rebuild(source[s])
        data[s]=(cost,values,sorted(set(k[0] for k in values)))
        bound=floor([maxima[k]["gain"] for k in PEERS if k!=s])
        accepted=[]
        scanned=0
        for k,v in cost.items():
            gain=source[s]["reset"]-v
            if gain+bound<=0:
                continue
            scanned+=1
            w=fit(data,[(s,k)])
            if w is not None:
                u,a,b=w
                def val(r):
                    return r[0]*u+r[1]*a+r[2]*b
                check(val(values[k])==min(map(val,values.values())))
                accepted.append((k,gain))
        lists[s]=accepted
        before=prior["meta"][s]
        check(before["pool"]==len(accepted) and before["banned"]+len(accepted)==scanned)
        check(max(d for k,d in accepted)==maxima[s]["gain"])
        logs[s]=[scanned,len(accepted),digest(accepted)]
    count=Counter()
    records=[]
    highest=None
    for pack in product(*lists.values()):
        acts=[(s,k) for s,(k,d) in zip(PEERS,pack,strict=True)]
        margin=floor([d for k,d in pack])
        w=fit(data,acts)
        if w:
            highest=margin if highest is None else max(highest,margin)
            count["compatible"]+=1
        if margin>0:
            count["positive"]+=1
            check(w is None)
            for size in (2,3,4):
                pairs=[list(pair) for pair in combinations(acts,size)]
                if any(fit(data,pair) is None for pair in pairs):
                    count["first_conflict_"+str(size)]+=1
                    break
        records.append([margin,w])
    check(highest==prior["maximum"]==0)
    return dict(groups=logs,total=len(records),cases=count,best=highest,proof=digest(records))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]))))
