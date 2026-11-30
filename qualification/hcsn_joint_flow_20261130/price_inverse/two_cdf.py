"""New two-margin, same-horizon inverse using only binary first-passage observations."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path

import numpy as np
from scipy.optimize import brentq
from scipy.special import ndtr,log_ndtr

HERE=Path(__file__).resolve().parent


def scalar_cdf(a,lv,x):
    root=math.exp(lv/2)
    z1=-x/root-a*root
    z2=-x/root+a*root
    return float(ndtr(z1)+math.exp(-2*a*x+float(log_ndtr(z2))))


def _invert(x1,x2,p1,p2,s,u):
    if not (0<x1<=x2 and 0<s<=u and ((x1<x2) != (s<u))):
        raise ValueError("Vary exactly one of the two positive probe margins or deadlines")
    if not (0<p1<1 and 0<p2<1):
        return {"status":"endpoint probability"}
    if x2>x1 and math.log(p2)>=x2/x1*math.log(p1):
        return {"status":"above feasible curve"}
    if u>s and p2<=p1:
        return {"status":"nonincreasing cumulative frequency"}
    cap=-math.log(p1)/(2*x1)
    time_ratio=math.log(u/s)
    def at(t):
        a=cap+math.log(t)/x1
        logvol=brentq(lambda z:scalar_cdf(a,z,x1)-p1,-55.,55.,xtol=2e-13)
        return a,logvol
    def rhs(t):
        if t==0:
            return (0. if x2>x1 else 1.)-p2
        if t==1:
            return p1**(x2/x1)-p2
        a,lv=at(t)
        return scalar_cdf(a,lv+time_ratio,x2)-p2
    try:
        t=brentq(rhs,0.,1.,xtol=1e-14,rtol=1e-14)
        a,lv=at(t)
        v=math.exp(lv)/s
        err=max(abs(scalar_cdf(a,lv,x1)-p1),abs(scalar_cdf(a,lv+time_ratio,x2)-p2))
        if err>1e-9:
            return {"status":"bracket precision"}
    except (ValueError,OverflowError):
        return {"status":"bracket precision"}
    return {"status":"valid","a":a,"v":v,"max_cdf_residual":err}


def invert(x1,x2,p1,p2,s=1.):
    return _invert(x1,x2,p1,p2,s,s)


def invert_deadlines(x,s,u,p1,p2):
    return _invert(x,x,p1,p2,s,u)


def audit(data,truth_file,out):
    data=json.loads(data.read_text())
    truth=json.loads(truth_file.read_text())["true"]
    x=data["starts"]
    result={"post_protocol_theorem_check":True,"threshold":1.15,"cohorts":{},"exact_grid":{}}
    for a in (-3.,-1.,0.,.65,2.5):
        for v in (.01,.0529,.12):
            # At low crossing probability allow the exact FP64 inverse to report an inability.
            y=[scalar_cdf(a,math.log(v),t) for t in x]
            got=invert(x[0],x[2],y[0],y[2])
            result["exact_grid"][f"{a}_{v}"]=got|{"truth":[a,v]}
    for i,j in ((0,1),(0,2),(1,2)):
        for n in (64,512,4096):
            scores=[]
            for rec in data["records"]:
                if rec["width"]!=.30 or rec["n"]!=n:
                    continue
                prob=[sum(z[:2])/n for z in rec["counts"]]
                scores.append(invert(x[i],x[j],prob[i],prob[j],1.15))
            valid=[r for r in scores if r["status"]=="valid"]
            result["cohorts"][f"{i}{j}_{n}"]={"n":n,"margins":[x[i],x[j]],"status":dict(Counter(r["status"] for r in scores)),
                 "conditional_median_abs_a":float(np.median([abs(r["a"]-truth["a"]) for r in valid])),
                 "conditional_median_abs_v":float(np.median([abs(r["v"]-truth["v"]) for r in valid])),
                 "max_cdf_residual":max(r["max_cdf_residual"] for r in valid)}
    result["two_deadlines"]={}
    exact=[]
    for a in (-3.,-1.,0.,.65,2.5):
        for v in (.01,.0529,.12):
            x0=.23
            p1=scalar_cdf(a,math.log(.7*v),x0)
            p2=scalar_cdf(a,math.log(1.3*v),x0)
            got=invert_deadlines(x0,.7,1.3,p1,p2)
            exact.append(got|{"truth":[a,v]})
    result["exact_two_deadlines_grid"]=exact
    for width in (.1,.3,.6):
        for n in (64,512,4096):
            scores=[]
            for rec in data["records"]:
                if rec["width"]!=width or rec["n"]!=n:
                    continue
                before,center,_=rec["counts"][1]
                scores.append(invert_deadlines(x[1],1-width/2,1+width/2,before/n,(before+center)/n))
            valid=[r for r in scores if r["status"]=="valid"]
            result["two_deadlines"][f"{n}_{width}"]={"n":n,"margin":x[1],"width":width,
                  "status":dict(Counter(r["status"] for r in scores)),
                  "conditional_median_abs_a":float(np.median([abs(r["a"]-truth["a"]) for r in valid])),
                  "conditional_median_abs_v":float(np.median([abs(r["v"]-truth["v"]) for r in valid])),
                  "max_cdf_residual":max(r["max_cdf_residual"] for r in valid)}
    out.write_text(json.dumps(result,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",type=Path,default=HERE/"measurements.json");p.add_argument("--truth",type=Path,default=HERE/"validation.json")
    p.add_argument("--out",type=Path,default=HERE/"two_cdf.json");args=p.parse_args()
    audit(args.data,args.truth,args.out)
