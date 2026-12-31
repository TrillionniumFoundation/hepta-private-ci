"""R5 cursor closure, runtime and controls. No non-synthetic inputs."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
root=Path(__file__).resolve().parent
sys.path.insert(0,str(root))
import r5_live as z
import r4_exact as r
from r4_dev import prior
def mid(j,c,b,q,k):
    return (1<<22)+j+c*32+b*2048+q*8192+k*262144
def group(c,d):
    return min(3,max(0,(d-(c*(48-c))//24+3)//2))
def direct(state,age,c,b,q,k,s,w):
    if s<0:c,q,k=48-c,16-q,15-k
    if age==64:
        i=16*((4*c+b)*17+q)+k
        change=(w[i//8]>>(i%8))&1
    else:change=c<=20 and q<=8
    assert state<1<<23 and z.act(state,s,w)==(-s if change else s)
def check():
    if not __debug__:raise RuntimeError('enable assertions')
    rows={(0,0,-1)};w=z.load();edges=0
    for t in range(48):
        nxt=set()
        for c,d,p in rows:
            state=t+256*c+16384*min(27,d)+524288*max(0,p)
            for a in(0,1):
                k=c+a;u=d+int(p>=0 and p!=a)
                if t==47:
                    b=group(k,u)
                    nxt.add((k,b,0,0));nextstate=mid(0,k,b,0,0)
                else:
                    nxt.add((k,u,a));nextstate=(t+1)+k*256+16384*min(27,u)+524288*a
                assert z.feed(state,2*a-1)==nextstate
                edges+=1
        rows=nxt
    hits={}
    for t in range(48,128):
        nxt=set()
        for c,b,q,k in rows:
            state=mid(t-48,c,b,q,k) if t<=64 else t+256*c+16384*q
            for a in (0,1):
                s=z.feed(state,2*a-1)
                m=q+a if t%16 else a
                j=(2*k+a)%16 if t<64 else 0
                g=b if t<64 else 0
                want=mid(t-47,c,g,m,j) if t<64 else t+1+256*c+16384*m
                assert s==want and s<1<<23
                nxt.add((c,g,m,j))
                edges+=1
        rows=nxt
        if t+1 in (64,96,128):
            hits[str(t+1)]=len(rows)
            for c,b,q,k in rows:
                state=mid(16,c,b,q,k) if t==63 else t+1+256*c+16384*q
                for a in (-1,1):direct(state,t+1,c,b,q,k,a,w)
    return dict(edges=edges,physical=hits,checks=2*sum(hits.values()))
def exercise():
    rng=np.random.default_rng(366707538)
    n=16384
    stats={}
    w=z.load()
    for name,t,p,h,sw in r.LAWS:
        truth=(2*rng.integers(2,size=n)-1).astype('i1')
        X=np.empty((n,t),'i1')
        for j in range(t):
            if j in sw:truth=-truth
            elif j and h:truth=np.where(rng.integers(8,size=n)<h,-truth,truth)
            X[:,j]=np.where(rng.integers(20,size=n)<p,truth,-truth)
        a=prior(X)
        y=[]
        for x,old in zip(X.tolist(),a):
            state=0
            for j,o in enumerate(x):
                state=z.feed(state,o)
                if j in (46,47,63,64,95):state=int.from_bytes(state.to_bytes(3,'little'),'little')
            c=x[:48].count(1)
            d=sum(u!=v for u,v in zip(x[:47],x[1:48]))
            b=group(c,d)
            q=x[-16:].count(1)
            k=sum((o==1)<<i for i,o in enumerate(x[-1:-5:-1]))
            direct(state,t,c,b,q,k,int(old),w)
            y.append(z.act(state,int(old),w))
        y=np.array(y,'i1')
        # Hidden labels accessed only in this post-decision instrumentation.
        good=a==truth;end=y==truth
        stats[name]=dict(old=int(good.sum()),edited=int(end.sum()),damage=int((good&~end).sum()),
            repairs=int((end&~good).sum()),net=int(end.sum()-good.sum()),sha256=hashlib.sha256(y.tobytes()).hexdigest())
    return dict(seed=366707538,n=n,stats=stats)
if __name__=='__main__':
    print(json.dumps(dict(closure=check(),sample=exercise()),indent=1,sort_keys=True))
