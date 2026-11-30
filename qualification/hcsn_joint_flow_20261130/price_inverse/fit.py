"""Estimate parameters from the released finite assay counts and quote measurements only."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import xlogy

from kernel import cdf,interpolate,rates

HERE=Path(__file__).resolve().parent
BOUNDS=((-3.,3.),(float(np.log(.004)),float(np.log(.4))))
STARTS=((-1.8,.04),(.3,.0625),(1.9,.12))


def categories(a,v,x,width,three):
    lo,dlo=cdf(a,v,x,1-width/2)
    hi,dhi=cdf(a,v,x,1+width/2)
    if three:
        return np.stack((lo,hi-lo,1-hi),axis=1),np.stack((dlo,dhi-dlo,-dhi),axis=1)
    return np.stack((hi-lo,1-(hi-lo)),axis=1),np.stack((dhi-dlo,dlo-dhi),axis=1)


def fit_mle(x,counts,width,three):
    counts=counts if three else np.stack((counts[:,1],counts[:,0]+counts[:,2]),axis=1)
    def objective(t):
        ps,dp=categories(t[0],np.exp(t[1]),x,width,three)
        if np.min(ps)<=0:
            return 1e10,np.zeros(2)
        val=-float(np.sum(xlogy(counts,ps)))
        grad=-np.sum((counts/ps)[...,None]*dp,axis=(0,1))
        return val,grad
    solutions=[minimize(objective,[a,np.log(v)],method="L-BFGS-B",jac=True,bounds=BOUNDS,
               options={"ftol":1e-14,"gtol":1e-7,"maxiter":160,"maxls":40}) for a,v in STARTS]
    converged=[s for s in solutions if s.success]
    if not converged:
        return {"status":"optimizer failure"}
    best=min(converged,key=lambda s:s.fun)
    bd=any(min(abs(z-lo),abs(z-hi))<1e-6 for z,(lo,hi) in zip(best.x,BOUNDS))
    return {"status":"valid","a":float(best.x[0]),"v":float(np.exp(best.x[1])),
            "boundary":bool(bd),"converged_starts":len(converged)}


def fit_record(args):
    rec,x,lo,hi=args
    counts=np.array(rec["counts"])
    n,width=rec["n"],rec["width"]
    g=-(rec["measured_log_quotes"][str(hi)][1]-rec["measured_log_quotes"][str(hi)][0])/(hi-lo)
    estimates={"quadratic":interpolate(x,counts[:,1]/(n*width)),
               "exact_center":fit_mle(x,counts,width,False),"exact_three":fit_mle(x,counts,width,True)}
    for row in estimates.values():
        if row["status"]=="valid":
            row["rT"],row["deltaT"]=rates(row["a"],row["v"],g)
    return {"replicate":rec["replicate"],"n":n,"width":width,"gamma":g,"fits":estimates}


def fit(data,out,jobs):
    import concurrent.futures
    records=json.loads(data.read_text())
    x=np.asarray(records["starts"])
    tasks=[(r,x,records["quote_x1"],records["quote_x2s"][0]) for r in records["records"]]
    if jobs==1:
        rows=list(map(fit_record,tasks))
    else:
        with concurrent.futures.ProcessPoolExecutor(max_workers=jobs) as pool:
            rows=list(pool.map(fit_record,tasks,chunksize=5))
    out.write_text(json.dumps(rows,separators=(",",":"))+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",type=Path,default=HERE/"measurements.json")
    p.add_argument("--out",type=Path,default=HERE/"fits.json")
    p.add_argument("--jobs",type=int,default=1)
    args=p.parse_args()
    fit(args.data,args.out,args.jobs)
