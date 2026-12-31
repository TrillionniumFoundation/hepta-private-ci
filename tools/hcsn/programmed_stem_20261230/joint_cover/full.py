"""Stress the transfer bound using full-width F32 matrices and binary64 evaluation."""
from pathlib import Path
import sys,json
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from certificate import K,prep,controls,pairs,step,logistic,assess,require,norm,l2
from run import tensor

def execute(obj,ids):
    m,b,*_=obj
    L,d,_=b.shape
    n=len(ids)
    types=ids//d
    it=iter(K.tensors(obj,K.Portable()))
    calls=0
    def linear(x,where):
        nonlocal calls
        key,shape,_,pages=next(it)
        require(key==where+'.weight','tensor order')
        mat=tensor(pages,shape)
        tag,dim,_,blocks=next(it)
        require(tag==where+'.bias','bias order')
        calls+=2
        return x@mat.astype('f8').T+tensor(blocks,dim).astype('f8')
    y=linear(pairs(ids,d).astype('f8'),'input_projection')
    initial=y.copy()
    peaks={}
    def measure(name,val):
        peaks[name]=max(peaks.get(name,0.),float(val.max(initial=0)))
    for i in range(L):
        p='blocks.'+str(i)+'.'
        z=norm(y)
        v=linear(z,p+'drive')
        dt=.05+.95*logistic(linear(z,p+'time'))
        g=logistic(linear(z,p+'gate'))
        measure('pre_gate_off_mass',g[n:][(types>i)].sum(axis=1))
        measure('post_gate_off_mass',g[n:][(types<i)].sum(axis=1))
        a=h=np.full((n,d),.5)
        for sl in (slice(0,n),slice(n,None)):
            h,a=step(v[sl],dt[sl],h,a)
            g[sl]*=6*(h-.375)
        dy=linear(g,p+'out')/np.sqrt(L)
        y+=dy
        measure('source',l2(y[:n]-initial[:n]))
        measure('before',l2(y[n:]-initial[n:])[types>i])
        measure('match',l2(dy[n:])[types==i])
        measure('after',l2(y[n:]-initial[n:])[types<=i])
    scores=np.hstack([linear(y,'heads.'+name) for name in m['order']])[n:]
    require(next(it,None) is None and calls==8*L+16,'unfinished replay')
    return scores,peaks,calls

def test(key):
    obj=K.load(key)
    b=obj[1]
    L,d,_=b.shape
    a=prep(obj)
    ids=[]
    witness=[]
    projected=[]
    for i in range(L):
        u,_=controls(obj,a,i)
        row,target=assess(u)
        b[i]=target
        s,j,k=row['row']
        ids.append(d*i+128*s+j)
        witness.append((k,row['sign']))
        A,G,R,H,base,V,scale=u
        factor=(A[s,j]@V)[:,None,None]*G[j,None,:,None]
        projected.append(base[j]+scale*((factor*(2*target.reshape(d//128,128,28).astype('f8')-1)).sum((0,1))@(R@H).T))
    size=64 if d==2560 else 32
    for i in range(size):
        near=i^1
        ids.append(d*i+(i*151+113)%d)
        if i>=L:ids.append(d*i+((near*271+9)%d))
    ids=np.array(ids,dtype='<i8')
    scores,peaks,calls=execute(obj,ids)
    ok=ids<L*d
    signed=(2*b.reshape(-1,28)[ids[ok]].astype('f8')-1)*scores[ok]
    error=abs(scores[:L]-np.array(projected))
    witness_min=min(float(scores[i,k])*s for i,(k,s) in enumerate(witness))
    require(np.isfinite(scores).all() and signed.min()>.939 and abs(scores[~ok]).max()<.0005,'failure')
    require(peaks['source']<1.e-10 and peaks['before']<1.2e-8 and peaks['after']<.11,'state bounds')
    return dict(tier=key,addresses=K.sha(ids),fields=K.sha(b),tensors=calls,scores=K.sha(scores),
           valid=int(ok.sum()),inactive=int((~ok).sum()),weakest_signed=witness_min,minimum=float(signed.min()),
           max_illegal=float(abs(scores[~ok]).max()),projected_drift=float(error.max()),peaks=peaks)

if __name__=='__main__':
    print(json.dumps({k:test(k) for k in ('05','10')},sort_keys=True,indent=1))
