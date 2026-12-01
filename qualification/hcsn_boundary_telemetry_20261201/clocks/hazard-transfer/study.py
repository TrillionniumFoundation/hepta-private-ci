"""Fit two conditional timing anchors and test prediction under independent donor shift."""
import argparse
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq, elementwise, minimize
from scipy.special import expit, log_ndtr

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read(path):
    source=json.load(gzip.open(path))
    data={k:np.array(v['rows'],float) for k,v in source.items()}
    assert all(np.isfinite(v[:,[0,1,2,3,4,7,8]]).all() for v in data.values())
    return data

def arrays(data):
    identities=sorted(data)
    return np.concatenate([data[k] for k in identities]),np.repeat(identities,[len(data[k]) for k in identities])

def fft_cdf(t,x,w):
    direct=log_ndtr((-x-w*t)/np.sqrt(t))
    reflected=-2*x*w+log_ndtr((-x+w*t)/np.sqrt(t))
    return np.exp(np.minimum(0.,np.logaddexp(direct,reflected)))

def solve(f,lo,hi,args):
    result=elementwise.find_root(f,(lo,hi),args=args,tolerances=dict(xatol=2e-11,xrtol=1e-13))
    if not np.all(result.success):
        raise ArithmeticError(f"Failed to bracket {np.count_nonzero(~result.success)} objective roots")
    return result.x

def brownian_cdfs(first,second):
    targets,indices=np.unique(np.column_stack([first,second]),axis=0,return_inverse=True)
    p1,p2=targets.T
    def slope(x,q1):
        return solve(lambda w,u,q: fft_cdf(1.,u,w)-q,-x-15.,20./x+15.,(x,q1))
    def discrepancy(x,q1,q2):
        return fft_cdf(3.,x,slope(x,q1))-q2
    x=solve(discrepancy,np.full_like(p1,.001),np.full_like(p1,30.),(p1,p2))
    w=slope(x,p1)
    curve=np.array([fft_cdf(t,x,w) for t in (1.,2.,3.,4.)]).T
    residual=np.max(abs(curve[:,[0,2]]-targets))
    assert residual<3e-8, residual
    return curve[indices]

def curves(p1,p2):
    H1,H2=-np.log1p(-p1),-np.log1p(-p2)
    t=np.arange(1,5)[None,:]
    W=np.log(H2/H1)/np.log(3.)
    wb=-np.expm1(-H1[:,None]*t**W[:,None])
    ph=-np.expm1(-np.minimum(t,1)*H1[:,None]-np.maximum(t-1,0)*(H2-H1)[:,None]/2)
    return {'brownian':brownian_cdfs(p1,p2),'weibull':wb,'piecewise':ph}

def pricing(path):
    payload=importlib.util.spec_from_file_location("hx_frozen",path)
    reference=importlib.util.module_from_spec(payload)
    sys.modules[payload.name]=reference
    payload.loader.exec_module(reference)
    cell=reference.RolloverCell()
    grid=np.linspace(0.,6.,6001)
    a=np.array([cell.equity(x/2.) for x in grid])/cell.boundary
    b=np.array([cell.amortized+cell.terminal-cell.bond(x/2.) for x in grid])/cell.boundary
    return PchipInterpolator(grid,a,extrapolate=False),PchipInterpolator(grid,b,extrapolate=False)

def features(rows,arm,transforms):
    x,i,s=rows[:,0],rows[:,1],rows[:,2]
    if arm=='A':
        return np.empty((len(rows),0))
    geom=np.column_stack((x,x*x)) if arm!='P' else np.column_stack([f(x) for f in transforms])
    if arm=='D':
        return geom
    return np.column_stack([geom,i,s,i*s,rows[:,7],rows[:,8]])

def standard(X,center,scale):
    return np.column_stack([np.ones(len(X)), np.clip((X-center)/scale,-5,5)])

def logistic(X,y):
    def objective(b):
        z=X@b
        f=np.logaddexp(0.,z).sum()-y@z+(.5*b[1:]@b[1:])
        d=X.T@(expit(z)-y)
        f+=np.logaddexp(0.,b[0])-.5*b[0]
        d[0]+=expit(b[0])-.5
        d[1:]+=b[1:]
        return f,d
    init=np.zeros(X.shape[1])
    init[0]=np.log((y.sum()+.5)/(len(y)-y.sum()+.5))
    r=minimize(objective,init,method='L-BFGS-B',jac=True,options=dict(ftol=5e-15,gtol=1e-8,maxiter=1500))
    assert r.success and np.max(abs(r.jac))<8e-4, (r.message,r.jac)
    return r.x

def anchor_fit(X,rows):
    when=np.where(rows[:,4]>0.,rows[:,3],np.inf)
    eligible=when>5.
    return np.stack((logistic(X,when<=5.),logistic(X[eligible],when[eligible]<=15.)))

def predict(X,b):
    p,h=expit(np.clip(X@b.T,-12.,8.)).T
    return curves(p,p+(1.-p)*h)

def rescale(P,k):
    with np.errstate(divide='ignore'):
        return -np.expm1(k*np.log1p(-P))

def multiplier(P,total):
    def equate(log_scale):
        return rescale(P,np.exp(log_scale)).sum()-total
    return np.exp(brentq(equate,-20,20))

