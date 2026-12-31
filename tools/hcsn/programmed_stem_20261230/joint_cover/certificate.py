"""Bounds for fresh-pair sequential propagation with stored F32 parameters and ideal real operations."""
from pathlib import Path
import json,math,sys
import numpy as np
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent/'joint_patch'),str(D.parent/'joint_distribution')]
from sign import assess
from run import K,pairs,logistic,step
from codec import require
def f(x):return np.asarray(x,'<f4').astype('f8')
def l1(x):return abs(x).sum(axis=-1)
def l2(x):return np.sqrt((x*x).sum(axis=-1))
def norm(z):return z/np.sqrt((z*z).mean(1,keepdims=True)+1.e-6)

def prep(obj):
    m,b,q,inv,c=obj
    L,d,_=b.shape
    n=d//128
    amp,beta,gamma,scale,tb,gb=c
    op=K.Portable()
    P=f(q[:,:32])
    H=q[:,32:]
    R=f(H.T*4096.)
    code=pairs(np.arange(d),d)[:d:128].astype('f8')
    drive=f(op(code*amp,q[:,:32].T))
    tm=f(op(code*(amp*.25),q[:,:32].T))
    return L,d,P,H,R,drive,tm,code,f(tb),f(gb)

def controls(obj,a,idx):
    m,b,q,inv,c=obj
    amp,beta,gamma,scale,tb,gb=c
    L,d,P,H,R,drive,tm,code,tb,gb=a
    codes=pairs(idx*d+np.arange(128),d)[128:].astype('f8')
    x=code@P.T
    y=codes@P.T
    base=y@R.T
    source=norm(x)
    query=norm(y)
    gate=f(K.Portable()(K.gate(idx,d,beta,gamma),q[:,:32].T))
    A=B=np.full((len(x),len(x)),.5)
    B,A=step(source@drive.T,.05+.95*logistic(source@tm.T+tb),B,A)
    B,A=step((query@drive.T)[None],(.05+.95*logistic(query@tm.T+tb))[None],B[:,None],A[:,None])
    G=logistic(query@gate.T+gb)
    control=(6*(B-.375),G,R,H,base,inv,scale/math.sqrt(L))
    return control,gate

def test(key):
    obj=K.load(key)
    m,b,q,inv,c=obj
    amp,beta,gamma,scale,tb,gb=c
    a=prep(obj)
    L,d,P,H,R,drive,tm,code,tb,gb=a
    n=d//128
    stats={}
    def limit(key,x,maxval):
        v=float(np.max(x))
        require(np.isfinite(v) and v<maxval,(key,v,maxval))
        stats[key]=max(v,stats.get(key,-math.inf))
    limit('P gram',l1(P.T@P-np.eye(32)),2e-7)
    limit('H gram',l1(H.T@H-np.eye(28)),1.e-10)
    limit('drive norm',l2(drive),.018)
    limit('time norm',l2(tm),.005)
    limit('reader norm',l2(R),4097)
    limit('v1',l1(inv),5.)
    limit('column',np.sqrt(28)*scale*l1(inv)*(1+1e-6),.041)
    limit('R to P for query',l1(R@P),.0004)
    # Bound normalized gate deviations against every fresh lift using the 32-dimensional Gram contraction.
    nq=math.sqrt((12 if n==16 else 13)/d+1.e-6)
    limit('bias abs',abs(gb-c[-1]),1e-5)
    worst=1.
    for i in range(L):
        u,gate=controls(obj,a,i)
        A,G,_,_,base,*_=u
        limit('gate norm',l2(gate),2.71)
        desired=K.gate(i,d,beta,gamma)
        limit('gate pullback',l1(gate@P-desired),2e-6)
        limit('source leakage before sigmoid',np.max(abs(norm(code@P.T)@gate.T))+gb,-98)
        limit('active value',abs(A),.59)
        limit('gate mass',l1(G),1.058)
        limit('query skip',abs(base),.0004)
        row,_=assess(u)
        worst=min(worst,row['lower'])
    require(worst>.943,'projected margin too small')
    # Oversized uniform constants also cover backend differences in the recorded coefficients.
    delta_gate=2.e-6/nq*1.001+2.e-7*120+1.e-5
    limit('nominal deviation',delta_gate,.0001)
    limit('off sum',math.exp(.0001-28)*128*(1+1/128**2)**7,9.e-11)
    limit('source norm sensitivity',math.sqrt(d)/.9999,51.)
    limit('query norm sensitivity',math.sqrt(d)/(math.sqrt(12)-.111),16.)
    pref=20*.041/math.sqrt(30)
    source=38*pref*12*128*math.exp(-97)
    pre=38*pref*12*9e-11*1.001
    active=pref*.60*1.06
    post=38*pref*12*9e-11*math.exp(2.71*16*.11)
    require(source<1.e-10 and pre<1.2e-8 and pre+active+post<.11,'tube')
    # Change in the current two-event nonlinear value at a matched block.
    dxs=51*.018*1.e-10
    dts=51*.005*.24*1.e-10
    dxq=16*.018*1.2e-8
    dtq=16*.005*.24*1.2e-8
    err_a=6*(6*dxq+2*dtq+6*dxs+2*dts+.1875*(3*dxs+1.5*dts))
    err_g=math.expm1(2.71*16*1.2e-8)
    require(err_a<1.e-6 and err_g<6.e-7,'active nonlinear deviation')
    change=pref*1.06*(1.e-6+.60*6.e-7)
    loss=4097*(1.2e-8+change+post)
    legal=.943-loss
    illegal=.0004+4097*1.2e-8
    require(legal>.93 and illegal<.0005,'not safely separated')
    return dict(tier=key,checked_layers=L,observed=stats,projection=worst,before=pre,
                after=post,source=source,update=active,active_delta=change,value_delta=err_a,
                gain_delta=err_g,score_loss=loss,lower=legal,upper_inactive=illegal)
if __name__=='__main__':
    print(json.dumps({k:test(k) for k in ('05','10')},sort_keys=True,indent=1))
