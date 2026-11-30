"""Fit the exact-contract positive variance shape and its boundary-face ablations."""
import argparse
import importlib.util
import itertools
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import minimize
from scipy.special import softmax

from force_fit import arrays,stack,scores as flex_scores


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    obj=importlib.util.module_from_spec(spec)
    sys.modules[name]=obj
    spec.loader.exec_module(obj)
    return obj


def basis(pde,price):
    x=.25+(np.arange(80)+.5)*.025
    e,de,p,dp=pde.financial(price,np.r_[x,1.])
    e1,p1=float(e[-1]),float(p[-1])
    f=np.c_[np.ones(80),e[:-1]/e1,p[:-1]/p1]
    fx=np.c_[np.zeros(80),de[:-1]/e1,dp[:-1]/p1]
    return f,fx,e1,p1


def attach(g,table):
    ix=np.rint((g['H'][:,1]+1.-.25)/.025-.5).astype(int)
    g['F'],g['Fx']=table[0][ix],table[1][ix]
    g['C']=g['M'][:,:3]
    return g


def fields(t,g,face):
    weights=softmax(np.r_[0.,t[3:]])
    F=g['F'][:,face];Fx=g['Fx'][:,face]
    B=F@weights;Bx=Fx@weights
    scale=np.exp(g['C']@t[:3])
    v=scale*B
    vx=scale*Bx
    # Derivatives w.r.t three log-scale/control parameters and positive-face logits.
    dlogB=(F[:,1:]-B[:,None])*weights[None,1:]/B[:,None]
    dBx=(Fx[:,1:]-Bx[:,None])*weights[None,1:]
    H=np.c_[g['C'],dlogB]
    Vx=np.c_[vx[:,None]*g['C'],scale[:,None]*dBx]
    return v,vx,H,Vx,weights


def profile(t,g,lag,face,free,details=False):
    v,vx,H,dx,weights=fields(t,g,face)
    X=g['D'] if free else np.sqrt(v)[:,None]*g['M']
    offset=np.zeros_like(v) if free else .25*vx
    w=np.sqrt(g['w']/v)
    coef=np.linalg.lstsq(w[:,None]*X,w*(g['y']/lag-offset),rcond=1e-12)[0]
    fitted=X@coef
    b=fitted+offset
    residual=g['y2']-2*b*lag*g['y']+(b*lag)**2
    ratio=residual/(v*lag)
    loss=.5*g['w']@(np.log(2*np.pi*v*lag)+ratio)
    grad=(.5*g['w']*(1-ratio))@H
    if not free:
        db=.5*fitted[:,None]*H+.25*dx
        grad+=(g['w']*(b*lag-g['y'])/v)@db
    return (loss,grad,coef,weights) if details else (loss,grad)


def optimize(g,lag,face,free,tab):
    n=3+len(face)-1
    x=np.zeros(n)
    x[0]=np.log(g['w']@g['y2']/lag)
    bounds=[(-32,3),(-8,8),(-8,8)]+[(-22,22)]*(n-3)
    opts=[]
    for sign in [0.,1.]:
        start=x.copy()
        if n>3:start[3:]+=sign*np.linspace(-1.,1.,n-3)
        result=minimize(profile,start,args=(g,lag,face,free),jac=True,method='L-BFGS-B',
                        bounds=bounds,options={'maxiter':450,'ftol':1e-14,'gtol':2e-8,'maxls':60})
        opts.append(result)
    good=[r for r in opts if r.success]
    if not good:raise ValueError([str(v.message) for v in opts])
    best=min(good,key=lambda r:r.fun)
    loss,grad,coef,weights=profile(best.x,g,lag,face,free,True)
    full=np.zeros(3);full[list(face)]=weights
    scale=np.exp(best.x[0])
    return dict(face=list(face),free_drift=free,params=best.x.tolist(),drift=coef.tolist(),
                weights_constant_E_P=full.tolist(),A0=scale*full[0],
                kE=scale*full[1]/(4*tab[2]),kP=scale*full[2]/(4*tab[3]),train_nll=float(loss),
                max_abs_gradient=float(abs(grad).max()),
                starts_loss=[float(z.fun) for z in opts],
                parameter_boundary=any(abs(v-l)<1e-5 or abs(v-u)<1e-5 for v,(l,u) in zip(best.x,bounds)))


