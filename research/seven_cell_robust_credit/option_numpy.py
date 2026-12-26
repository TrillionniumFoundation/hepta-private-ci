"""Compute all values relative to not changing the installed action, using signed integers."""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import sys

import numpy as np

from option_device import PRICES
from option_law import draws
from option_verify import direct
from sense_prepare import check


def sources():
    for i,j in product(range(17),repeat=2):
        yield list(draws("observed",i,j,0,1,1))
    for i in range(9):
        for j in range(i+1,9):
            for h in range(1,8):
                yield list(draws("latent",i,j,h,1,1))


def recompute(block):
    # Marginalize the final reward sign symbolically. Given d=parent, no
    # admissible proposal can alter the outcome, so ignore that term here.
    histories = np.array(list(product(range(2),repeat=8)),dtype=np.int64)
    parent = histories[:,0]*histories[:,1]
    amend = (histories[:,6]-parent)
    probabilities = np.array([[n for _,_,n in group] for group in block],dtype=np.int64)
    gains = np.array([(i,-j) for i,j in product(range(64,961,64),range(64,1089,64))],dtype=np.int64)
    prior = (probabilities*parent).reshape(len(block),-1,2).sum(axis=1)
    start = prior[:,0,None]*gains[None,:,1]+prior[:,1,None]*gains[None,:,0]
    weight = (probabilities*amend).reshape(len(block),64,2,2).sum(axis=2)
    delta = weight[:,None,:,0]*gains[None,:,1,None]+weight[:,None,:,1]*gains[None,:,0,None]
    count = probabilities.reshape(len(block),64,4).sum(axis=-1)[:,None,:]
    p = np.array(PRICES,dtype=np.int64)[:,None,None,None,None]
    below = fixed = None
    for k in (3,2,1,0):
        keys = product(range(2),repeat=3+k)
        flip = np.array([direct(v)!=v[0]*v[1] for v in keys])
        table = flip*delta
        stop = np.stack((table,np.maximum(delta,0)),axis=0)[None]
        if k==3:
            below = stop
        else:
            pair = below[...,0::2]+below[...,1::2]
            below = np.maximum(stop,pair-p*count)
        uniform = (stop-p*count*k).sum(axis=-1)
        fixed = uniform if k==3 else np.maximum(fixed,uniform)
        count = count[...,0::2]+count[...,1::2]
        delta = delta[...,0::2]+delta[...,1::2]
    totals = np.stack((uniform,fixed,below.sum(axis=-1)),axis=-1)
    out = totals.transpose((0,2,3,1,4)).reshape(len(PRICES),len(block),255,6)
    return out+start[None,:,:,None]


def run(path):
    truth = np.memmap(path,"<i8","r",shape=(len(PRICES),541,255,6))
    code = [sha256() for _ in PRICES]
    data = list(sources())
    for i in range(0,len(data),12):
        v = recompute(data[i:i+12])
        check(np.array_equal(truth[:,i:i+12],v),"pointwise")
        for h,sl in zip(code,v,strict=True):
            h.update(sl.astype("<i8",copy=False).tobytes())
    return dict(matches=truth.size,prices={p:h.hexdigest() for p,h in zip(PRICES,code,strict=True)},
                sha256=sha256(Path(__file__).read_bytes()).hexdigest())


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),indent=2,sort_keys=True))
