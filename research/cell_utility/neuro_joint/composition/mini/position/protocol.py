"""Trusted counting and reproducible simulations of ideal integer mechanisms."""
from math import log1p
from struct import Struct

import numpy as np

from ..source import END, WORDS, check


HEADER = Struct("<2sB8sHHI")
DRAWS = 64
TABLES = ((9,16),(9,8),(9,5),(4,16),(4,8),(4,5))
PRIMARY = (4,5)


def epsilon(b,rounds=1):
    check(b>0 and rounds>=1,"budget")
    return 24*rounds*log1p(1/b)


def contribution(labels):
    check(len(labels)<=4,"at most four trials per identity")
    out = np.zeros((3,9),dtype=np.int64)
    for y in labels:
        check(0<=y<len(WORDS),"label")
        for j,t in enumerate(WORDS[y]):
            out[j,t] += 1
            if t==END:
                break
    check(out.sum()<=12,"identity contribution")
    return out


def bins(table,n):
    check(table.shape==(3,9) and n in (4,9),"shape")
    return table.copy() if n==9 else np.column_stack(
        (table[:,:2],table[:,2:8].sum(axis=1),table[:,8]))


def restore(values):
    if values.shape[-1]==9:
        return values.astype(float)
    check(values.shape[-1]==4,"binning")
    return np.concatenate((values[...,:2],np.repeat(values[...,2:3]/6,6,axis=-1),
                           values[...,3:4]),axis=-1)


def noise(b,groups,salt):
    # Public replay only. Ideal independent uniform integer draws would
    # implement the mechanism. These seeded samples do NOT secure data.
    check(isinstance(b,int) and b>0 and groups in (4,9),"noise configuration")
    rng = np.random.default_rng([2412799,b,groups,*salt])
    failures = np.zeros(2*DRAWS*3*groups,dtype=np.int64)
    left = np.arange(len(failures))
    while len(left):
        left = left[rng.integers(0,b+1,size=len(left))!=0]
        failures[left] += 1
    plus,minus = failures.reshape(2,DRAWS,3,groups)
    return plus-minus


def quantize(values,bits):
    check(bits in (5,8,16) and values.dtype.kind in "iu","precision")
    positive = np.clip(values,0,65535).astype(np.int64)
    return np.minimum((positive+4)//8,31) if bits==5 else np.minimum(positive,(1<<bits)-1)


def packet(values,n,bits,version):
    check((n,bits) in TABLES and values.shape==(3,n) and 0<=version<=65535,"release shape")
    coded = quantize(values,bits)
    raw = sum(int(v)<<(bits*j) for j,v in enumerate(coded.ravel()))
    payload = raw.to_bytes((3*n*bits+7)//8,"little")
    return HEADER.pack(b"PS",bits,b"phase001",n,version,len(payload))+payload


def decode(raw,n,bits,version):
    check((n,bits) in TABLES and len(raw)==HEADER.size+(3*n*bits+7)//8,"schema or length")
    check(HEADER.unpack_from(raw)==(b"PS",bits,b"phase001",n,version,len(raw)-HEADER.size),
          "generation or format mismatch")
    value = int.from_bytes(raw[HEADER.size:],"little")
    check(value>>(n*bits*3)==0,"nonzero padding")
    result = np.array([(value>>(bits*j))&((1<<bits)-1) for j in range(n*3)]).reshape(3,n)
    if bits==5:
        result *= 8
    check(packet(result,n,bits,version)==raw,"drift")
    return result


def wire(values,n,bits,version):
    frames = [packet(v,n,bits,version) for v in values]
    received = np.stack([decode(raw,n,bits,version) for raw in frames])
    check(np.array_equal(received,quantize(values,bits)*(8 if bits==5 else 1)),"transmission")
    return restore(received),len(frames[0])


def release(table,n,b,source,version,schedule):
    clean = bins(table,n)
    # The two bit widths are alternative postprocessings of the same draw.
    # Distinct actual epochs and sources receive different random streams.
    return clean[None]+(noise(b,n,(schedule,source,version)) if b else 0)


def prior(values):
    """Position only. Stop on first END and weight subsequent factors by one."""
    check(values.ndim==3 and values.shape[1:]==(3,9) and (values>=0).all(),"counts")
    p = (values+.5)/(values.sum(axis=2,keepdims=True)+4.5)
    q = np.ones((len(values),len(WORDS)))
    for i in range(3):
        active = WORDS[:,i-1]!=END if i else np.ones(len(WORDS),dtype=bool)
        q *= np.where(active,p[:,i,WORDS[:,i]],1.)
    check(np.allclose(q.sum(axis=1),1.,rtol=0,atol=1e-12),"invalid output")
    return q