def select(trials,allowed):
    subset=[r for r in trials if set(r['face']).issubset(allowed)]
    loss=min(r['train_nll'] for r in subset)
    return min((r for r in subset if r['train_nll']<loss+1e-10),key=lambda r:(len(r['face']),r['train_nll']))


def score_price(g,lag,m):
    v,vx,_,_,_=fields(np.array(m['params']),g,m['face'])
    if m['free_drift']:b=g['D']@np.array(m['drift'])
    else:b=np.sqrt(v)*(g['M']@np.array(m['drift']))+.25*vx
    w=g['n']/g['n'].sum()
    res=g['y2']-2*lag*b*g['y']+(b*lag)**2
    return dict(n=int(g['n'].sum()),nll=float(w@(.5*(np.log(2*np.pi*v*lag)+res/(v*lag)))),
                rmse_mV=float(20*np.sqrt(w@res)),variance_ratio=float(w@(res/(v*lag))))


def paired(by):
    keys=[k for k in next(iter(by.values())) if k!='full']
    idx=np.random.default_rng(813081).integers(0,len(by),(4000,len(by)))
    result={}
    for k in keys:
        d=np.array([r['full']['nll']-r[k]['nll'] for r in by.values()])
        result[k]=dict(mean=float(d.mean()),ci95=np.quantile(d[idx].mean(1),[.025,.975]).tolist(),
                       full_lower=int(sum(d<0)),tied=int(sum(d==0)))
    return result


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--pricing',type=Path,required=True)
    ap.add_argument('--pde-component',type=Path,required=True)
    ap.add_argument('--records',type=Path,required=True)
    ap.add_argument('--old-fits',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--frozen',type=Path)
    args=ap.parse_args()
    pde=module('raw_x_finance_components',args.pde_component)
    price=pde.reference(args.pricing)
    tab=basis(pde,price)
    manifest=json.loads((args.records/'waveform_manifest.json').read_text())
    old=json.loads(args.old_fits.read_text())
    if not args.frozen:
        ids=[d for d in manifest['records'] if d['selected'] and d['role']=='train']
        assert len(ids)==12
        fitted={}
        for lag in [1,2,5]:
            g=attach(stack([arrays(json.loads((args.records/(str(d['specimen'])+'.json')).read_text())
                   ['data'][str(lag)]) for d in ids]),tab)
            faces=[f for n in range(1,4) for f in itertools.combinations(range(3),n)]
            constrained=[optimize(g,lag,list(f),False,tab) for f in faces]
            free=[optimize(g,lag,list(f),True,tab) for f in faces]
            arms={label:select(constrained,allowed) for label,allowed in
                  [('full',{0,1,2}),('drop_E',{0,2}),('drop_P',{0,1}),('drop_both',{0})]}
            arms['financial_free_drift']=select(free,{0,1,2})
            fitted[str(lag)]=dict(arms=arms,constrained_faces=constrained,free_faces=free)
        args.output.write_text(json.dumps(fitted,separators=(',',':'),allow_nan=False)+'\n')
        return
    fits=json.loads(args.frozen.read_text())
    ids=[d for d in manifest['records'] if d['selected']]
    assert len(ids)==12
    reported={}
    for lag in [1,2,5]:
        by={}
        for d in ids:
            g=attach(arrays(json.loads((args.records/(str(d['specimen'])+'.json')).read_text())['data'][str(lag)]),tab)
            a={k:score_price(g,lag,m) for k,m in fits[str(lag)]['arms'].items()}
            for k in ['constrained','independent','constant']:
                a['empirical_'+k]=flex_scores(g,lag,old[str(lag)][k])
            by[str(d['donor'])]=a
        grouped=paired(by)
        dual=all(grouped[k]['ci95'][1]<0 for k in ['drop_E','drop_P']) and all(w>0 for w in fits[str(lag)]['arms']['full']['weights_constant_E_P'][1:])
        loose=grouped['empirical_independent']['ci95']
        reported[str(lag)]=dict(by_donor=by,paired=grouped,dual_price_pass=bool(dual),
                    free_model_comparison='inferior' if loose[0]>.01 else 'noninferior' if loose[1]<.01 else 'inconclusive')
        print(lag,reported[str(lag)]['dual_price_pass'],reported[str(lag)]['free_model_comparison'],
              [(k,v['mean'],v['ci95']) for k,v in grouped.items()],flush=True)
    args.output.write_text(json.dumps(reported,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':
    main()
