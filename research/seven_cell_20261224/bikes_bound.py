"""Post-score lower bound over a single shared bounded head for 350 fixed cases."""
from fractions import Fraction as F
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import lsq_linear

from room_data import check,digest,encode
from site_bound import BOX,QUANT,SCALE,bound_at,mass_error
from site_data import HERE,read
from site_native import BASE,Q,case,PINS
from bikes_native import load,pin


def verify(doc):
    stats=doc["statistics"]
    g=stats["gram"]
    held=read(HERE/"bikes_results.json")
    check(doc["outcome"]==pin(held) and stats["n"]==held["n"]==350 and
          stats["positives"]==held["positives"] and doc["scale"]==SCALE and
          0<=stats["shift_upper_ticks"]<=350*stats["max_shift_upper_ticks"] and
          g==list(map(list,zip(*g,strict=True))) and g[24][24]==350*Q*Q and
          stats["xy"][24]==held["positives"]*Q,"moments")
    for b in doc["bounds"].values():
        check(b==bound_at(stats,b["theta"]),"integer tangent")
    lower=max(F(k["exact"]) for k in doc["bounds"].values())
    static=read(HERE/"niche_freeze.json")
    check(doc["static"]==pin(static),"forecast freeze")
    below=[]
    for j,k in enumerate(static["arms"]):
        z=sum((v[j]-t*2**20)**2 for (v,_),t in zip(static["streams"],held["outcomes"],strict=True))
        if F(z,350*2**40)<lower:
            below.append(k)
    return dict(exact=str(lower),lower=float(lower),strictly_below=below)


def derive(folder,abi):
    for name in ("signed_oracle.py","fraction_oracle.py"):
        check(digest((Path(abi)/name).read_bytes())==PINS[name],"reference")
    sys.path.insert(0,str(Path(abi).resolve()))
    import signed_oracle
    import fraction_oracle
    held=read(HERE/"bikes_results.json")
    y=held["outcomes"]
    phi,shifts=[],[]
    for row in load(folder,"future"):
        c=case(row,dict(theta=BASE))
        a=signed_oracle.forward_and_eligibility(c)
        b=fraction_oracle.analyze(c)
        check(a["weights"]==b["weights"] and a["phi"]==b["phi"],"rational consistency")
        phi.append(a["phi"])
        shifts.append(mass_error(c["x"],a["weights"]))
    gram=[[sum(p[i]*p[j] for p in phi) for j in range(25)] for i in range(25)]
    xy=[sum(p[i]*t for p,t in zip(phi,y,strict=True)) for i in range(25)]
    stats=dict(n=len(y),positives=sum(y),gram=gram,xy=xy,rows=pin([phi,y,shifts]),
               shift_upper_ticks=sum(shifts),max_shift_upper_ticks=max(shifts))
    z=lsq_linear(np.asarray(phi,dtype=float)/Q,np.asarray(y,dtype=float),
                 bounds=(np.asarray([a for a,b in BOX])/Q,np.asarray([b for a,b in BOX])/Q),
                 method="bvls",tol=1.e-12,max_iter=1000)
    point=np.rint(z.x*Q).astype(np.int64).tolist()
    point=[min(hi,max(lo,x)) for x,(lo,hi) in zip(point,BOX,strict=True)]
    bounds={k:bound_at(stats,v) for k,v in {"constant":BASE,"posthoc":point}.items()}
    doc=dict(statistics=stats,scale=SCALE,outcome=pin(held),
             static=pin(read(HERE/"niche_freeze.json")),bounds=bounds)
    verify(doc)
    return doc


if __name__=="__main__":
    result=derive(*sys.argv[1:]) if len(sys.argv)>1 else verify(read(HERE/"bikes_bound.json"))
    sys.stdout.buffer.write(encode(result))
