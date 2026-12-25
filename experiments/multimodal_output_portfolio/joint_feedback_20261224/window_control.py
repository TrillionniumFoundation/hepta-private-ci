"""Unnormalized four-bit prediction DP, executed via a paid, single-use reader."""
from itertools import combinations
from math import exp,log
import numpy as np

FEE=(4,8,8,16)
BITS=(np.arange(16)[:,None]>>np.arange(4))&1
GROUP=np.arange(16)
HIT=(BITS[:,None,:]==BITS[None,:,:])
GAIN=.125*HIT.sum(-1)+.5*HIT.all(-1)
ACTIONS=[(i,) for i in range(4)]
SETS=[(),*ACTIONS,*combinations(range(4),2)]


def require(q,label):
    if not q:
        raise ValueError(label)


def scalar(bits):
    return np.asarray(bits,dtype=int)@(1<<np.arange(4))


def frozen(p,neutral=False):
    # U[n,s,k] = price-free contribution at pre-observation s, response k.
    p=np.array(p,dtype=float)
    require(p.ndim==3 and p.shape[1:]==(16,16) and np.isfinite(p).all()
            and p.min()>=0 and np.max(abs(p.sum((1,2))-1))<1e-9,"joint law")
    pay=p@(-GAIN if neutral else np.exp(-GAIN))
    mass=p.sum(-1)
    def charge(x,w,c):
        return x+w*(c/256) if neutral else x*exp(c/256)
    z={}
    for subset in SETS:
        for s in range(16):
            mask=sum(1<<i for i in subset)
            if s&~mask:
                continue
            legal=(GROUP&mask)==s
            val=pay[:,legal].sum(1)
            w=mass[:,legal].sum(1)
            stop=charge(val.min(-1),w,int(len(subset)<2))
            z[mask,s]=(stop,val.argmin(-1),w)
    return z,charge


def schedule(p,kind='feedback'):
    require(kind in ('feedback','preset','immediate','neutral'),"kind")
    z,charge=frozen(p,kind=='neutral')
    n=len(p)
    ref=np.arange(n)
    def child(mask,s,m):
        flag=1<<m
        m0=mask|flag
        a=z[m0,s][0]+z[m0,s|flag][0]
        return charge(a,z[mask,s][2],FEE[m])
    stop=z[0,0][0]
    a=np.zeros((n,4,2),dtype=int)
    costs=[stop]
    for i in range(4):
        f=1<<i
        vals=[]
        for s in (0,f):
            header=z[f,s][0]
            v=np.stack([header,*[np.full(n,np.inf) if j==i else child(f,s,j)
                                for j in range(4)]],axis=1)
            vals.append(v)
        score=np.stack(vals,axis=1)
        if kind=='preset':
            a[:,i]=score.sum(1).argmin(-1)[:,None]
        else:
            a[:,i]=score.argmin(-1)
        v=np.take_along_axis(score,a[:,i,:,None],axis=2)[:,:,0].sum(1)
        costs.append(charge(v,z[0,0][2],8+FEE[i]))
    costs=np.stack(costs,1)
    root=costs.argmin(1) if kind!='immediate' else np.zeros(n,dtype=int)
    result=charge(costs[ref,root],z[0,0][2],32)
    return dict(first=root,second=a,decode={k:v[1] for k,v in z.items()},value=result)


def execute(plan,k,read):
    mask,s,price=0,0,32
    code=int(plan['first'][k])
    if code:
        price+=8
    for step in range(2):
        if not code:
            price+=1
            break
        j=code-1
        require(0<=j<4 and not mask&(1<<j),"repeated request")
        price+=FEE[j]
        x=int(read(j))
        require(x in (0,1),"bit")
        s|=x<<j
        mask|=1<<j
        if step==0:
            code=int(plan['second'][k,j,x])
    require(price<=64,"price cap")
    return int(plan['decode'][mask,s][k]),price,mask


def forward(p,plan,bits):
    cache=[(None,)*3]*len(p)
    requests=[]
    for u in range(len(p)):
        obs=[]
        def buy(j):
            require(j not in obs and len(obs)<2,"read order")
            obs.append(j)
            return int(bits[u,j])
        cache[u]=execute(plan,u,buy)
        require(cache[u][2]==sum(1<<j for j in obs),"billed observations")
        requests.append(len(obs))
    return np.array(cache),np.array(requests)


def marginal(p):
    # Preserve the full per-stream (preview,target) pair law exactly.
    q=np.ones_like(p)
    for i in range(4):
        cell=2*BITS[:,None,i]+BITS[None,:,i]
        v=np.stack([p[:,cell==k].sum(1) for k in range(4)],1)
        q*=v[:,cell]
    return q/q.sum((1,2),keepdims=True)


def evaluate(result,y,w,group):
    reply,cost,mask=result.T
    hit=(BITS[reply]==BITS[y])
    gains=GAIN[reply,y]
    losses=np.exp(cost/256-gains)
    def summary(ix):
        return -log(float(w[ix]@losses[ix])/w[ix].sum())
    scores=np.array([summary(group==k) for k in sorted(set(group))])
    return dict(ce=summary(np.arange(len(y))),gross=float(w@gains),fee=float(w@cost)/256,
            accuracy=(w@hit).tolist(),all_hit=float(w@hit.all(-1)),stops=int((mask==0).sum()),
            counts=[sum(int(k).bit_count()==j for k in mask) for j in range(3)],
            purchases=[int(((mask>>j)&1).sum()) for j in range(4)]),scores
