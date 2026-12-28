"""Independent feature extraction, integer pooling and score reconstruction for Elec2."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys

from lineage_source import check,digest,wire
from reg68_source import read,N

HERE=Path(__file__).resolve().parent
M=65536
B=11328
CODES=("never","always","half","last","lag48","lag336","kt0","kt1","kt2","kt3","kt4","kt8","kt16","kt24","slot","slot_last")
ARMS=CODES+("mean","ew","follow","reset","inherit")


def half(x,n):
    q,r=divmod(x,n)
    return q+int(r+r>=n)


def blend(weights,forecasts):
    return half(sum(a*b for a,b in zip(weights,forecasts,strict=True)),sum(weights))


def revise(weights,predictions,v,actual):
    a=abs(v-M*actual)
    step=2*M*M
    w=[]
    for mass,p in zip(weights,predictions,strict=True):
        x=mass*a*(a-abs(p-M*actual))
        w.append(mass-((-x)//step))
    check(min(w)>0 and sum(w)<1<<29)
    return w


def reconstruct(labels):
    seq=bytes(labels)
    observed=Counter()
    ones=Counter()
    prefix=bytes()
    hist=[0]*16
    fixed=[1<<24]*16
    out=[]
    traces=[]
    checkpoints=[]
    for g in range(4):
        fresh=[1<<24]*16
        h=hashlib.sha256()
        cost=[0]*len(ARMS)
        positives=changes=0
        for t in range(g*B,(g+1)*B):
            check(len(prefix)==min(336,t))
            cells=[prefix[-d:] if t>=d else None for d in (1,2,3,4,8,16,24)]
            keys=[b"",*cells,("slot",t%48),("pair",t%48,prefix[-1]) if t else None]
            predictions=[0,M,M>>1]
            for k in (1,48,336):
                predictions.append(M*prefix[-k] if len(prefix)>=k else M>>1)
            for key in keys:
                predictions.append(half(M*(1+2*ones[key]),2+2*observed[key]))
            check(len(predictions)==16)
            mean=half(sum(predictions),16)
            best=min(range(16),key=hist.__getitem__)
            masses=[math.exp(-(x-hist[best])/8589934592) for x in hist]
            avg=math.fsum(w*q for w,q in zip(masses,predictions,strict=True))/math.fsum(masses)
            ew=math.floor(avg+0.5)
            reset=blend(fresh,predictions)
            old=blend(fixed,predictions)
            row=predictions+[mean,ew,predictions[best],reset,old]
            for q in row:
                h.update(bytes((q>>16,(q>>8)&255,q&255)))
            actual=seq[t]
            positives+=actual
            changes+=int(reset!=old)
            for j,q in enumerate(row):
                err=(M-q if actual else q)**2
                cost[j]+=err
                if j<16:
                    hist[j]+=err
            fixed=revise(fixed,predictions,old,actual)
            fresh=revise(fresh,predictions,reset,actual)
            for key in keys:
                if key is not None:
                    observed[key]+=1
                    ones[key]+=actual
            prefix=prefix[-335:]+bytes([actual])
        checkpoints.append(fixed)
        traces.append(h.hexdigest())
        out.append(dict(n=B,up=positives,changes=changes,sums=dict(zip(ARMS,cost,strict=True))))
    return dict(all={k:sum(v["sums"][k] for v in out) for k in ARMS},experts=CODES,
                blocks=out,weights=checkpoints,traces=traces,grids=M)


def compare(rows):
    def summarize(subset):
        total={name:sum(t["sums"][name] for t in subset) for name in ARMS}
        n=sum(x["n"] for x in subset)
        other={k:v for k,v in total.items() if k!="inherit"}
        best=min(other,key=other.get)
        winners=[k for k,v in other.items() if v<=total["inherit"]]
        d=n*M*M
        return dict(n=n,best=best,not_beaten=winners,beat_all=not winners,
                    delta_reset=total["inherit"]-total["reset"],
                    gap_best=total["inherit"]-other[best],
                    brier_p12={k:half(10**12*v,d) for k,v in total.items()})
    full=summarize(rows)
    drop=[summarize(rows[:j]+rows[j+1:]) for j in range(4)]
    parts=[summarize([v]) for v in rows]
    check(parts[0]["delta_reset"]==0 and rows[0]["changes"]==0)
    net=all(t["delta_reset"]<0 for t in parts[1:])
    cross=all(t["beat_all"] for t in drop+[full])
    return dict(full=full,delete=drop,parts=parts,retention=net,cross=cross,passed=net and cross)


def main(path):
    labels,src=read(path)
    saved=json.loads((HERE/"reg68_lock.json").read_bytes())
    check(saved["source"]==src)
    info=reconstruct(labels)
    check(saved["result"]==dict(traces=info["traces"],n=N))
    expected=(HERE/"reg68_score.json").read_bytes()
    check(wire(dict(result=info,source=src))==expected)
    return dict(verified=hashlib.sha256(expected).hexdigest(),**compare(info["blocks"]))


if __name__=="__main__":
    sys.stdout.buffer.write(wire(main(Path(sys.argv[1]))))
