"""Score held, newly recovered mid-window observations with frozen conditional processes."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import numpy as np
from numpy.polynomial.legendre import leggauss
from scipy.special import log_ndtr, logsumexp
from stopped_voltage import FILES, LOG2PI, coordinates, read, survival
from path_law import RAT
from weighted_endpoints import compare

NODES, WEIGHTS = leggauss(40)

def log_kernel(a,mu,t,y):
    return -.5*(LOG2PI+np.log(t)+(y-a-mu*t)**2/t)+np.log(-np.expm1(-2*a*y/t))

def log_hit(a,mu,t):
    return np.log(a)-.5*(LOG2PI+3*np.log(t)+(a+mu*t)**2/t)

def log_odds(a,mu,t,y):
    """Use two genuine tails; integrate the lower tail when subtracting from one loses precision."""
    t=np.broadcast_to(np.asarray(t,dtype=float),a.shape)
    sd=np.sqrt(t)
    m=a+mu*t
    first=log_ndtr((m-y)/sd)
    ratio=-2*mu*a+log_ndtr((m-2*a-y)/sd)-first
    if np.any(ratio>=0):
        raise FloatingPointError("image-term cancellation")
    ls=survival(a,mu,t)
    upper=first+np.log(-np.expm1(ratio))-ls
    small=upper>-.001
    lower=np.empty_like(upper)
    lower[~small]=np.log(-np.expm1(upper[~small]))
    if np.any(small):
        z=y[small]
        offset=m[small]-z
        dt=t[small]
        width=np.minimum(z,120*dt/(np.sqrt(np.maximum(offset,0.)**2+120*dt)+np.maximum(offset,0.)))
        yy=z[:,None]-(1-NODES)*width[:,None]/2
        logweights=np.log(WEIGHTS*width[:,None]/2)
        lower[small]=logsumexp(logweights+log_kernel(a[small,None],mu[small,None],t[small,None],yy),axis=1)-ls[small]
        # Recover the well conditioned upper probability near one.
        upper[small]=np.log1p(-np.exp(lower[small]))
    return lower-upper

def map_inverse(a,mu,ae,me,t,ye):
    target=log_odds(ae,me,t,ye)
    lo=np.full_like(a,-700.)
    hi=np.maximum(a+mu*t,0.)+10*np.sqrt(t)
    for _ in range(20):
        more=log_odds(a,mu,t,hi)<target
        if not more.any():break
        hi[more]*=2
    else: raise ValueError("Could not enclose terminal quantile")
    hi=np.log(hi)
    for _ in range(62):
        mid=(lo+hi)/2
        more=log_odds(a,mu,t,np.exp(mid))<target
        lo=np.where(more,mid,lo)
        hi=np.where(more,hi,mid)
    answer=np.exp((hi+lo)/2)
    err=np.max(abs(log_odds(a,mu,t,answer)-target))
    if err>1e-6:
        idx=np.argmax(abs(log_odds(a,mu,t,answer)-target))
        raise ValueError(("Inverse CDF residual",err, float(answer[idx]),float(target[idx]),float(a[idx]),float(mu[idx])))
    return answer,float(err)

def terminal(a,mu,t,y,ev,logjac):
    ls=survival(a,mu,t)
    timing=ls.copy()
    timing[ev]=log_hit(a[ev],mu[ev],t[ev])
    joint=timing.copy()
    j=~ev
    if j.any():
        joint[j]=log_kernel(a[j],mu[j],t[j],y[j])+logjac[j]
    return timing,joint

def age_scores(w,mid,geo,params,age):
    ix=w.t>age
    am=np.asarray([r[(5,10,15).index(age)] or np.nan for r in mid],float)[ix]
    assert np.all(am>0)
    trans,jac=geo
    start=trans(w.x[ix]);obs=trans(am);end=trans(w.y[ix]);ev=w.hit[ix]; t=w.t[ix]-age
    b,e=params
    a=b[0]*start; ae=e[0]*start
    mu=w.design[ix]@b[1:];me=w.design[ix]@e[1:]
    j_end=np.log(jac(w.y[ix]))
    bt,bj=terminal(b[0]*obs,mu,t,b[0]*end,ev,np.log(b[0])+j_end)
    et,ej=terminal(e[0]*obs,me,t,e[0]*end,ev,np.log(e[0])+j_end)
    qmid,resid=map_inverse(a,mu,ae,me,float(age),e[0]*obs)
    newt=np.empty_like(t)
    newj=np.empty_like(t)
    newt[ev]=log_hit(qmid[ev],mu[ev],t[ev])
    newj[ev]=newt[ev]
    j=~ev
    z,err=map_inverse(a[j],mu[j],ae[j],me[j],20.,e[0]*end[j])
    original_e=log_kernel(ae[j],me[j],20.,e[0]*end[j])-survival(ae[j],me[j],20.)
    original_b=log_kernel(a[j],mu[j],20.,z)-survival(a[j],mu[j],20.)
    newj[j]=log_kernel(qmid[j],mu[j],t[j],z)+original_e-original_b+np.log(e[0])+j_end[j]
    newt[j]=survival(qmid[j],mu[j],t[j])
    arms={"timing_head":(bt,bj,b[0]*obs,mu),"voltage_head":(et,ej,e[0]*obs,me),
          "restart":(bt,bt+ej-et,b[0]*obs,mu),"transport":(newt,newj,qmid,mu)}
    ids=w.donor[ix]
    out={}
    for arm,(tt,jj,cur,mm) in arms.items():
        p=-np.expm1(survival(cur,mm,20-age))
        tab={}
        for person in np.unique(ids):
            z=ids==person
            tab[person]=[float(-jj[z].mean()),float(-tt[z].mean()),float(p[z].sum()),int(ev[z].sum()),int(z.sum())]
        avg=np.mean(list(tab.values()),axis=0)
        out[arm]=dict(joint_nll=float(avg[0]),time_nll=float(avg[1]),expected=float(p.sum()),observed=int(ev.sum()),n=len(t),donors=tab)
    out["inverse_max_logodds_error"]=max(resid,err)
    out["transport_minus_restart"]={k:compare(out["restart"]["donors"],out["transport"]["donors"],i) for i,k in enumerate(["joint","time"])}
    return out

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("data",type=Path)
    ap.add_argument("output",type=Path)
    args=ap.parse_args()
    fits=json.loads(Path(__file__).with_name("results.json").read_text())
    mids=json.loads((args.data/"midpoints.json").read_text())
    out={}
    for geom in ("flat","native_prices"):
        geo=coordinates(geom)
        pars=[np.array(fits[geom]["fits"][r]["parameters"]) for r in ("0.0","1.0")]
        out[geom]={}
        for name,(nm,sha) in {"rat":RAT,"sixth":FILES["sixth"]}.items():
            w=read(args.data/nm,sha)
            rows=[r for d in sorted(mids[name]) for r in mids[name][d]["mid"]]
            assert len(rows)==len(w.x)
            ds={}
            for a in (5,10,15):
                ds[a]=age_scores(w,rows,geo,pars,a)
                print(geom,name,a,[(k,round(ds[a][k]["joint_nll"],5),round(ds[a][k]["time_nll"],5)) for k in ("restart","transport")],ds[a]["inverse_max_logodds_error"],flush=True)
            out[geom][name]=ds
    out["raw_verification"]={name:dict(samples=sum(len(r["mid"]) for r in d.values()),raw_hashes={k:v["raw_sha256"] for k,v in d.items()},max_original_row_error=max(v["error"] for v in d.values())) for name,d in mids.items()}
    args.output.write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")

if __name__=="__main__":
    main()
