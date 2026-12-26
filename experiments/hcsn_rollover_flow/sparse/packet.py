"""One fixed-width word per causal time step, including all event addresses."""
from functools import lru_cache
from itertools import combinations
from math import comb
import numpy as np

# maximum events, bits per event value, transmitted bits per frame
BUDGETS=((3,3,20),(5,5,40))
D=20
T=11


def capacity(limit,bits):
    n=0
    starts=[]
    for m in range(limit+1):
        starts.append(n)
        n+=comb(D,m)*(1<<(m*bits))
    return np.array(starts,dtype=np.int64),n


@lru_cache(None)
def ranks(limit):
    rank=np.full(1<<D,-1,dtype=np.int32)
    address=1<<np.arange(D)
    sets=[]
    for m in range(limit+1):
        indices=np.array(list(combinations(range(D),m)),dtype=np.int16)
        mask=address[indices].sum(1)
        rank[mask]=np.arange(len(mask))
        sets.append(indices)
    return rank,sets


def pack(first,events,values,budget):
    limit,bits,width=budget
    n=len(first)
    assert events.shape==values.shape==(n,T,D) and first.shape==(n,D)
    assert events.dtype==bool
    assert np.all(np.sum(events,axis=2)<=limit)
    assert np.all((0<=values)&(values<2**bits))
    off,size=capacity(limit,bits)
    assert size<=1<<width<=1<<62
    rank,_=ranks(limit)
    m=events.sum(-1)
    idx=rank[events@(1<<np.arange(D))]
    assert (idx>=0).all()
    word=off[m]+(idx.astype(np.int64)<<(bits*m))
    for j in range(D):
        # Codes are appended in ascending channel order.
        trailing=events[:,:,j+1:].sum(-1)
        word+=np.where(events[:,:,j],values[:,:,j].astype(np.int64)<<(trailing*bits),0)
    assert (word<size).all()
    binary=((word[:,:,None]>>np.arange(width-1,-1,-1))&1).astype('u1')
    buf=np.column_stack((first.astype('u1'),np.packbits(binary.reshape(n,-1),axis=1)))
    assert buf.shape==(n,D+(T*width+7)//8)
    return buf


def unpack(buf,budget):
    limit,bits,width=budget
    n=len(buf)
    off,size=capacity(limit,bits)
    if buf.shape!=(n,D+(T*width+7)//8):
        raise ValueError('Wrong length')
    raw=np.unpackbits(buf[:,D:],axis=1)
    if raw[:,T*width:].any():
        raise ValueError('Padding must be zero')
    word=(raw[:,:T*width].reshape(n*T,width)@(1<<np.arange(width-1,-1,-1)))
    if np.any(word>=size):
        raise ValueError('Unused event code')
    m=np.searchsorted(off,word,side='right')-1
    _,sets=ranks(limit)
    events=np.zeros((n*T,D),bool)
    values=np.zeros((n*T,D),'u1')
    for j in range(1,limit+1):
        rows=np.where(m==j)[0]
        z=word[rows]-off[j]
        ids=sets[j][z>>(j*bits)]
        events[rows[:,None],ids]=True
        values[rows[:,None],ids]=(z[:,None]>>(bits*np.arange(j-1,-1,-1)))&((1<<bits)-1)
    return buf[:,:D].astype(float),events.reshape(n,T,D),values.reshape(n,T,D)
