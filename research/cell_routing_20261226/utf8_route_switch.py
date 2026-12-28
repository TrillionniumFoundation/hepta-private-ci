"""One causal rescue slot. The gate stores one training-derived vote per observed byte pair."""
from collections import Counter
from math import exp2,log2
import numpy as np

from massive_panel import require
from utf8_suffix import JOINED


def train(seq):
    tables=[]
    sizes=[]
    for j in JOINED:
        c=Counter()
        for text in seq[j]:
            prev=256
            for x in text.encode():
                c[256*prev+x]+=1
                prev=x
        tables.append(c)
        sizes.append(c.total())
    out={}
    for k in set().union(*tables):
        values=[c[k]/n for c,n in zip(tables,sizes,strict=True)]
        j=max(range(10),key=values.__getitem__)
        if 2*values[j]>sum(values):
            out[k]=j
    return out


def switch(previous,base,special,rate):
    # posterior probability of the rescue state after the previous byte
    w=previous*(1-rate)+(1-previous)*rate
    m=min(base,special)
    u=(1-w)*exp2(m-base)
    v=w*exp2(m-special)
    return m-log2(u+v),v/(u+v)


def dataset(folder,prior):
    from utf8_route_search import load
    n,groups,full,fixed,_,_,_=load(prior)
    batches=[]
    for part in ("test","dev","b"):
        with np.load(folder/(part+".npz"),allow_pickle=False) as f:
            batches.append((f["n"],f["x"],f["data"]))
    counts,letters,matrix=map(np.concatenate,zip(*batches,strict=True))
    require((n==counts).all() and matrix.shape==(len(letters),21) and n.sum()==len(letters),"packed")
    start=np.cumsum(n)-n
    end=start+n-1
    row=np.arange(len(letters))
    pos=row-np.repeat(start,n)
    return dict(n=n,g=groups,full=full,x=letters.astype(int),h=matrix[:,1:11],f=matrix[:,0],
                s=matrix[:,11:21],start=start,end=end,row=row,pos=pos)


def vote(data,table,width,threshold):
    x,start,row,pos=(data[k] for k in ("x","start","row","pos"))
    key=np.roll(x,1)
    key[start]=256
    lookup=np.full(257*256,10,dtype=np.int16)
    for pair,head in table.items():
        lookup[pair]=head
    raw=lookup[key*256+x]
    # The event being predicted is excluded.
    sums=np.zeros((len(x)+1,10),dtype=np.int32)
    np.cumsum((raw[:,None]==np.arange(10)),axis=0,out=sums[1:])
    hist=sums[:-1]-sums[row-np.minimum(pos,width)]
    return np.where(hist.max(axis=1)>=threshold,hist.argmax(axis=1),10)


def base(data,edges,plan):
    n,h,f,start,row=(data[k] for k in ("n","h","f","start","row"))
    first,every,until,weak,strong=plan
    age=np.broadcast_to(n[:,None],(len(n),10)).copy()
    for k in range(first,33,every):
        costs=h[start+np.minimum(k,n)-1]
        scores=np.where(age>=k,costs,np.inf)
        lead=scores.argmin(axis=1)
        ref=scores[np.arange(len(n)),lead,None]
        allowance=np.where(edges[lead],strong,weak) if k<until else weak
        age[(scores>ref+allowance)&(age>k)]=k
    stop=np.repeat(age+start[:,None]-1,n,axis=0)
    at=np.minimum(row[:,None],stop)
    mix=h[at,np.arange(10)]+(f[:,None]-f[at])
    low=mix.min(axis=1)
    prefix=low-np.log2(np.mean(np.exp2(low[:,None]-mix),axis=1))
    step=np.diff(prefix,prepend=0.)
    step[start]=prefix[start]
    require(np.all(step>=-1e-9) and np.all(prefix<=f+2+1e-9),"base")
    return prefix,step,age.sum(axis=1),stop


def rescue(data,info,gate,rate,policy):
    prefix,step,visits,stop=info
    n,s,start,row,pos=(data[k] for k in ("n","s","start","row","pos"))
    selected=gate<10
    ids=np.minimum(gate,9)
    extra=selected&(row>stop[row,ids])
    if policy=="dormant":
        selected=extra
    elif policy!="all":
        raise ValueError("policy")
    special=np.where(selected,s[row,ids],step)
    visits=visits+np.add.reduceat(extra,start,dtype=np.int64)
    out=np.empty_like(step)
    posterior=np.zeros(len(n))
    for j in range(n.max()):
        i=np.flatnonzero(n>j)
        k=start[i]+j
        w=posterior[i]*(1-rate)+(1-posterior[i])*rate
        b=step[k]
        z=special[k]
        m=np.minimum(b,z)
        u=(1-w)*np.exp2(m-b)
        v=w*np.exp2(m-z)
        out[k]=m-np.log2(u+v)
        posterior[i]=v/(u+v)
    return np.add.reduceat(out,start),visits


def profile(data,info,out,weight):
    n,g,full,end=(data[k] for k in ("n","g","full","end"))
    f=data["f"][end]
    b=info[0][end]
    r,v=out
    m=np.minimum(np.minimum(f,b),r)
    score=m-np.log2((1-weight)*np.exp2(m-b)+weight*(.25*np.exp2(m-f)+.75*np.exp2(m-r)))
    require(np.isfinite(score).all() and (score<=f+2+1e-8).all() and (n<=v).all()
            and (v<=10*n).all(),"protected")
    delta=score-full
    quality={key:[float(v[i].sum()/den/10),float(delta[i].sum()/den)] for key,(i,den) in g.items()}
    z=np.array(list(quality.values()))
    summary=dict(worst=z.max(axis=0).tolist(),pooled=[float(v.sum()/n.sum()/10),
                 float(delta.sum()/n.sum())],fails=int(np.any(z>[.5,.02],axis=1).sum()))
    return summary,quality,score,v
