"""Exchangeable null. A conditional likelihood field, computed without static labels."""
from functools import lru_cache
from math import comb
import numpy as np
from clock_bayes import _tables,_integer,_masses
from clock_draw import draw,rows,save
from clock_fast import vectors
DYNAMIC=(1,2,4,5,7,8,9,10,11)
@lru_cache(None)
def histogram(n):
    if n not in (32,96):raise ValueError('length')
    p=[[1]*12]
    r=[[1]*12]
    for i,ws in enumerate(_tables(n)):
        pp=[[0]*12 for _ in range(i+2)]
        rr=[[0]*12 for _ in range(i+2)]
        for ones in range(i+1):
            for plus in (0,1):
                for model,(a,b,c,d)in enumerate(ws[plus]):
                    u=p[ones][model];v=r[ones][model]
                    pp[ones+plus][model]+=a*u+b*v
                    rr[ones+plus][model]+=c*u+d*v
        p,r=pp,rr
    if not (p==r[::-1] and all(sum(row[j] for row in p)==640**n for j in range(12))):
        raise ValueError('normalization')
    return p,r
def evidence(x,u,v,mode):
    n=x.shape[1]
    k=np.count_nonzero(x>0,axis=1)
    p,r=map(lambda a:np.array(a,dtype='f8'),histogram(n))
    total=np.array([comb(n,j)for j in range(n+1)],dtype='f8')[k]
    neg=2*k>n
    m=np.where(neg[:,None],v,u)[:,DYNAMIC]
    z=np.where(neg[:,None],r[k],p[k])[:,DYNAMIC]
    if mode=='minor':return m.sum(1)/z.sum(1)*total
    if mode=='balanced':return (m/z).mean(1)*total
    if mode=='unconditional':return (u+v)[:,DYNAMIC].sum(1)/(p+r)[k][:,DYNAMIC].sum(1)*total
    if mode=='second':return m[:,7]/z[:,7]*total
    if mode=='forced':return m[:,6]/z[:,6]*total
    raise ValueError(mode)
def test(d):
    rng=np.random.default_rng(3248102758619)
    modes=['minor','balanced','unconditional','second','forced']
    packets=[]
    for b in range(16):
        data=draw(rng,1024)
        for n in (32,96):
            ix,x=rows(data,n)
            f=vectors(x,bayes=False)
            a=np.where(f['hcsn_mix']>0,1,-1)
            lead=2*f['margins']-2*(f['memory'][:,:,0]-f['memory'][:,:,1])
            fee=8+8*np.all(a[:,None]*lead>0,axis=1)
            u,v=_masses(x)
            P=u.sum(1);N=v.sum(1)
            yes=np.where(a>0,P,N)
            fix=(64*(P+N-2*yes)>fee*yes)&(a*x.sum(1)<=0)
            base=np.where(fix,-a,a)
            cost=np.where(base>0,P,N)/(P+N)
            target=np.column_stack([data[3][ix],-data[3][ix]]).ravel()
            packets.append(np.column_stack([a,base,target,base*x.sum(1),cost,np.full(len(x),n),
                  data[0][ix].repeat(2),fee,*[evidence(x,u,v,mode) for mode in modes]]))
    a,base,y,vote,cost,n,g,fee,*es=np.vstack(packets).T
    z=[]
    for name,E in zip(modes,es):
        for threshold in (1,2,4,8,16,32,64,128,256,512,1024,2048):
            change=(64*(1-2*cost)>fee*cost)&((vote<=0)|(E>=threshold))
            exp=np.where(change,1-2*cost,0)
            gain=np.where(change,np.where(y==base,-1,1),0)
            z.append(dict(mode=name,t=threshold,expected=float(exp.sum()),n=int(change.sum()),
                     total=int(gain.sum()),loss=int((gain<0).sum()),gain32=int(gain[n==32].sum()),
                     gain96=int(gain[n==96].sum()),by_world=[int(gain[g==j].sum())for j in range(24)]))
    save(d,'cond_dev.json',dict(n=len(y),parent=int((a==y).sum()),guard=int((base==y).sum()),grid=z))
