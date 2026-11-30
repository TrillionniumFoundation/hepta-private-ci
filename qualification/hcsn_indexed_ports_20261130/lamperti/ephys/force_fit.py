"""Donor-balanced joint conditional Gaussian quasi-likelihood for voltage increments."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

KINDS=('constrained','independent','constant')


def arrays(rows):
    a=np.asarray(rows,float)
    q=.25+(a[:,0]+.5)*.025-1.
    i=a[:,1]/10.
    s=-1+(a[:,2]+.5)/2.
    one=np.ones_like(q)
    zero=np.zeros_like(q)
    return dict(H=np.c_[one,q,q*q,i,s,i*q],Hx=np.c_[zero,one,2*q,zero,zero,i],
                M=np.c_[one,i,s,i*s],D=np.c_[one,q,q*q,i,s,i*q,i*s],
                n=a[:,3],y=a[:,4]/a[:,3],y2=a[:,5]/a[:,3])


def stack(sample):
    tab={k:np.concatenate([d[k] for d in sample],axis=0) for k in sample[0]}
    tab['w']=np.concatenate([d['n']/d['n'].sum()/len(sample) for d in sample])
    return tab


def components(g,kind,beta):
    H=g['H'] if kind!='constant' else g['H'][:,:1]
    dH=g['Hx'] if kind!='constant' else g['Hx'][:,:1]
    v=np.exp(H@beta)
    if kind=='constrained':
        X=np.sqrt(v)[:,None]*g['M']
        vx=v*(dH@beta)
        offset=.25*vx
    else:
        X=g['D']
        offset=np.zeros_like(v)
    return H,dH,v,X,offset


def profiled(beta,g,lag,kind,detailed=False):
    H,dH,v,X,offset=components(g,kind,beta)
    weights=np.sqrt(g['w']/v)
    theta=np.linalg.lstsq(weights[:,None]*X,weights*(g['y']/lag-offset),rcond=1e-12)[0]
    b=X@theta+offset
    resid=g['y2']-2*lag*b*g['y']+(lag*b)**2
    ratio=resid/(v*lag)
    fx=np.dot(g['w'],.5*(np.log(2*np.pi*lag*v)+ratio))
    grad=(.5*g['w']*(1-ratio))@H
    if kind=='constrained':
        db=(.5*(X@theta)+offset)[:,None]*H+.25*v[:,None]*dH
        grad+=(g['w']*(lag*b-g['y'])/v)@db
    if detailed:return fx,grad,theta
    return fx,grad


def fit(g,lag,kind):
    n=1 if kind=='constant' else g['H'].shape[1]
    init=np.zeros(n)
    init[0]=np.log(g['w']@g['y2']/lag)
    bounds=[(-30.,3.)]+[(-7.,7.)]*(n-1)
    opts=[]
    for sign in [0.,1.]:
        x=init.copy()
        if n>1:x[1:]+=sign*np.linspace(-.13,.13,n-1)
        opt=minimize(profiled,x,args=(g,lag,kind),jac=True,bounds=bounds,method='L-BFGS-B',
                     options={'maxiter':500,'ftol':1e-14,'gtol':2e-8,'maxls':55})
        opts.append(opt)
    good=[o for o in opts if o.success]
    if not good:raise ValueError([str(o.message) for o in opts])
    opt=min(good,key=lambda a:a.fun)
    fx,grad,theta=profiled(opt.x,g,lag,kind,True)
    return dict(kind=kind,beta=opt.x.tolist(),theta=theta.tolist(),train_nll=fx,
                optimizer=dict(message=str(opt.message),max_abs_gradient=float(abs(grad).max()),
                               restarts_obj=[float(o.fun) for o in opts],bounded=any(
                                   abs(v-l)<1e-6 or abs(v-u)<1e-6 for v,(l,u) in zip(opt.x,bounds))))


def scores(g,lag,model):
    _,_,v,X,offset=components(g,model['kind'],np.array(model['beta']))
    b=X@np.array(model['theta'])+offset
    n=g['n'];w=n/n.sum()
    res=g['y2']-2*lag*b*g['y']+(lag*b)**2
    obs_v=w@res/lag
    return dict(n=int(n.sum()),nll=float(w@(.5*(np.log(2*np.pi*v*lag)+res/(v*lag)))),
                rmse_increment_mV=float(20*np.sqrt(w@res)),
                grouped_drift_rmse_mV_ms=float(20*np.sqrt(w@((g['y']/lag-b)**2))),
                variance_ratio=float(w@(res/(v*lag))),mean_fitted_variance_x2_ms=float(w@v),
                effective_residual_variance_x2_ms=float(obs_v))


def summary(group):
    probs={}
    for field in ['nll','rmse_increment_mV','grouped_drift_rmse_mV_ms','variance_ratio','effective_residual_variance_x2_ms']:
        probs[field]={kind:float(np.mean([v[kind][field] for v in group.values()]))
                      for kind in next(iter(group.values()))}
    arr=np.array([v['constrained']['nll']-v['independent']['nll'] for v in group.values()])
    idx=np.random.default_rng(813069).integers(0,len(arr),size=(4000,len(arr)))
    ci=np.quantile(arr[idx].mean(1),[.025,.975])
    constrained_const=np.array([v['constrained']['nll']-v['constant']['nll'] for v in group.values()])
    return dict(macro=probs,constrained_minus_independent=float(arr.mean()),ci95=ci.tolist(),
                constrained_lower_nll_donors=int(sum(arr<0)),donors=len(arr),
                constrained_minus_constant=float(constrained_const.mean()),
                constrained_minus_constant_ci95=np.quantile(constrained_const[idx].mean(1),[.025,.975]).tolist(),
                decision='material_deficit' if ci[0]>.01 else ('noninferiority' if ci[1]<.01 else 'inconclusive'))


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--records',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    mode=ap.add_mutually_exclusive_group()
    mode.add_argument('--fit-only',action='store_true')
    mode.add_argument('--frozen',type=Path)
    args=ap.parse_args()
    manifest=json.loads((args.records/'waveform_manifest.json').read_text())
    groups={'train':{},'held':{}}
    for rec in manifest['records']:
        if rec['selected']:
            info=json.loads((args.records/(str(rec['specimen'])+'.json')).read_text())
            groups[rec['role']][str(rec['donor'])]=info['data']
    assert len(groups['train'])==len(groups['held'])==12 and not set(groups['train']).intersection(groups['held'])
    models={}
    # Seal training estimates independently of holdout evaluation.
    for lag in ([] if args.frozen else [1,2,5]):
        train=stack([arrays(v[str(lag)]) for v in groups['train'].values()])
        models[str(lag)]={k:fit(train,lag,k) for k in KINDS}
        model=models[str(lag)]['independent']
        beta=np.array(model['beta'])
        fx,_,theta=profiled(beta,train,lag,'constrained',True)
        models[str(lag)]['shared_v_constrained']=dict(kind='constrained',beta=beta.tolist(),theta=theta.tolist(),train_nll=fx)
    if args.frozen:
        models=json.loads(args.frozen.read_text())
    else:
        (args.output/'fitted.json').write_text(json.dumps(models,separators=(',',':'),allow_nan=False)+'\n')
    if args.fit_only:return
    out={}
    for lag in [1,2,5]:
        by={}
        for d,raw in groups['held'].items():
            g=arrays(raw[str(lag)])
            by[d]={k:scores(g,lag,v) for k,v in models[str(lag)].items()}
        out[str(lag)]=dict(**summary(by),by_donor=by,
                           train_n=sum(sum(r[3] for r in v[str(lag)]) for v in groups['train'].values()),
                           held_n=sum(v['constrained']['n'] for v in by.values()))
        print(lag,out[str(lag)]['constrained_minus_independent'],out[str(lag)]['ci95'],
              out[str(lag)]['constrained_lower_nll_donors'],out[str(lag)]['decision'],flush=True)
    (args.output/'allen_scores.json').write_text(json.dumps(out,separators=(',',':'),allow_nan=False)+'\n')


if __name__=='__main__':
    main()
