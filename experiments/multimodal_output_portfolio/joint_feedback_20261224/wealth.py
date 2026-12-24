"""Isoelastic wealth on a finite event tree with endogenous observation dates."""
import json
import time
from pathlib import Path
import numpy as np

from resource_opt import require
from forward_opt import Paid,patterns,MODES,FEES,flags,verify_native
from stop_price import digest,training,write,BACKBONES

RESERVES=(1,2)


def transform(y,a):
    # All feasible outcomes have wealth > .5. During the auxiliary SLSQP
    # iterations only, use the tangent below .5 to keep derivatives finite.
    rho=a+.75
    x=y+a
    z=np.maximum(x,.5)
    value=np.expm1((1-rho)*np.log(z))/(1-rho)
    derivative=z**(-rho)
    return value+(x-z)*derivative,derivative


def inverse(v,a):
    p=1.-(a+.75)
    return (1.+p*v)**(1./p)-a


def exact(y,p,a):
    require((y+a>.5).all() and np.max(y)<1+1e-10,'wealth')
    v,h=transform(y,a)
    root=inverse(p@v,a)
    return root,p*h*(root+a)**(a+.75)


def step(law,y,a,log):
    # Solve the centered regression in value units. The additional nonlinear
    # drift is evaluated here using the reconstructed successor values.
    if len(y)==1:
        return y[0],np.ones(1)
    mu,_=law.solve(y,0.,log)
    z=log[-1][4]
    reconstructed=mu+law.m@z
    return exact(reconstructed,law.p,a)


class Wealth(Paid):
    def __init__(self,q,w,f,g,mode,fee,a,code):
        require(a in RESERVES,'reserve')
        super().__init__(q,w,f,g,mode,fee,'constant',code)
        self.a=a

    def aggregate(self,gross):
        phi,d=transform(gross-self.fees/256.,self.a)
        return float(self.w@phi),self.w*d

    def folded(self,net,log,reveal):
        u=[]
        z=np.empty_like(net)
        for j,idx,_,law,leaves,branch in self.groups:
            if self.mask[j] or reveal:
                nodes=[]
                for _,ix,_,terminal in leaves:
                    v,z[ix]=step(terminal,net[ix],self.a,log)
                    nodes.append(v)
                value,b=step(branch,np.array(nodes),self.a,log)
                for coef,(_,ix,_,_) in zip(b,leaves,strict=True):
                    z[ix]*=coef
            else:
                value,z[idx]=step(law,net[idx],self.a,log)
            u.append(value)
        root,g=step(self.start,np.array(u),self.a,log)
        for coef,(_,ix,*_) in zip(g,self.groups,strict=True):
            z[ix]*=coef
        return root,z

    def check(self,x,log):
        r,u=self.measure(x)
        v,grad=exact(u,self.w,self.a)
        g1,d1=self.folded(u,log,False)
        g2,d2=self.folded(u,[],True)
        e=max(abs(v-g1),abs(v-g2),abs(v-inverse(r['value'],self.a)))
        err=max(abs(grad-d1).max(),abs(grad-d2).max())
        require(e<1.e-10 and err<1.e-10,'revelation or derivative')
        return dict(wealth=float(v),ce=r['ce'],mean=r['mean'],bill=r['billed'],
            probability=r['paid'],resource=r['max_resource'],tree_error=float(e),
            derivative_error=float(err),sensitivity=float(grad.sum())),u


def settings():
    for view in BACKBONES:
        for a in RESERVES:
            for fee in FEES:
                for mode in MODES:
                    yield f'{view}_{a}_{fee}_{mode}',(view,a,fee,mode)


def train(root,receipt,exe,build,dest,report):
    start=time.perf_counter()
    d,w=training(root,receipt)
    dest.mkdir(mode=0o700)
    table={}
    log=[]
    for key,(view,a,fee,mode) in settings():
        entries={}
        models={}
        for code in patterns(mode):
            task=Wealth(d['q'],w,d[view+'_f'],d[view+'_g'],mode,fee,a,code)
            x,row=task.fit()
            record,u=task.check(x,log)
            require(abs(row['value']-task.aggregate(u+task.fees/256.)[0])<1e-11,'accounting')
            entries[code]=dict(**record,gap=row['gap']*(a+1.)**(a+.75),utility=row['value'])
            models[str(code)]=x
        path=dest/(key+'.npz')
        with path.open('xb') as f:
            np.savez(f,**models)
        pick=max(entries,key=lambda t:entries[t]['wealth'])
        gap=max(r['wealth']+r['gap'] for r in entries.values())-entries[pick]['wealth']
        table[key]=dict(selected=pick,options=entries,gap=gap,file=digest(path))
        if len(table)%9==0:
            print(len(table),round(time.perf_counter()-start,3),flush=True)
    native=verify_native(exe,build,log)
    write(report,dict(source=digest(receipt),build=digest(build),models=table,native=native,
                      elapsed=time.perf_counter()-start))


if __name__=='__main__':
    import sys
    train(*(Path(x) for x in sys.argv[1:]))
