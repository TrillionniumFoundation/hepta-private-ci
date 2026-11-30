"""Exact finite-grid count observability under the deployed 12-state transport.

Hold the original cell's drift fixed to its no-drive coefficient. Include its
discrete refractory reservoir, then ask how much two initial distributions
can differ in a count tail after matching their original financial readouts.
"""
import json
from pathlib import Path

import numpy as np
from scipy.special import ndtr

from strict_bank_span import bound

HERE=Path(__file__).resolve().parent


def step(grid, drift, dt=.25, sigma=.25, release=.27):
    span=sigma*np.sqrt(dt)
    x=grid[:,None]
    edge=np.arange(len(x))*.1
    reflected=np.exp(-2*drift*x/sigma**2)
    right=ndtr((x+dt*drift-edge)/span)-reflected*ndtr((-x+dt*drift-edge)/span)
    survive=np.maximum(0, np.c_[right[:,:-1]-right[:,1:],right[:,-1]])
    hit=np.clip(ndtr((-x-dt*drift)/span)+reflected*ndtr((-x+dt*drift)/span),0,1).ravel()
    survive*=((1-hit)/survive.sum(1))[:,None]
    n=len(grid)
    no_event=np.zeros((n+1,n+1))
    no_event[:n,:n]=survive
    no_event[-1,-1]=1-release
    no_event[-1,4]=release
    event=np.zeros_like(no_event)
    event[:n,-1]=hit
    np.testing.assert_allclose((no_event+event).sum(1),1,atol=2e-15)
    return no_event,event,hit


def tails(no_event,event,horizons):
    # tail[t,k,i] = Pr_i(N_t>=k), including the reservoir i=12.
    n=max(horizons)
    previous=np.zeros((n+1,len(no_event)));previous[0]=1
    expected=np.zeros(len(no_event))
    weight=no_event+event
    per_step=event.sum(1)
    rows={}
    for t in range(1,n+1):
        current=np.ones_like(previous)
        current[1:]=(no_event@previous[1:].T+event@previous[:-1].T).T
        expected=per_step+weight@expected
        np.testing.assert_allclose(current[1:].sum(0),expected,atol=3e-14)
        assert np.max(current[1:]-current[:-1])<2e-15
        if t in horizons:rows[t]=current.copy()
        previous=current
    return rows


def main():
    curves=json.loads((HERE/"strict-bank-curves.json").read_text())
    x,e,p=(np.array(curves[n]) for n in ("grid","equity","put"))
    no,event,hit=step(x,drift=-.025)
    horizons=(1,2,4,8,16,32)
    result={"bank":curves["sha256"],"drift":-.025,"dt":.25,"sigma":.25,
            "reservoir_release":.27,"reset_grid_index":4,"observations":{}}
    for t,a in tails(no,event,horizons).items():
        for k in (1,2,3):
            f=a[k,:-1]
            if np.ptp(f)<1e-10:continue
            row={"statewise_min":float(f.min()),"statewise_max":float(f.max()),"conditions":{}}
            for name,features in (
                ("mean_equity_put",[x,e,p]),
                ("mean_equity_put_and_one_step_hit",[x,e,p,hit]),
                ("mean_variance_equity_put_and_one_step_hit",[x,x*x,e,p,hit]),
            ):
                design=np.stack([np.ones_like(x),*features],axis=1)
                basis,_=np.linalg.qr(design)
                residual=f-basis@(basis.T@f)
                scale=np.max(np.abs(residual))
                if scale<1e-12:
                    witness=np.zeros_like(x);witness[0]=1
                    cert={"max_difference":0.,"fraction_of_full_range":0.,
                          "upper_bound":float(2*scale),"absolute_gap":float(2*scale),
                          "positive_witness":witness.tolist(),"negative_witness":witness.tolist()}
                else:
                    ans=bound(residual/scale,list(basis[:,1:].T),x,e,p)
                    u,v=(np.array(ans[j]) for j in ("positive_witness","negative_witness"))
                    np.testing.assert_allclose(design.T@(u-v),0.,atol=1e-8)
                    optimum=float(f@(u-v))
                    upper=float(scale*ans["dual_upper_bound"])
                    assert abs(upper-optimum)<2e-8
                    cert={"max_difference":optimum,"fraction_of_full_range":float(optimum/np.ptp(f)),
                          "upper_bound":upper,"absolute_gap":abs(upper-optimum),
                          "positive_witness":u.tolist(),"negative_witness":v.tolist()}
                row["conditions"][name]=cert
            result["observations"][f"steps_{t}_at_least_{k}"]=row
    print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
