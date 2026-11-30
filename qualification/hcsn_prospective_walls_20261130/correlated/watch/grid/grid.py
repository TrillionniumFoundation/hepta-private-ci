"""Sampled-clock probability with two correlated constant-drift Gaussian coordinates."""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy.special import ndtri
from scipy.stats import multivariate_normal, qmc, rankdata

TIMES = np.arange(1,5)/4
ARMS = ('joint', 'independent', 'zeroDrift')
SEEDS = tuple(range(33890,33898))

def score(y, p):
    loss = np.where(y, -np.log(np.maximum(p,1e-12)), -np.log(np.maximum(1-p,1e-12)))
    n = int(y.sum())
    auc=(rankdata(p)[y].sum()-n*(n+1)/2)/(n*(len(y)-n))
    return {'brier':float(np.mean((p-y)**2)), 'nll':float(np.mean(loss)), 'auc':float(auc),
            'mean_forecast':float(p.mean())}

def sample(rows, seed):
    samples = qmc.Sobol(d=8, scramble=True, seed=seed).random_base2(14)
    increments=ndtri(samples).reshape(-1,2,4)/2
    # The following starts from zero, before adding per-case initial margin and drift.
    wx, wy=np.moveaxis(increments.cumsum(axis=-1),1,0)
    out=np.empty((len(rows),5))
    for i,r in enumerate(rows):
        a1,a2,b1,b2,rho=r['x'][:5]
        y2=rho*wx+np.sqrt(1-rho*rho)*wy
        hit1=np.any(wx<=-a1-b1*TIMES,axis=1)
        hit2=np.any(y2<=-a2-b2*TIMES,axis=1)
        hit2_ind=np.any(wy<=-a2-b2*TIMES,axis=1)
        no_drift=np.any((wx<=-a1)|(y2<=-a2),axis=1)
        out[i]=np.mean(hit1|hit2),np.mean(hit1|hit2_ind),np.mean(no_drift),np.mean(hit1),np.mean(hit2_ind)
    return out

def orthant(a,b,seed):
    cov=np.minimum.outer(TIMES,TIMES)
    return float(multivariate_normal.cdf(a+b*TIMES,mean=np.zeros(4),cov=cov,maxpts=600000,
                 abseps=2e-7,releps=2e-7,rng=np.random.default_rng(seed)))

def main(rows_path):
    raw=Path(rows_path).read_bytes()
    rows=[json.loads(line) for line in raw.decode().splitlines()]
    assert len(rows)==240
    y=np.array([r['y'] for r in rows],dtype=bool)
    by_rep=np.array([sample(rows,s) for s in SEEDS])
    grid=by_rep.mean(axis=0)
    se=by_rep.std(axis=0,ddof=1)/np.sqrt(len(SEEDS))
    reference=[]
    for i in range(0,len(rows),20):
        a1,a2,b1,b2=rows[i]['x'][:4]
        s1,s2=orthant(a1,b1,5190+2*i),orthant(a2,b2,5191+2*i)
        exact=[1-s1,1-s2,1-s1*s2]
        tested=grid[i,[3,4,1]].tolist()
        reference.append({'window':i,'quadrature':exact,'sampled':tested,
                          'max_error':max(abs(x-z) for x,z in zip(exact,tested))})
    out={}
    for k,name in enumerate(ARMS):
        cont=np.array([r['p'][name] for r in rows])
        g=grid[:,k]
        dif=cont-g
        out[name]={'continuous':score(y,cont),'grid':score(y,g),
                   'min_continuous_minus_grid':float(dif.min()),'max_continuous_minus_grid':float(dif.max()),
                   'mean_continuous_minus_grid':float(dif.mean()),'mean_grid_minus_observed':float(g.mean()-y.mean()),
                   'fraction_of_mean_overprediction_explained_by_grid':float(dif.mean()/(cont.mean()-y.mean())),
                   'replicate_mean':by_rep[:,:,k].mean(axis=1).tolist(),
                   'max_window_rqmc_se':float(se[:,k].max()),'windows_with_grid_gt_continuous':int(np.sum(dif<0))}
    return {'source_sha256':hashlib.sha256(raw).hexdigest(),'seeds':SEEDS,'paths_per_replicate':2**14,
           'observed_rate':float(y.mean()),'arms':out,'independent_fixed_orthants':reference,
           'max_orthant_abs_error':max(x['max_error'] for x in reference),
           'windows':[{'record':r['record'],'start':r['start'],'grid':dict(zip(ARMS,grid[i,:3].tolist())),
                       'rqmc_standard_error':dict(zip(ARMS,se[i,:3].tolist()))} for i,r in enumerate(rows)]}

if __name__=='__main__':
    print(json.dumps(main(sys.argv[1]),indent=2))
