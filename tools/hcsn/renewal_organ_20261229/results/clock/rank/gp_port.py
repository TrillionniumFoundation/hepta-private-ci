"""Streaming parent-preserving column decision for a trusted clock_tail v3 caller."""
import numpy as np,json
import clock_guard as guard
import clock_bayes as cb
from clock_tail import count
from math import comb
from functools import lru_cache
from bisect import bisect_right
SCHEMA='colex-capacity-512-v1'

def require(ok,msg='rank'):
    if not ok:raise ValueError(msg)
@lru_cache(None)
def cut(n,k):
    y=[];s=0
    for x in range(256):
        t=k-x.bit_count()
        if t>=0:s+=comb(n-8,t)
        y.append(s)
    if s!=comb(n,k):raise ValueError('codec')
    return y

def unpack(n,k,addresses):
    top=8*((n+7)//8)
    payload=bytearray(len(addresses)*(top//8))
    off=0
    for a in addresses:
        q=k
        for i in range(top,0,-8):
            row=cut(i,q)
            x=bisect_right(row,a)
            a-=row[x-1]if x else 0
            q-=x.bit_count()
            payload[off]=x
            off+=1
    bits=np.unpackbits(np.frombuffer(payload,dtype='u1').reshape(len(addresses),-1)[:,::-1],axis=1,bitorder='little')
    return 1-2*bits[:,:n].astype('i1')

def shapes(n,policy):
    require(n in (32,96) and policy in ('count','edge'),'policy')
    return (n,) if policy=='count' else (3,n-6,3)

def code(x,policy):
    sizes=shapes(len(x),policy)
    start=0;neg=[];rank=0;N=1
    for size in sizes:
        k=0;r=0
        for j,s in enumerate(x[start:start+size]):
            if s<0:k+=1;r+=comb(j,k)
        neg.append(k);start+=size
        N*=comb(size,k)
        rank=rank*comb(size,k)+r
    return tuple(neg),rank,N//512

def group(n,neg,col,policy):
    sizes=shapes(n,policy)
    cap=[comb(l,k)for l,k in zip(sizes,neg)]
    N=1
    for c in cap:N*=c
    b=N//512
    require(0<=col<b,'column')
    rr=list(range(col,N,b));result=[]
    for l,k,c in zip(sizes[::-1],neg[::-1],cap[::-1]):
        result.append(unpack(l,k,[i%c for i in rr]));rr=[i//c for i in rr]
    return np.column_stack(result[::-1])

def eligibility(x,cells,contract):
    pred,act,_=guard.batch(x,cells,contract)
    parent=np.where(pred['parent']>0,1,-1)
    fee=8+8*np.all(parent[:,None]*act[:,:,1]>0,axis=1)
    return pred['edited'],fee

def exact(x):
    p,m=cb._integer(x)
    return sum(p),sum(m)

def choose(x,cells,contract):
    # Each column is scanned in the same order independently of the target's position.
    pp,mm=cb._masses(x)
    p=pp.sum(1);m=mm.sum(1)
    # Only rows with a possible fee-8 correction can compete.
    ix=np.flatnonzero(64*(m-p)-8*p>=-1.e-8*(p+m))
    if not len(ix):return -1,len(x),0,0
    old,fee=eligibility(x[ix],cells,contract)
    possible=(old>0)&(64*(m[ix]-p[ix])-fee*p[ix]>=-1.e-8*(p[ix]+m[ix]))
    cand=ix[possible]
    if not len(cand):return -1,len(x),len(ix),0
    score=m[cand]-p[cand]
    fees=fee[possible]
    top=float(score.max())
    first=np.flatnonzero(score>=top*(1-1e-8))
    best=-1;bestvalue=0
    for j in first:
        u,v=exact(x[cand[j]])
        if 64*(v-u)>int(fees[j])*u and v-u>bestvalue:
            bestvalue=v-u;best=int(cand[j])
    if best<0:
        for j,r in enumerate(cand):
            u,v=exact(x[r])
            if 64*(v-u)>int(fees[j])*u and v-u>bestvalue:
                bestvalue=v-u;best=int(r)
        return best,len(x),len(ix),len(cand)+len(first)
    return best,len(x),len(ix),len(first)


class RankGate:
    def __init__(self,n,policy='count'):
        self.n=n;self.policy=policy
        self.widths=shapes(n,policy)
        self.t=0
        self.k=[0]*len(self.widths)
        self.r=[0]*len(self.widths)
    def feed(self,s):
        require(type(s)is int and s in (-1,1) and self.t<self.n,'symbol')
        pos=self.t
        for i,w in enumerate(self.widths):
            if pos<w:
                if s<0:
                    self.k[i]+=1
                    self.r[i]+=comb(pos,self.k[i])
                break
            pos-=w
        self.t+=1
    def snapshot(self):
        return json.dumps([SCHEMA,self.n,self.policy,self.t,self.k,self.r],separators=(',',':'))
    @classmethod
    def resume(cls,blob):
        schema,n,policy,t,k,r=json.loads(blob)
        gate=cls(n,policy)
        require(schema==SCHEMA and type(t)is int and 0<=t<=n and len(k)==len(r)==len(gate.widths),'cursor')
        cursor=t
        for a,b,l in zip(k,r,gate.widths):
            u=min(cursor,l)
            require(type(a)is int and 0<=a<=u and type(b)is int and 0<=b<comb(u,a),'state')
            cursor-=u
        gate.t=t;gate.k=k;gate.r=r
        return gate
    def address(self,sign):
        require(self.t==self.n and sign in(-1,1),'unfinished')
        total=1;rank=0;counts=[]
        for n,k,r in zip(self.widths,self.k,self.r):
            total*=comb(n,k)
            rank=rank*comb(n,k)+r
            counts.append(k if sign>0 else n-k)
        return tuple(counts),rank if sign>0 else total-1-rank,total//512
    def finish(self,base,fee,p,m,cells,contract):
        """p,m are exact v3 masses. base is the previous v2 sign. Returns sign and cost."""
        require(base in(-1,1)and fee in(8,16) and self.t==self.n,'ports')
        require(count(self.n,p,m)==self.n-sum(self.k),'mass/counter')
        neg,address,b=self.address(base)
        u,v=(sum(p),sum(m))if base>0 else(sum(m),sum(p))
        if 2*sum(neg)>=self.n or 64*(v-u)<=fee*u or b==0:return base,(0,0,0)
        peers=group(self.n,neg,address%b,self.policy)
        w,total,old,checks=choose(peers,cells,contract)
        return (-base if w==address//b else base),(total,old,checks)
