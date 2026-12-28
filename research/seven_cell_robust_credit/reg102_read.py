"""Use byte-address HIA inference only for the exact V6 three-channel code layout."""
from hashlib import sha256,shake_256
from itertools import product
from fractions import Fraction
from pathlib import Path
import json
import numpy as np
from reg93_memory import key_digest
from reg98_core import output,state
from reg100_core import TAG
from lineage_arithmetic import sealed_load
from lineage_source import check

Q=4096
K=Fraction("1182.404330168")
ZERO=1<<54
RANGE=1<<50
W=1<<27
CUT=2382000
BAD=(1<<64)-1
HERE=Path(__file__).resolve().parent


def load(folder,handles):
    raw=(folder/"manifest.json").read_bytes()
    check(sha256(raw).hexdigest()=="a4617a64c19b19ca1854530e116ef58737334dc91f0dad5fd9a359860a952dfb")
    check(raw==(HERE/"reg102_native.json").read_bytes())
    fn={}
    for name,item in json.loads(raw)["artifacts"].items():
        check(sha256((HERE/item["source"]).read_bytes()).hexdigest()==item["source_sha256"])
        fn.update(sealed_load(folder/(name+".so"),item,handles,{name:3}))
    check(set(fn)=={"memaddr","memcode"})
    return fn["memaddr"],fn["memcode"]


def bind(c,pin):
    check(c.kind=="semantic" and c.dimension==64 and c.hidden==8)
    check(c.threshold==.5 and c.acceptance_enabled and c.calibration is None)
    check(c.training_receipt["kind"]==TAG and c.training_receipt["state"]==state(c)==pin)
    check(np.array_equal(c.B,output(len(c.catalog))) and c.b.shape==(len(c.catalog),) and not c.b.any())
    check(c.lineage_sources==sorted(set(s for ids in c.supports.values() for s in ids)))
    check(all(len(v)==1 for v in c.supports.values()))
    values=np.rint(c.A[:,:3].astype(np.float64)*Q)
    check(np.isfinite(values).all() and abs(values).max()<=W)
    weights=values.astype(np.int64).T.tolist()
    biases=[round(K*Q*Fraction(float(x))) for x in c.a[:3]]
    check(max(map(abs,biases))<=W)
    return weights,biases


def read(fn,model,key,supports,catalog):
    h=key_digest(key)
    if h not in supports:
        return None
    step,decode=fn
    w,b=model
    raw=shake_256(bytes.fromhex(h)).digest(64)
    acc=[]
    for coeff,offset in zip(w,b,strict=True):
        z=ZERO+offset
        for u,v in zip(raw,coeff,strict=True):
            z=step(z,u,v+W)
            if z==BAD:
                return None
        acc.append(z)
    j=decode(*acc)
    if j==BAD or j>=len(catalog):
        return None
    return j,catalog[j],supports[h],acc


def boundary(fn):
    step,decode=fn
    lo,hi=ZERO-RANGE,ZERO+RANGE
    calls=refused=0
    for z,x,w in product([0,lo-1,lo,ZERO,hi,hi+1,BAD],[0,1,127,128,254,255,256,BAD],
                         [0,W-1,W,W+1,2*W,2*W+1,BAD]):
        ok=lo<=z<=hi and x<=255 and w<=2*W
        check(step(z,x,w)==(z+(2*x-255)*(w-W) if ok else BAD))
        calls+=1
        refused+=int(not ok)
    test=[0,lo-1,lo,ZERO-CUT-1,ZERO-CUT,ZERO-CUT+1,ZERO,ZERO+CUT-1,ZERO+CUT,ZERO+CUT+1,hi,hi+1,BAD]
    for v in product(test,repeat=3):
        ok=all(CUT<=abs(z-ZERO)<=RANGE for z in v)
        check(decode(*v)==(sum((1<<i) for i,z in enumerate(v) if z>ZERO) if ok else BAD))
        calls+=1
        refused+=int(not ok)
    key="bound"
    supports={key_digest(key):["source"]}
    zeros=[[0]*64 for _ in range(3)]
    check(read(fn,(zeros,[CUT]*3),key,supports,list(range(7))) is None)
    check(read(fn,(zeros,[CUT]*3),key,supports,list(range(8)))[:3]==(7,7,["source"]))
    check(read(fn,(zeros,[CUT]*2+[0]),key,supports,list(range(8))) is None)
    check(read(fn,(zeros,[CUT]*3),"unwritten",supports,list(range(8))) is None)
    check(CUT>Fraction(49,100)*K*Q+Fraction(64*255+1,2))
    return dict(calls=calls,refused=refused,reads=4)
