"""Exact frequency-readout compilation from first and second finite-alphabet wall moments."""
from dataclasses import replace
import json
from pathlib import Path
import sys
import time
import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp
from threadpoolctl import threadpool_limits

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent.parent))
from model import DRIVES
from pricing import Prices,Contract


def statistics(x,marks,compressed):
    features=[]
    for view in [x,x[:,:49],x[:,49:]]:
        if compressed:
            means=[]
            for seq in view:
                starts=np.r_[0,np.flatnonzero(np.diff(seq))+1]
                weight=np.diff(np.r_[starts,len(seq)])/len(seq)
                wall=marks[seq[starts]]
                means.append([weight@wall,weight@(wall**2)])
            features.append(np.array(means))
        else:
            z=marks[view]
            features.append(np.c_[z.mean(axis=1),(z*z).mean(axis=1)])
    return np.c_[np.ones(len(x)),np.concatenate(features,axis=1)]


def counts(x):
    return np.stack([np.mean(window==s,axis=1)
                     for window in [x,x[:,:49],x[:,49:]] for s in (1,2)],axis=1)


def fit(x,y):
    def objective(v):
        w=v.reshape(7,4);z=x@w;norm=logsumexp(z,axis=1)
        p=np.exp(z-norm[:,None]);p[np.arange(len(y)),y]-=1.
        grad=x.T@p/len(y);grad[1:]+=.005*w[1:]
        return np.mean(norm-z[np.arange(len(y)),y])+.0025*(w[1:]**2).sum(),grad.ravel()
    result=minimize(objective,np.zeros(28),jac=True,method='L-BFGS-B',options={'gtol':1e-9})
    if not result.success:raise RuntimeError(result.message)
    return result.x.reshape(7,4),int(result.nit)


def run(data):
    c=Contract()
    prices=[Prices(replace(c,principal=c.principal*(1+.28*s))) for s in DRIVES]
    walls=np.array([p.boundary for p in prices])
    marks=(walls-walls[0])/walls[0]
    # P(numeric wall) interpolates the indicators of the two nonzero regimes.
    vand=np.array([[1.,b,b*b] for b in marks])
    coefficients=np.linalg.solve(vand,np.eye(3)[:,1:])
    transformation=np.zeros((7,6))
    for k in range(3):
        target=slice(2*k,2*k+2)
        transformation[0,target]=coefficients[0]
        transformation[2*k+1:2*k+3,target]=coefficients[1:]
    tr=counts(data['xtrain'])
    mean=tr.mean(axis=0);sd=np.maximum(tr.std(axis=0),.01)
    affine=np.c_[np.r_[1.,np.zeros(6)],transformation/sd]
    affine[0,1:]-=mean/sd
    start=time.perf_counter();head,it=fit(np.c_[np.ones(len(tr)),(tr-mean)/sd],data['ytrain'])
    fit_seconds=time.perf_counter()-start
    compiled=affine@head
    rows={}
    for split in ('train','dev','test'):
        x,y=data['x'+split],data['y'+split]
        ctr=counts(x);std=np.c_[np.ones(len(x)),(ctr-mean)/sd]
        m=statistics(x,marks,False);rle=statistics(x,marks,True)
        z=rle@compiled;norm=logsumexp(z,axis=1)
        rows[split]=dict(n=len(x),max_frequency_abs=float(abs(m@transformation-ctr).max()),
            dense_vs_rle=float(abs(m-rle).max()),max_logit_abs=float(abs(z-std@head).max()),
            nll=float(np.mean(norm-z[np.arange(len(y)),y])),accuracy=float(np.mean(z.argmax(axis=1)==y)))
    return dict(walls=walls.tolist(),centered_relative_marks=marks.tolist(),condition_number=float(np.linalg.cond(vand)),
                gram_coefficients=coefficients.tolist(),compiled_weights=compiled.tolist(),original_weights=head.tolist(),
                standardization_mean=mean.tolist(),standardization_scale=sd.tolist(),rows=rows,
                data_fit_iterations=it,solver_seconds=fit_seconds,
                first_moment_counterexample=dict(all_silent=0.,equal_up_down=float(np.mean(marks[1:])),
                                                 second_moment=float(np.mean(marks[1:]**2))))


if __name__=='__main__':
    with threadpool_limits(limits=1),np.load(HERE.parent/'classification.npz') as data:
        res=run(data)
    assert max(r['max_logit_abs'] for r in res['rows'].values())<1e-10
    print(json.dumps(res,indent=2))
