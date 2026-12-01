"""Equal two-arm information budgets and shape-constrained multinomial fitting."""
import json
import numpy as np
from scipy.optimize import minimize
from race import T,draw,marginal,observed_curve,single_lag

def shape_fit(times):
    bins=len(T)-1;X=np.zeros((2,bins,2*bins));y=[];alive=[]
    for arm,t in enumerate(times):
        for k in range(bins):
            X[arm,k,bins+k]=1.
            if k>=arm:X[arm,k,k-arm]=1.
        counts=np.bincount(np.searchsorted(T[1:],t,'left'),minlength=bins+1)+.5
        y.append(counts[:-1]);alive.append(np.cumsum(counts[::-1])[::-1][1:])
    X=X.reshape(-1,2*bins);alive=np.ravel(alive);y=np.ravel(y)
    def obj(g):
        h=X@g
        value=alive@h-y@np.log(-np.expm1(-h))
        d=X.T@(alive-y/np.expm1(h))
        return value,d
    result=minimize(obj,np.full(2*bins,.1),method='L-BFGS-B',jac=True,bounds=[(1e-10,10.)]*(2*bins),
        options=dict(maxiter=1000,ftol=2e-13,gtol=2e-7))
    assert result.success
    v=np.exp(-np.cumsum(result.x.reshape(2,bins),axis=1))
    return np.column_stack([np.ones(2),v])

def run():
    truth=np.stack([marginal(T,j) for j in (0,1)])
    out={}
    for i,case in enumerate(['independent','shared','opposite']):
        rng=np.random.default_rng(62305+i);scores=[]
        for rep in range(36):
            time=[draw(rng,2048,d,case)[0] for d in [0.,.5,4.,-4.]]
            b,d,p,m=[observed_curve(t) for t in time]
            curves=[single_lag(b,d),shape_fit(time[:2]),np.stack([b/p,p]),np.stack([m,p])]
            scores.append([np.max(abs(v-truth)) for v in curves])
        arr=np.array(scores)
        out[case]=dict(median=np.median(arr,axis=0).tolist(),q90=np.quantile(arr,.9,axis=0).tolist(),all=arr.tolist())
    return dict(order=['one_lag','one_lag_shape_likelihood','baseline_and_one_long_delay','both_long_delays'],
        total_paths_per_pair=4096,replicates=36,results=out)

if __name__=='__main__':print(json.dumps(run(),indent=2,allow_nan=False))
