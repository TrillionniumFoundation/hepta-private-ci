"""Handwritten continuous clocks and a single frozen linear readout. NumPy only."""
from functools import lru_cache
from pathlib import Path
import hashlib
import json
import numpy as np

ROOT=Path(__file__).resolve().parent
DURATIONS=(.5,.05,.025,.16,.88)


def check(v,msg='contract'):
    if not v:
        raise ValueError(msg)


@lru_cache(maxsize=1)
def weights():
    raw=(ROOT/'clock_weights.json').read_bytes()
    check(hashlib.sha256(raw).hexdigest()=='2ab6ffe9d44f05d17eef03c523616a10367b03779da80b1a58365c086da7044d','weight digest')
    d=json.loads(raw)
    check(d['schema']==1 and tuple(d['durations'])==DURATIONS,'head version')
    bank=np.asarray(d['coefficients'],dtype='<f8')
    check(bank.shape==(3,len(DURATIONS),5,2)and np.isfinite(bank).all(),'cell tables')
    return bank,d['readouts']


def valid(x):
    x=np.asarray(x)
    check(x.ndim==2 and x.shape[1] in (32,96) and x.dtype.kind in 'iuf' and
          np.all((x==-1)|(x==1)),'±1 rows of 32 or 96')
    return x.astype('i1',copy=False)


def renewal(bank,x,arm):
    """Exact active 2-of-4 lanes for each of five cells, or a matched EWMA bank."""
    check(arm in ('H','E'))
    n,t=x.shape
    k=bank.shape[1]
    hist=np.zeros((n,t+1,k))
    ll=np.zeros((n,3))
    if arm=='H':
        b=np.full((n,k,2),.5)
        a=b.copy()
    else:
        decay=bank[1,:,0,0]
    for j in range(t+1):
        if j<t:
            obs=x[:,j]
            p=.01+.98/(1.+np.exp(-4.*hist[:,j-1,:2]))
            ll[:,:2]+=np.where(obs[:,None]>0,np.log(p),np.log1p(-p))
            ll[:,2]-=np.log(2.)
            ll-=np.logaddexp.reduce(ll,axis=1)[:,None]
        else:
            obs=np.zeros(n,dtype='i1')
        if arm=='H':
            q=bank[obs+1]
            b=q[:,:,0]*b+q[:,:,1]*a+q[:,:,2]
            a=q[:,:,3]*a+q[:,:,4]
            u=(6.*(b-.375)/2.)*float(np.float32(1/3))
            hist[:,j]=2.*(u[:,:,0]-u[:,:,1])
        else:
            hist[:,j]=decay*hist[:,j-1]+(1.-decay)*obs[:,None]
    gate=np.exp(ll-ll.max(1,keepdims=True))
    gate/=gate.sum(1,keepdims=True)
    old=(gate[:,:2]*hist[:,-1,:2]).sum(1)
    return dict(old=old,hist=hist,gate=gate,ll=ll)


def common(x):
    """Stateless event signs, segment averages and empirical correlations, all observation-only."""
    n,t=x.shape
    x=x.astype(float)
    s=x[:,-1]
    front=x[:,:t//2]
    rear=x[:,t//2:]
    q=x.reshape(n,4,t//4).mean(2)
    z=x.mean(1)
    f=front.mean(1)
    g=rear.mean(1)
    a=x[:,:3*t//4].mean(1)
    b=q[:,3]
    d=.25*b-.75*a
    tail=x[:,-8:].mean(1)
    def lag(v,k=1):
        return (v[:,k:]*v[:,:-k]).mean(1)
    u=lag(x)
    v=lag(front)
    w=lag(rear)
    signed=np.column_stack((s,z,f,g,b,d,np.tanh(4*z),np.tanh(4*d),tail))
    context=np.column_stack((np.ones(n),np.full(n,float(t==96)),abs(z),abs(a),abs(b),abs(d),
                   abs(f),abs(g),abs(tail),np.tanh(6*abs(z)),np.tanh(6*abs(d)),z*z,d*d,
                   u,v,w,lag(x,2),lag(x,4),lag(x,8),lag(rear,3),lag(x[:,-12:]),v*w,
                   np.mean(q*q,1),abs(q[:,0]),abs(q[:,1]),abs(q[:,2]),q[:,0]*q[:,1],
                   s*z,s*d,s*tail,np.tanh(4*a)*np.tanh(3*b),np.tanh(5*z)*np.tanh(5*b)))
    return signed,context


def design(bank,x,arm,provided=None):
    if arm=='S':
        first,base=common(x)
        return (base[:,:,None]*first[:,None,:]).reshape(len(x),-1),np.zeros(len(x))
    family={'H':'H','E':'E','P':'H','Q':'E'}[arm]
    ready=provided if provided is not None else renewal(bank,x,family)
    m=ready['hist'][:,:-1]
    # P and Q use no direct observation summary. Matched scale from constant +1 response.
    if arm in ('P','Q'):
        final=renewal(bank,np.ones((1,96),dtype='i1'),family)['hist'][0,-2,-1]
        proxy=m[:,:,4]/final
    else:
        proxy=x
    first,base=common(proxy)
    w=ready['gate']
    ll=ready['ll']
    r=m[:,-1]
    t=x.shape[1]
    v=r[:,0]
    u=r[:,1]
    signed=np.column_stack((first,r,m[:,-2,4],m[:,-3,4],m[:,-4,[0,3,4]],m[:,-9,[0,3]],
                            m[:,-17,[0,3]],m[:,t//2-1,[0,1]],m[:,3*t//4-1,0]))
    extra=np.column_stack((w[:,:2],np.tanh((ll[:,:2]-ll[:,2:])/np.sqrt(t)),abs(r),np.sign(v*u),
                           r[:,4]*v,r[:,0]*r[:,1],proxy[:,-1]*v,np.mean(abs(m[:,:,0]),axis=1),
                           np.mean(m[:,:,0]**2,axis=1),np.mean(m[:,:,0]*m[:,:,1],axis=1)))
    context=np.column_stack((base,extra))
    return (context[:,:,None]*signed[:,None,:]).reshape(len(x),-1),ready['old']


def output(bank,head,x,arm):
    z,old=design(bank,x,arm)
    coef=np.asarray(head['w'],dtype='<f4').astype(float)
    check(coef.shape==(z.shape[1],) and np.all(np.isfinite(coef)))
    raw=np.sum(z*coef,axis=1)
    if arm=='S':
        return raw,old,raw
    score=raw+head['guard']*np.where(old>0,1.,-1.)
    return score,old,raw


def predict(x,*,arm='P',guard=None):
    """Signed terminal scores. Positive means +1, nonpositive means -1. Not probabilities."""
    x=valid(x)
    bank,heads=weights()
    check(arm in heads,'unknown readout')
    head=heads[arm]
    if guard is not None:
        check(arm!='S' and np.isscalar(guard) and np.isfinite(guard) and guard>=0,'guard')
        head=dict(head,guard=float(guard))
    return np.concatenate([output(bank,head,x[j:j+512],arm)[0]
                           for j in range(0,len(x),512)]) if len(x)else np.empty(0)


def decide(x,*,arm='P',guard=None):
    return np.where(predict(x,arm=arm,guard=guard)>0,1,-1).astype('i1')
