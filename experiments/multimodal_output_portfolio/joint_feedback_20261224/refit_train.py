"""Compare full refits, nearest feasible and CE-optimal solutions without refitting the trunk."""
import json
import time
import numpy as np
from refit_data import VIEWS,require,write,digest
from balance_study import build,record
from forward_opt import Paid
from tie_opt import Ties,RELAX
from text_limit import solve

METHODS=('base','near','locked','net')


class Direct(Ties):
    def __init__(self,t,x,method,level):
        self.t=t
        self.rule=method
        self.goal=level-RELAX if method=='near' else -999.
        self.seed=x.copy()
        self.weights=[t.w]
        self.base=t.ref[None,1:]
        self.scale=1-self.base
        t.bounds=list(zip(t.lower,t.upper))+[(-4.,1.)]*t.n+[(-1000.,1.)]


    def rates(self,x,y=None,grad=False):
        if self.rule=='net':
            return super().rates(x,y,grad)
        require(not grad and y is None,'five-dimensional floor')
        return self.t.gains(x)[None,:]

    def constraints(self,z,grad=False):
        if self.rule=='net':
            return super().constraints(z,grad)
        t=self.t
        u=z.copy()
        u[-1]=self.goal
        x=z[:t.d]
        if grad:
            jac=t.residual(u,True)
            jac[:,-1]=0.
            return np.vstack([jac,np.r_[-2*(x-t.anchor),np.zeros(t.n),-1.]])
        return np.r_[t.residual(u),-np.square(x-t.anchor).sum()-z[-1]]


def solve_all(p,w,q,d,k,ref):
    def new():
        return build(q,w,d,ref,k,'open',0.)
    t=new()
    x,raw=t.fit()
    limit=solve(t)[2]
    near,base=Direct(new(),x,'near',raw['value']).fit()
    net,utility=Direct(new(),x,'net',0.).fit()
    active=abs(limit['value']-raw['value'])<RELAX
    if active:
        locked,r=Ties(new(),p,x,'near').fit()
    else:
        locked,r=near,base
    choices=dict(base=x,near=near,locked=locked,net=net)
    for choice in ('near','locked'):
        require(t.gains(choices[choice]).min()>=raw['value']-RELAX-2.e-9,'all five floors')
    solvers=dict(base=raw,near=base,locked=r,net=utility)
    return choices,dict(limit=limit,active=active,solver=solvers,
           metrics={j:dict(minimum=float(t.gains(z).min()),ce=float(t.vector(z)[-1]))
                    for j,z in choices.items()})


def fit(root,receipt,dest,out):
    t0=time.perf_counter()
    sources=json.loads(receipt.read_bytes())['files']
    require(len(sources)==8,'folds')
    dest.mkdir(mode=0o700)
    result=[]
    for j,(sha,spec) in enumerate(sources):
        path=root/f'{j}.npz'
        require(digest(path)==sha and digest(root/f'{j}.json')==spec,'source')
        with np.load(path,allow_pickle=False) as d:
            p,w,q=d['person'],d['w'],d['q']
            g=d['phase']
            shared=Paid(q,w,g//2,g,'single',1,'fixed',3)
            ref,b=shared.fit()
            values=dict(anchor=ref)
            table={}
            for k in VIEWS:
                xs,stats=solve_all(p,w,q,d,k,ref)
                table[k]=stats
                values.update({k+'_'+key:x for key,x in xs.items()})
                print(j,k,stats['active'],max(z['gap'] for z in stats['solver'].values()),flush=True)
            path=dest/f'{j}.npz'
            with path.open('xb') as f:
                np.savez(f,**values)
            result.append(dict(shared=b,file=digest(path),views=table,
                 mismatches=int(np.count_nonzero(d['phase']!=d['phase_direct']))))
    write(out,dict(source=digest(receipt),rows=result,elapsed=time.perf_counter()-t0))
