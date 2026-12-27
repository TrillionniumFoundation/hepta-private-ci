"""Independent pointwise reference for the discrete stop and local-curvature ablations."""
from fractions import Fraction as F
import json
from pathlib import Path
import sys

from catalog_prior import check, S, L
from dyadic_stop import data
from minimax_catalog import bounds
from pair_risk import table, W


HERE = Path(__file__).resolve().parent
UNIT = 10**18


def ceiling(x):
    return -((-x.numerator*UNIT)//x.denominator)


def compare(repo):
    claimed = json.loads((HERE/"dyadic_stop.json").read_bytes())
    report = []
    trials = 0
    for item,(seed,spec,count,_,curve) in zip(claimed["families"],data(repo),strict=True):
        check(seed==item["seed"])
        r,d,g = spec["r"],spec["den"],spec["gamma"]
        def deriv(t,radius):
            x = (F(t,S)-F(r,128))*1024
            width = F(radius*1024,S)
            out = [bounds(r,d,g,j,(x-width,x+width)) for j in (-1,0,1)]
            return (tuple(sum(n*z[0][k] for n,z in zip(count,out))*1024/12 for k in (0,1)),
                    sum(n*z[1][0] for n,z in zip(count,out))*1024**2/12)
        _,ellwide = deriv(0,L)
        check(ellwide>0)
        f,_ = table(spec)
        def value(t):
            return tuple(F(sum(n*y[k] for n,y in zip(count,f(t))),12*W) for k in (0,1))
        marked = []
        expected = [0]+[i+1 for i,v in enumerate(curve[:-1]) if v["accepted"]]
        jobs = [dict(zip(claimed["fields"],values,strict=True)) for values in item["jobs"]]
        check(expected==[v["used"] for v in jobs])
        for job in jobs:
            t,m = job["x"],job["step"]
            current = curve[job["used"]]
            check(current["parameters_q32"]==[t,t] and m==current["step_q32"])
            check(abs(t)+m<=L)
            val = value(t)
            dr,_ = deriv(t,0)
            signal = max(map(abs,dr))
            check(dr[0]*dr[1]>0)
            exact = True
            margins = []
            for i in range(m.bit_length()):
                for sign in (-1,1):
                    u = sign*(1<<i)
                    check(-L<=t+u<=L)
                    if sign*dr[0]<=0:
                        continue
                    diff = value(t+u)
                    dot = sorted(a*F(u,S) for a in dr)
                    check(dot[0]>0)
                    low = diff[0]-val[1]-dot[1]/4
                    high = diff[1]-val[0]-dot[0]/4
                    trials += 1
                    check(high<F(1,10**12) or low>=F(1,10**12))
                    if low>=F(1,10**12):
                        exact = False
                    margins.append(high)
            check(exact==job["certified"])
            check(not job["rounding"] or exact)
            check(not job["discrete"] or exact)
            if exact:
                _,ell = deriv(t,m)
                _,fixed = deriv(t,1<<27)
                check(min(ell,fixed)>0)
                a = F(3,4)*signal
                controls = dict(full=ellwide,initial=fixed,local=ell)
                q = {k:ceiling(a*a/(4*b)) for k,b in controls.items()}
                check(max(margins)*UNIT<=job["native_up"])
                marked.append(dict(used=job["used"],unconstrained=q,exact_upper=ceiling(max(margins)),
                                   q18_upper=job["native_up"]))
        last = max([0]+[i+1 for i,row in enumerate(curve) if row["accepted"]])
        check(bool(marked) and marked[0]["used"]==last)
        report.append(dict(seed=seed,last=last,**marked[0]))
    return dict(checked_states=claimed["checks"],candidate_points=trials,records=report,
                tail_lower_bound_calls=2*sum(r["last"] for r in report),
                within={k:sum(r["unconstrained"][k]<1000000 for r in report)
                        for k in ("full","initial","local")})


if __name__=="__main__":
    print(json.dumps(compare(Path(sys.argv[1])),sort_keys=True,separators=(",",":")))
