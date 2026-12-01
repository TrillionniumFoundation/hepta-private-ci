"""Calibrate an internal Brownian clock to an exact calendar-time firing law."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy.special import log_ndtr
from stopped_voltage import FILES, coordinates, read, survival
from rolling_scores import age_scores,log_hit,log_kernel,log_odds
from path_law import RAT
from weighted_endpoints import compare

def firing_log_odds(a,m,t):
    sd=np.sqrt(t)
    lf=np.logaddexp(log_ndtr((-a-m*t)/sd),-2*m*a+log_ndtr((-a+m*t)/sd))
    return lf-survival(a,m,t)

def age(a,mu,t,c):
    target=firing_log_odds(a,mu,t)
    ones=np.ones_like(a);cm=np.full_like(a,c)
    hi=np.ones_like(a)
    for _ in range(120):
        more=firing_log_odds(ones,cm,hi)<target
        if not more.any():break
        hi[more]*=4
    else:raise ValueError("Unbracketed target hitting odds")
    hi=np.log(hi);lo=np.full_like(hi,-50.)
    for _ in range(56):
        mid=(lo+hi)/2
        more=firing_log_odds(ones,cm,np.exp(mid))<target
        lo=np.where(more,mid,lo);hi=np.where(more,hi,mid)
    answer=np.exp((lo+hi)/2)
    err=np.max(abs(firing_log_odds(ones,cm,answer)-target))
    if err>2e-6:raise ValueError(("Clock match error",err))
    return answer

def map_states(a,mu,t,a_e,me,t_e,ye):
    target=log_odds(a_e,me,t_e,ye)
    lo=np.full_like(a,-700.)
    hi=np.maximum(a+mu*t,0.)+10*np.sqrt(t)
    for _ in range(40):
        more=log_odds(a,mu,t,hi)<target
        if not more.any():break
        hi[more]*=2
    else:raise ValueError("Unbracketed transport")
    hi=np.log(hi)
    for _ in range(60):
        mid=(lo+hi)/2
        more=log_odds(a,mu,t,np.exp(mid))<target
        lo=np.where(more,mid,lo);hi=np.where(more,hi,mid)
    y=np.exp((hi+lo)/2)
    residual=float(np.max(abs(log_odds(a,mu,t,y)-target)))
    if residual>2e-6: raise ValueError(("low-tail transport precision",residual))
    return y

def score(w,middle,geo,par,c):
    alive=w.t>10.
    obs=np.asarray(middle,dtype=float)[alive]
    assert np.all(obs>0)
    b,e=par
    tr,jac=geo
    x=tr(w.x[alive]); y=tr(w.y[alive]); z=tr(obs)
    ab=b[0]*x; ae=e[0]*x; mb=w.design[alive]@b[1:]; me=w.design[alive]@e[1:]
    tc=w.t[alive];ev=w.hit[alive];ends=~ev
    if c=='original':
        a=ab;mu=mb;start=np.full_like(a,10);end=tc.copy();finish=np.full_like(a,20.);speed=np.zeros_like(a)
    else:
        a=np.ones_like(ab);mu=np.full_like(mb,c)
        start=age(ab,mb,10.,c);end=age(ab,mb,tc,c);finish=age(ab,mb,20.,c)
        speed=log_hit(ab,mb,tc)-log_hit(a,mu,end)
    dt=end-start
    assert np.all(dt>0)
    state=map_states(a,mu,start,ae,me,10.,e[0]*z)
    timing=np.empty_like(dt);joint=np.empty_like(dt)
    timing[ev]=log_hit(state[ev],mu[ev],dt[ev])+speed[ev]
    joint[ev]=timing[ev]
    timing[ends]=survival(state[ends],mu[ends],dt[ends])
    dest=map_states(a[ends],mu[ends],end[ends],ae[ends],me[ends],20.,e[0]*y[ends])
    q_observed=log_kernel(ae[ends],me[ends],20.,e[0]*y[ends])-survival(ae[ends],me[ends],20.)+np.log(e[0]*jac(w.y[alive][ends]))
    q_internal=log_kernel(a[ends],mu[ends],end[ends],dest)-survival(a[ends],mu[ends],end[ends])
    joint[ends]=log_kernel(state[ends],mu[ends],dt[ends],dest)+q_observed-q_internal
    prob=-np.expm1(survival(state,mu,finish-start))
    ids=w.donor[alive]
    tab={}
    for donor in np.unique(ids):
        ix=ids==donor
        tab[donor]=[float(-joint[ix].mean()),float(-timing[ix].mean()),float(prob[ix].sum()),int(ev[ix].sum())]
    means=np.mean(list(tab.values()),axis=0)
    return dict(joint_nll=float(means[0]),time_nll=float(means[1]),expected=float(prob.sum()),observed=int(ev.sum()),n=len(dt),donors=tab)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("data",type=Path);p.add_argument("output",type=Path)
    args=p.parse_args()
    inputs=json.loads((args.data/"clock-inputs.json").read_text())
    older=json.loads((args.data/"midpoints.json").read_text())
    inputs.update(older)
    fits=json.loads(Path(__file__).with_name("results.json").read_text())
    out={}
    for geom in ("flat","native_prices"):
        geo=coordinates(geom)
        par=[np.array(fits[geom]["fits"][i]["parameters"]) for i in ("0.0","1.0")]
        rows={}
        for name in ("train","fifth","sixth","rat"):
            ind=1 if name in older else 0
            md=[r[ind] for donor in sorted(inputs[name]) for r in inputs[name][donor]["mid"]]
            nm,sha=RAT if name=="rat" else FILES[name]
            w=read(args.data/nm,sha);ds={}
            candidates=("original",0.,-1.,-4.,-16.,-64.) if name=="train" else list(dict.fromkeys(("original",selected)))
            for c in candidates:
                ds[str(c)]=score(w,md,geo,par,c)
            if name=="train": selected=min(candidates,key=lambda k:ds[str(k)]["joint_nll"])
            ds["restart"]=age_scores(w,[[None,m,None] for m in md],geo,par,10)["restart"]
            paired={metric:compare(ds["original"]["donors"],ds[str(selected)]["donors"],i) for i,metric in enumerate(("joint","time"))}
            vs_restart={metric:compare(ds["restart"]["donors"],ds[str(selected)]["donors"],i) for i,metric in enumerate(("joint","time"))}
            rows[name]={"arms":ds,"paired_vs_original":paired,"paired_vs_restart":vs_restart}
            print(geom,name,selected,[(k,round(v["joint_nll"],5),round(v["time_nll"],5)) for k,v in ds.items()],flush=True)
        out[geom]=dict(selected=selected,cohorts=rows)
    args.output.write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
if __name__=="__main__":main()
