"""Bounded Q12 output layer and conservative margin test, executed as native HIA."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from lineage_arithmetic import sealed_load
from lineage_source import check
from reg93_edit import design
import numpy as np

Q=1<<12
W=1<<27
ZERO=1<<54
RANGE=1<<50
BAD=(1<<64)-1
HERE=Path(__file__).resolve().parent


def load(folder,handles):
    raw=(folder/"manifest.json").read_bytes()
    check(sha256(raw).hexdigest()=="29ad7a1c50b13a93c0ab739f6596cc2eb645e4b2c81324b9a7ca354f9df731f4")
    check(raw==(HERE/"reg94_native.json").read_bytes())
    fn={}
    for name,item in json.loads(raw)["artifacts"].items():
        check(sha256((HERE/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        fn.update(sealed_load(folder/(name+".so"),item,handles,{name:3}))
    check(set(fn)=={"memqstep","memqmargin"})
    return fn["memqstep"],fn["memqmargin"]


def bounds(step,decide):
    lo,hi=ZERO-RANGE,ZERO+RANGE
    cases=failures=0
    for z,u,v in product([0,lo-1,lo,ZERO,hi,hi+1,BAD],[0,Q-1,Q,2*Q,2*Q+1,BAD],
                         [0,W,W+1,2*W,2*W+1,BAD]):
        ok=lo<=z<=hi and u<=2*Q and v<=2*W
        check(step(z,u,v)==(z+(u-Q)*(v-W) if ok else BAD))
        failures+=int(not ok)
        cases+=1
    for err in [0,1,2,3,1<<34,(1<<34)+1,BAD]:
        cut=2*Q*Q+(err+1)//2
        ref=[0,lo-1,lo,ZERO,hi,hi+1,BAD]
        for b in ref:
            for a in ref+[b+cut+x for x in [-1,0,1] if b+cut+x<=BAD]:
                ok=lo<=a<=hi and lo<=b<=hi and err<=1<<34
                check(decide(a,b,err)==(int(a-b>=cut) if ok else BAD))
                failures+=int(not ok)
                cases+=1
    return dict(checked=cases,rejected=failures)


def certificate(fn,c,group):
    step,gate=fn
    real=design(c,group)
    weights=np.vstack((c.B,c.b)).astype(np.float64)
    ref=real@weights
    check(len(c.catalog)>1 and len(c.catalog)<=8)
    hq=np.rint(real*Q).astype(np.int64)
    wq=np.rint(weights*Q).astype(np.int64)
    check(abs(hq).max()<=Q and abs(wq).max()<=W)
    target=hq@wq
    total=0
    results=[]
    max_error=0.
    max_radius=0
    for n,h in enumerate(hq.tolist()):
        values=[]
        uncertainty=[]
        for col,w in enumerate(wq.T.tolist()):
            z=ZERO
            for a,b in zip(h,w,strict=True):
                z=step(z,a+Q,b+W)
                check(z!=BAD)
            value=z-ZERO
            total+=len(w)
            check(value==int(target[n,col]))
            values.append(value)
            upper=sum(abs(a)+abs(b)+1 for a,b in zip(h,w,strict=True))
            uncertainty.append(upper)
            gap=abs(ref[n,col]-value/Q**2)
            check(2*gap*Q**2<=upper+1.e-5)
            max_error=max(max_error,gap)
            max_radius=max(max_radius,upper)
        win=max(range(len(values)),key=values.__getitem__)
        accepted=True
        for j,v in enumerate(values):
            if j==win:
                continue
            extra=uncertainty[win]+uncertainty[j]
            a=gate(values[win]+ZERO,v+ZERO,extra)
            check(a==int(2*(values[win]-v)>=4*Q*Q+extra))
            accepted=accepted and bool(a)
        if accepted:
            check(int(ref[n].argmax())==win and ref[n,win]-np.delete(ref[n],win).max()>=2-1.e-10)
        results.append([int(c.catalog[win]==group[n][1]),int(accepted),int(ref[n].argmax()==win)])
    return dict(mac=total,pairs=len(group)*(len(c.catalog)-1),peak=round(max_error*10**9),
                max_bound=max_radius,counts=[list(map(sum,zip(*part,strict=True)))
                                             for part in [results[:24],results[24:]]])
