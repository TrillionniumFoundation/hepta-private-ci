"""Post-score representational lower bound on Site C. No model is installed."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import lsq_linear

from room_data import check,digest,encode
from site_data import FRONTIER,HERE,N,label,raw,read
from site_native import Q,PINS,bound,case

SCALE = 10**12
BOX = [(-Q,Q)]*24+[(Q//4,3*Q//4)]
QUANT = F(67,4*Q)


def mass_error(x,weights):
    # Upper bound on a score change from moving query AND key anywhere in the box.
    check(max(abs(z) for row in x for z in row)<=Q//48 and len(x)==16,"fixed A1 domain")
    ticks = 0
    for i in range(16):
        a = i*(i+1)//2
        ws = weights[a:a+i+1]
        reference = sum(ws)
        minmass = numerator = 0
        totals = [sum(t*row[k] for t,row in zip(ws,x)) for k in range(12)]
        for j,w in enumerate(ws):
            d = 1+8*(i-j)//5
            low,high = (15*Q//16)//d,(17*Q//16)//d
            check(low<=w<=high,"bounded causal weights")
            minmass += low
            radius = max(w-low,high-w)
            distance = sum(abs(v*reference-s) for v,s in zip(x[j],totals,strict=True))
            numerator += radius*distance
        denominator = 32*minmass*reference*Q
        ticks += (SCALE*numerator+denominator-1)//denominator
    return ticks


def bound_at(data,theta):
    check(len(theta)==25 and all(lo<=v<=hi and type(v) is int for v,(lo,hi) in zip(theta,BOX)),
          "feasible tangent point")
    h,b,n,y = (data[k] for k in ("gram","xy","n","positives"))
    hz = [sum(row[j]*theta[j] for j in range(25)) for row in h]
    loss = sum(theta[j]*(hz[j]-2*Q*Q*b[j]) for j in range(25))+y*Q**4
    gradient = [2*(hz[j]-Q*Q*b[j]) for j in range(25)]
    gap = sum(g*(w-(lo if g>=0 else hi)) for w,g,(lo,hi) in zip(theta,gradient,BOX,strict=True))
    check(gap>=0 and loss>=0,"nonnegative")
    tangent = F(loss-gap,n*Q**4)
    fixed = tangent-2*QUANT
    any_qk = fixed-2*F(data["shift_upper_ticks"],n*SCALE)
    return dict(theta=theta,loss_numerator=loss,gap_numerator=gap,denominator=n*Q**4,
                lower_surrogate=float(tangent),fixed_query_key=float(fixed),
                any_query_key=float(any_qk),exact=str(any_qk))


def data_and_result(view,abi,archive):
    for k in ("signed_oracle.py","fraction_oracle.py"):
        check(digest((abi/k).read_bytes())==PINS[k],"oracle")
    sys.path.insert(0,str(abi.resolve()))
    import signed_oracle
    import fraction_oracle
    trainer = read(HERE/"site_training.json")
    selected = trainer["selected"]["models"][1]
    samples = bound(view/"test_features","c.json")
    rows = raw(archive)
    y = [label(rows[i+16]) for i in range(FRONTIER,N-16,17)]
    phi,shift = [],[]
    for sample in samples:
        c = case(sample,selected)
        ref = signed_oracle.forward_and_eligibility(c)
        exact = fraction_oracle.analyze(c)
        check(ref["phi"]==exact["phi"] and ref["weights"]==exact["weights"],"features")
        phi.append(ref["phi"])
        shift.append(mass_error(c["x"],ref["weights"]))
    n = len(phi)
    check(n==len(y)==211,"test horizon")
    gram = [[sum(p[i]*p[j] for p in phi) for j in range(25)] for i in range(25)]
    xy = [sum(p[i]*t for p,t in zip(phi,y,strict=True)) for i in range(25)]
    data = dict(gram=gram,xy=xy,n=n,positives=sum(y),shift_upper_ticks=sum(shift),
                max_shift_upper_ticks=max(shift),rows=digest(encode([phi,y,shift])))
    # Secondary relaxation point chosen after scoring, never a candidate in the trial.
    # Its numerical quality can change tightness, never validity of the inequality.
    z = lsq_linear(np.array(phi,dtype=float)/Q,np.array(y,dtype=float),
                   bounds=(np.array([a for a,b in BOX])/Q,np.array([b for a,b in BOX])/Q),
                   method="bvls",tol=1e-12,max_iter=1000)
    point = np.rint(Q*z.x).astype(np.int64).tolist()
    refs = {"training_selection":selected["theta"],"posthoc_tangent":point}
    return dict(statistics=data,points={k:bound_at(data,c) for k,c in refs.items()},
                trial=digest((HERE/"site_score.json").read_bytes()),scale=SCALE,
                observational=True)


def verify(doc):
    check(doc["scale"]==SCALE and doc["trial"]==digest((HERE/"site_score.json").read_bytes()),"pin")
    data = doc["statistics"]
    h = data["gram"]
    check(h==list(map(list,zip(*h))) and h[24][24]==data["n"]*Q*Q and
          data["xy"][24]==data["positives"]*Q and 0<=data["shift_upper_ticks"]
          <=data["n"]*data["max_shift_upper_ticks"],"moments")
    t = read(HERE/"site_training.json")
    check(doc["points"]["training_selection"]["theta"]==t["selected"]["models"][1]["theta"],
          "original head")
    for r in doc["points"].values():
        check(r==bound_at(data,r["theta"]),"exact integer recomputation")
    return True


if __name__=="__main__":
    if len(sys.argv)==1:
        print(verify(read(HERE/"site_bound.json")))
    else:
        result = data_and_result(*(Path(k) for k in sys.argv[1:]))
        verify(result)
        print(json.dumps(result,sort_keys=True,indent=2))