def score(P,rows,ids):
    t=np.where(rows[:,4]>0,rows[:,3],np.inf)
    category=np.searchsorted([5,10,15,20],t,side='left')
    probs=np.diff(np.column_stack([np.zeros(len(t)),P,np.ones(len(t))]),axis=1)
    assert probs.min()>-1e-11
    # Protect point scores if an extreme predicted bin is beyond machine resolution.
    realized=probs[np.arange(len(t)),category]
    ll=-np.log(np.maximum(1e-15,realized))
    bs=(P[:,-1]-(category<4))**2
    table=[]
    for donor in sorted(set(ids)):
        sel=ids==donor
        table.append([ll[sel].mean(),bs[sel].mean(),P[sel,-1].sum(),sum(category[sel]<4)])
    return {'scores':np.array(table).tolist(),'floored_outcomes':int(sum(realized<1e-15))}

def evaluate(paths,reference):
    data={k:read(p) for k,p in paths.items()}
    names=list(data)
    assert all(not set(data[a])&set(data[b]) for i,a in enumerate(names) for b in names[i+1:])
    rows,ids={},{}
    for k in names:
        rows[k],ids[k]=arrays(data[k])
    transforms=pricing(reference)
    print('cohort sizes:',[(k,len(data[k]),len(rows[k])) for k in data],file=sys.stderr,flush=True)
    held=['reserve8','new24']; groups={'source':['source'],'pooled':['source','adapt']}
    by_donor={k:{} for k in held}
    fits={}
    for arm in ['A','D','F','P']:
        raw={k:features(v,arm,transforms) for k,v in rows.items()}
        center=raw['source'].mean(0)
        sd=raw['source'].std(0)
        scale=np.where(sd>1e-9,sd,1.)
        design={k:standard(v,center,scale) for k,v in raw.items()}
        assert all(np.isfinite(v).all() for v in design.values())
        fits[arm]={'source_mean':center.tolist(),'source_std':scale.tolist()}
        for role,labels in groups.items():
            b=anchor_fit(np.concatenate([design[k] for k in labels]),np.concatenate([rows[k] for k in labels]))
            fits[arm][role]={'weights':b.tolist()}
            if role=='source':
                dev=predict(design['adapt'],b)
                scale_by_clock={k:multiplier(A[:,-1],rows['adapt'][:,4].sum()) for k,A in dev.items()}
                fits[arm][role]['hazard_multipliers']=scale_by_clock
            for k in held:
                for clock,P in predict(design[k],b).items():
                    name=f'{role}_{arm}_{clock}'
                    by_donor[k][name]=score(P,rows[k],ids[k])
                    if role=='source':
                        adapted=rescale(P,scale_by_clock[clock])
                        by_donor[k][f'scalar_{arm}_{clock}']=score(adapted,rows[k],ids[k])
            print(arm,role,file=sys.stderr,flush=True)
    measurements={}
    pairs=[('scalar_A_brownian','source_A_brownian'),('pooled_F_brownian','pooled_A_brownian'),
           ('pooled_P_brownian','pooled_F_brownian'),('pooled_F_brownian','pooled_F_weibull'),
           ('pooled_F_brownian','pooled_F_piecewise'),('pooled_F_brownian','scalar_F_brownian')]
    for name,cohorts in {'reserve8':['reserve8'],'new24':['new24'],'combined':held}.items():
        tab={k:np.concatenate([np.array(by_donor[c][k]['scores']) for c in cohorts]) for k in by_donor['new24']}
        rng=np.random.default_rng(4512303)
        nd=len(next(iter(tab.values())))
        draws=rng.integers(nd,size=(10000,nd))
        gaps={}
        for first,second in pairs:
            d=tab[first][:,:2]-tab[second][:,:2]
            gaps[f'{first}_minus_{second}']={'difference':d.mean(0).tolist(),
                'q025_q975':np.quantile(d[draws].mean(1),[.025,.975],axis=0).T.tolist()}
        measurements[name]={'metrics':['donor_mean_5bin_nll','donor_mean_20ms_Brier','expected_20ms','observed_20ms'],
            'estimates':{k:np.r_[v[:,:2].mean(0),v[:,2:].sum(0)].tolist() for k,v in tab.items()},'gaps':gaps}
    return dict(source_files={k:sha(p) for k,p in paths.items()},pricing_reference_sha256=sha(reference),
        protocol_sha256=sha(Path(__file__).with_name('PROTOCOL.md')),
        cohort={k:dict(donors=sorted(data[k]),windows=len(v),events=int(v[:,4].sum())) for k,v in rows.items()},
        fits=fits,measurements=measurements,held_by_donor=by_donor)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path,help='qualification/hcsn_stopped_voltage_20261201 tree of PR #7750')
    root=parser.parse_args().root
    paths={k:root/'coherent-path'/f'{v}-paths.json.gz' for k,v in [('source','train'),('adapt','prospective16'),('reserve8','reserve8')]}
    paths['new24']=root/'new-allen-panel/landmarks.json.gz'
    result=evaluate(paths,root/'theory/he_xiong_reference.py')
    print(json.dumps(result,indent=2,allow_nan=False))
