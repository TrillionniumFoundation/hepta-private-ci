"""Sufficient conditions for a whole clip to keep every digit and address."""
import argparse
from pathlib import Path
import numpy as np
from flow.kernel import LOOK,SCALE,GRID,CENTER,DT,EPS
from joint.check import read
from joint.frame import data,PREFIX
from joint.study import save
from sparse.packet import BUDGETS,D
from sparse.channel import settings,init,predict,select,encode,quantize,restore,GAIN
from .study import HERE,MODES,VARIANTS

RADII=(1e-10,1e-8,1e-6,1e-4)


def lipschitz(mode):
    if mode=='dpcm':
        return 0.,0.,0.
    if mode=='leak':
        return 1-DT,0.,DT
    assert mode=='hx'
    # Piecewise cubics in v=SCALE*(s-s_j). Bound the derivative polynomial
    # on [0,1] by the l1 norm of its coefficients on every interval.
    a,b,c,d,_,f,g,h=LOOK.T
    j=(GRID[:-1]-CENTER)*SCALE
    R=GAIN*SCALE*np.column_stack([f,2*g,3*h,np.zeros_like(f)])
    KS=np.column_stack([a+j*b,2*b+2*j*c,3*c+3*j*d,4*d])
    P=-DT*(KS+R)
    P[:,0]+=1.
    return np.max(abs(P).sum(1)),DT*EPS*np.max(abs(R).sum(1)),DT


def certified(x,m,b,k,w,par,radius):
    # Real arithmetic certificate. The numerical checker also tests perturbations.
    theta,t,q=par
    limit,bits,_=b
    scale=np.exp(q)
    span=w*np.exp(t+q)
    prior=np.exp(theta-2*q)
    a,beta,ph=lipschitz(m)
    rq,rw,rg=np.expm1(radius*np.array([1.,2.,3.]))
    current=x[:,0].copy()
    s,h=init(current,m)
    es=eh=ex=np.zeros_like(s)
    good=np.ones(len(x),bool)
    addr=[];digits=[]
    stages={}
    for j in range(1,12):
        if m=='hx':
            good&=np.all(np.abs(s+CENTER)+es<8.,axis=1)
        p,h=predict(s,h,m)
        ep=a*es+ph*eh
        eh=(1.-DT*EPS)*eh+beta*es
        u=k*scale*(x[:,j]-current)
        eu=np.abs(u)*rq+scale*(1.+rq)*ex
        z=p+DT*u
        ez=ep+DT*eu
        symbol=quantize(z,span,bits)
        d=restore(symbol,span,bits)
        ed=abs(d)*rw
        dist=abs(z-d)/DT
        # Even unselected candidates crossing a bin edge have Lipschitz distance
        # to their nearest centre; no stability of those specific indices needed.
        er=(ez+span*rw)/DT
        g=prior*(u*u-dist*dist)
        eg=abs(g)*rg+prior*(1.+rg)*(eu*(2.*abs(u)+eu)+er*(2.*dist+er))
        active=select(g,limit)
        offmax=np.where(active,-np.inf,g+eg).max(1)
        onmin=np.where(active,g-eg,np.inf).min(1)
        stable=(onmin>np.maximum(0.,offmax))&((active.sum(1)==limit)|(offmax<0.))
        lo=d-span/(1<<bits)
        hi=d+span/(1<<bits)
        lower=(symbol==0)|(z-lo>ez+abs(lo)*rw)
        upper=(symbol==(1<<bits)-1)|(hi-z>ez+abs(hi)*rw)
        good&=stable&np.all(~active|(lower&upper),axis=1)
        es=np.where(active,ed,ep)
        ex+=np.where(active,((ed+ep)*(1.+rq)+rq*abs(d-p))/(DT*scale),0.)
        s=np.where(active,d,p)
        current=current+(s-p)/(DT*(k*scale))
        addr.append(active);digits.append(symbol)
        if j in (1,6,11):
            stages['step'+str(j)]=int(good.sum())
    return good,np.stack(addr,1),np.stack(digits,1),stages


def recover_parameters(table,m,b,variant,arm):
    row=next(r for r in table if r['mode']==m and r['arm']==arm and
             r['temp']==variant and int(r['limit'])==b[0])
    return np.array([[float(row[f'{key}{i:02}']) for i in range(D)]
                      for key in ('priority','width','scale')])


def verify(x,k,w,m,b,par,active,digits,good):
    theta,t,q=par
    actual,codes,_=encode(x,m,k*np.exp(q),w*np.exp(t+q),b,np.exp(theta-2*q))
    unchanged=np.all((actual==active)&(~active|(codes==digits)),axis=(1,2))
    assert not np.any(good&~unchanged)
    return int(unchanged.sum())


def run(root,out):
    x=data(root)[0]
    n=PREFIX
    k=.16/np.maximum(np.diff(x[:n],axis=1).std((0,1)),1.)
    table=read(out/'parameters.csv')
    rows=[];rng=np.random.default_rng(8313)
    for m in MODES:
        for b in BUDGETS:
            w=settings(x[:n],m,b[1],k)
            for variant in ('original','gate'):
                par=recover_parameters(table,m,b,variant,'reference')
                for case in (*RADII,'reassoc','offset'):
                    if isinstance(case,str):
                        alt=recover_parameters(table,m,b,variant,case)
                        radius=np.max(abs(par-alt))
                    else:
                        radius=case
                        alt=par+rng.uniform(-radius,radius,size=par.shape)
                    if radius>1.e-3:
                        # Every term is monotone in the radius. Enforce the trivial
                        # certificate at large radii to avoid interval overflow.
                        good,mask,digits,_=certified(x[n:],m,b,k,w,par,1.e-3)
                        good[:]=False
                        stages=dict(step1=0,step6=0,step11=0)
                    else:
                        good,mask,digits,stages=certified(x[n:],m,b,k,w,par,radius)
                    observed=verify(x[n:],k,w,m,b,alt,mask,digits,good)
                    rows.append(dict(mode=m,limit=b[0],temp=variant,case=case,
                                     radius=radius,assessed=int(radius<=1.e-3),
                                     **stages,observed=observed))
    save(out/'certificate.csv',rows)
    print('HX derivative bounds',lipschitz('hx'))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,default=HERE)
    args=p.parse_args()
    run(args.root,args.output)
