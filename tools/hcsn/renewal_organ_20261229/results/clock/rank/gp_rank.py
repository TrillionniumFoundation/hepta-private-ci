"""Bounded static-risk editing using colex columns. No query labels or scenario identity."""
from math import comb
from functools import lru_cache
from bisect import bisect_right
import numpy as np
import gp_bound as g

def rank(x):
    k=0;r=0
    for i,s in enumerate(x):
        if s==-1:k+=1;r+=comb(i,k)
    return k,r

@lru_cache(None)
def cut(n,k):
    y=[];s=0
    for x in range(256):
        t=k-x.bit_count()
        if t>=0:s+=comb(n-8,t)
        y.append(s)
    if s!=comb(n,k):raise ValueError('codec')
    return y
def peers(n,k,c):
    N=comb(n,k)
    b=N//512
    if not 0<=c<b:raise ValueError('column')
    num=(N-1-c)//b+1
    payload=bytearray(num*(n//8))
    off=0
    for a in range(c,N,b):
        q=k
        for i in range(n,0,-8):
            row=cut(i,q)
            x=bisect_right(row,a)
            a-=row[x-1]if x else 0
            q-=x.bit_count()
            payload[off]=x
            off+=1
    bits=np.unpackbits(np.frombuffer(payload,dtype='u1').reshape(num,-1)[:,::-1],axis=1,bitorder='little')
    return 1-2*bits.astype('i1')

def eligibility(x):
    pred,act,_=g.guard.batch(x,g.cells,g.c)
    parent=np.where(pred['parent']>0,1,-1)
    fee=8+8*np.all(parent[:,None]*act[:,:,1]>0,axis=1)
    return pred['edited'],fee

def exact(x):
    p,m=g.cb._integer(x)
    return sum(p),sum(m)

def winner(n,k,c):
    # Each column is scanned in the same order independently of the target's position.
    x=peers(n,k,c)
    pp,mm=g.cb._masses(x)
    p=pp.sum(1);m=mm.sum(1)
    # Only rows with a possible fee-8 correction can compete.
    ix=np.flatnonzero(64*(m-p)-8*p>=-1.e-8*(p+m))
    if not len(ix):return -1,len(x),0,0
    old,fee=eligibility(x[ix])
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

def selected(row,base,fee):
    n=len(row)
    if base*row.sum()<=0:return False,0,0,0
    k,r=rank(base*row);b=comb(n,k)//512
    if b==0:return False,0,0,0
    u,v=exact(base*row)
    if 64*(v-u)<=int(fee)*u:return False,0,0,0
    i,total,old,exp=winner(n,k,r%b)
    return i==r//b,total,old,exp
