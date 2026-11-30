"""Independent product-of-survivals reconstruction for all primary donor windows."""
import argparse
import json
import math
from pathlib import Path
import numpy as np
import study

def explicit(h,y):
    survival=1.
    for hazard,occ in zip(h,y):
        if occ:return (1-survival,survival*(-math.expm1(-hazard)))
        survival*=math.exp(-hazard)
    return 1-survival,survival

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--base',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();seal=study.read(a.out/'seal.json');by=study.read(a.out/'donor-curves.json')
    blocks,y,_=study.layout(a.base,'held')
    e=0.;cdf_err=0.;total=0
    with np.load(a.base/'ephys-followup/results/native-held.npz') as p:
        for tag in study.METHODS:
            raw=p[tag];v=seal['methods'][tag]
            for mode,(alpha,beta) in [('raw',(0,1)),('calibrated',(v['alpha'],v['beta']))]:
                # Reconstruct directly from archived probabilities; no study.hazard/summarize reuse.
                haz=np.exp(alpha)*np.power(-np.log1p(-raw),beta)
                incl={}
                for donor,_,start,end,_ in blocks:
                    target=incl.setdefault(str(donor),[])
                    for i in range(start,end-39,40):target.append(explicit(haz[i:i+40],y[i:i+40]))
                for d,intervals in incl.items():
                    arr=np.array(intervals);ref=by[tag][mode]['40'][d]
                    nll=-float(np.log(arr[:,1]).mean())
                    f=np.mean(np.minimum(np.maximum((np.arange(1,100)[None,:]/100-arr[:,0,None])/arr[:,1,None],0),1),0)
                    assert ref['n']==len(intervals)
                    e=max(e,abs(nll-ref['nll']));cdf_err=max(cdf_err,float(abs(f-ref['cdf']).max()));total+=len(intervals)
    # A forecast allocates every possible first bin a disjoint category; including censoring gives a uniform mixture.
    hr=np.array([.4,.7,.01,.002,.3,.02]);n=len(hr);categories=np.eye(n,dtype=bool).tolist()+[[False]*n]
    edges=np.array([explicit(hr,yy) for yy in categories]);u=np.linspace(0,1,1024)
    mixture=(edges[:,1,None]*np.clip((u-edges[:,0,None])/edges[:,1,None],0,1)).sum(0)
    uniform=float(abs(mixture-u).max());assert e<2e-12 and cdf_err<2e-12 and uniform<1e-14
    study.dump(a.out/'verification.json',dict(primary_window_model_state_records=total,max_abs_donor_nll_difference=e,
        max_abs_donor_cdf_difference=cdf_err,oracle_all_categories_mixture_vs_uniform_max=uniform))
if __name__=='__main__':main()
