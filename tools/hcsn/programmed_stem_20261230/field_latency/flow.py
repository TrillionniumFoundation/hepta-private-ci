"""Closed triangular flow for a constant HCSN drive and a continuous cascade of theta modes."""
from pathlib import Path
import json,hashlib,sys,math,os
from functools import lru_cache
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from hia_theta import positive_grid
from stem import advance
RATES,MASS,_=positive_grid()
R=.75
WIDTH=8
T=.35
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(x):return hashlib.sha256(x).hexdigest()
def stored(name,payload):
    f=D/name
    want=pack(payload)+b'\n'
    if f.exists():assert f.read_bytes()==want
    else:f.write_bytes(want)
def pair(a,b,t):
    u=np.abs(np.asarray(a)-np.asarray(b))*t
    return t*np.exp(-np.minimum(a,b)*t)*np.divide(-np.expm1(-u),u,out=np.ones_like(u,dtype=float),where=u!=0)
def triple(a,b,c,t):
    # Symmetric second divided difference. Use a local series when all three poles nearly coincide.
    lo,mid,hi=np.sort(np.broadcast_arrays(a,b,c),axis=0)
    v=(hi-lo)*t
    h=np.divide(pair(lo,mid,t)-pair(mid,hi,t),hi-lo,out=np.zeros_like(v),where=hi!=lo)
    if np.any(v<1e-3):
        u=(mid-lo)*t
        local=sum((-1)**k*sum(u**j*v**(k-j) for j in range(k+1))/math.factorial(k+2) for k in range(7))
        h=np.where(v<1e-3,np.exp(-lo*t)*t*t*local,h)
    return h
def coefficients(x):
    z=.825-x
    y=np.maximum(z,0)
    r=np.exp(-y)
    d=-np.expm1(-y)
    call=d*d*((469/2474)*(2+r)+(2944/11133)*(3+2*r+r*r))+(640/3711)*(y*r**4-d)
    put=(1+3*y)*np.exp(-3*y)
    hit=np.where(z>=0,(.625+.5*y)*r*r,1-.375*np.exp(2*np.minimum(0,z)))
    lam=.5+hit
    ready=.5/lam
    fixed=(3*np.clip(call,0,1)+9*put+4*ready*hit)/16
    return lam,ready,fixed,.1875*hit
@lru_cache(maxsize=256)
def terms(t):
    if not math.isfinite(t) or not 0<=t<=1e3:raise ValueError('duration outside profile')
    x=np.array([-1.,1.])
    lam,eq,fixed,c=coefficients(x)
    q=np.exp(-RATES*t)
    return (lam,eq,fixed,c,np.exp(-lam*t),np.exp(-R*t),c*pair(lam,R,t),q,
            -np.expm1(-RATES*t),RATES*pair(R,RATES,t),RATES*c[:,None]*triple(lam[:,None],R,RATES,t))
def initial(width=WIDTH):
    return np.full(width,.375),np.ones(width),np.zeros((width,len(RATES))),np.zeros((width,len(RATES)))
def event(bits):
    if type(bits)!=int or bits<0 or bits>=256:raise ValueError('eight channel mask')
    return (bits>>np.arange(WIDTH))&1
def evolve(initial,idx,t):
    b,u,z,right=initial
    lam,eq,fixed,c,decay,base,cross,survive,gain,db,du=terms(float(t))
    p=u-eq[idx]
    h=b-fixed[idx]
    y=fixed[idx]+base*h+cross[idx]*p
    v=eq[idx]+decay[idx]*p
    exact=survive*z+gain*fixed[idx,None]+db*h[:,None]+du[idx]*p[:,None]
    sampled=survive*right+gain*y[:,None]
    return y,v,exact,sampled
def run(masks,times,parts=(1.,),audit=False):
    if not parts or min(parts)<=0 or abs(sum(parts)-1)>1e-12:raise ValueError('bad partition')
    s=initial()
    for m,t in zip(masks,times,strict=True):
        idx=event(m)
        for ratio in parts:
            delta=float(ratio*t)
            old=s
            s=evolve(old,idx,delta)
            if audit:
                b,u=advance(2.*idx-1,old[0],old[1],delta)
                assert max(np.max(abs(b-s[0])),np.max(abs(u-s[1])))<2e-14
                assert all(np.min(h)>-1e-12 and np.max(h)<1+1e-12 for h in s)
    return s
def visible(s):
    return np.stack([s[0],s[1],s[2]@MASS,s[3]@MASS])
def error(s,t):
    return np.asarray([np.max(abs(x-y)) for x,y in zip(s,t)])
def jacobian(masks,times):
    # Columns give derivatives under a local boundary shift, with the total duration held fixed.
    lam=coefficients(np.array([-1.,1.]))[0]
    paths=[event(m) for m in masks]
    J=np.zeros((WIDTH,max(0,len(masks)-1)))
    trail=np.zeros(WIDTH)
    for i in range(len(masks)-1,0,-1):
        trail+=lam[paths[i]]*times[i]
        J[:,i-1]=np.exp(-trail)*(lam[paths[i]]-lam[paths[i-1]])
    prefix=initial()
    for i in range(len(masks)-1):
        prefix=evolve(prefix,paths[i],times[i])
        J[:,i]*=prefix[1]
    return J
