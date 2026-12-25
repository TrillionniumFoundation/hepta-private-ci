"""Single-hit path histograms, public grouping and a two-stage adaptive release."""
from itertools import product
from math import log1p

import numpy as np

from ..position.protocol import DRAWS, HEADER
from ..source import END, INDEX, WORDS, check


K = len(WORDS)
FIXED = {3:(INDEX[(0,)*3],INDEX[(1,)*3],INDEX[(END,)*3]),
         8:tuple(INDEX[w] for w in product((0,1),repeat=3))}
TERMINATED = WORDS[:,-1]==END


def sensitivity_bound(adaptive,b,rounds):
    check(b>0 and rounds>=1,"noise")
    return 8*(2 if adaptive else 1)*rounds*log1p(1/b)


def contribution(labels):
    check(len(labels)<=4 and all(0<=j<K for j in labels),"identity")
    return np.bincount(labels,minlength=K)


def grouping(names):
    k = len(names)
    check(k in FIXED and all(0<=j<K for j in names) and
          tuple(sorted(set(names)))==names,"support list")
    codes = k+TERMINATED.astype(int)
    codes[list(names)] = np.arange(k)
    return codes


def vector(counts,names):
    codes = grouping(names)
    sizes = np.bincount(codes)
    check(counts.shape==(len(names)+2,) and (counts>=0).all(),"counts")
    smooth = counts+2.5/len(counts)
    return (smooth/sizes)[codes]


def perturb(scale,columns,src,rounds,version,k,stage):
    # Seeded simulation of an ideal law. Never deploy this public stream.
    rng = np.random.default_rng([2412802,scale,src,rounds,version,k,stage])
    failures = np.zeros(2*DRAWS*columns,dtype=np.int64)
    active = np.arange(len(failures))
    while len(active):
        active = active[rng.integers(0,scale+1,len(active))!=0]
        failures[active] += 1
    first,second = failures.reshape(2,DRAWS,columns)
    return first-second


def encode(names,counts,adaptive,bits,version):
    k = len(names)
    check(k in FIXED and bits in (6,16) and (bits==6 or (k==8 and not adaptive))
          and 0<=version<65536,"format")
    check(counts.shape==(k+2,) and counts.dtype.kind in "iu","field")
    grouping(names)
    check(adaptive or names==FIXED[k],"fixed support changed")
    if bits==6:
        fields = (np.clip(counts,0,252)+2)//4
    else:
        check(counts.min()>=0 and counts.max()<65536,"unquantized counts")
        fields = counts
    x = sum(int(v)<<(j*bits) for j,v in enumerate(fields))
    length = bits*(k+2)
    if adaptive:
        x |= sum(int(v)<<(length+j*10) for j,v in enumerate(names))
        length += 10*k
    raw = x.to_bytes((length+7)//8,"little")
    tag = b"HA" if adaptive else b"HF"
    return HEADER.pack(tag,bits,b"paths001",k,version,len(raw))+raw


def decode(raw,k,adaptive,bits,version):
    length = bits*(k+2)+10*k*adaptive
    tag = b"HA" if adaptive else b"HF"
    check(k in FIXED and bits in (6,16) and len(raw)==HEADER.size+(length+7)//8
          and HEADER.unpack_from(raw)==(tag,bits,b"paths001",k,version,len(raw)-HEADER.size),
          "unexpected header")
    x = int.from_bytes(raw[HEADER.size:],"little")
    check(not x>>length,"padding")
    counts = np.array([(x>>(j*bits))&((1<<bits)-1) for j in range(k+2)])
    if bits==6:
        counts *= 4
    if adaptive:
        x >>= bits*(k+2)
        names = tuple((x>>(j*10))&1023 for j in range(k))
    else:
        names = FIXED[k]
    check(encode(names,counts,adaptive,bits,version)==raw,"packet drift")
    return names,counts


def publish(hist,k,adaptive,bits,b,src,rounds,version):
    check(hist.shape==(K,) and (hist>=0).all(),"donor histogram")
    draws = DRAWS if b else 1
    if adaptive:
        change = perturb(b,K,src,rounds,version,k,0) if b else 0
        ranking = np.argsort(-(hist[None]+change),kind="stable",axis=1)[:,:k]
        names = [tuple(sorted(map(int,v))) for v in ranking]
    else:
        names = [FIXED[k]]*draws
    values = np.stack([np.bincount(grouping(v),weights=hist).astype(np.int64) for v in names])
    check(np.all(values.sum(axis=1)==hist.sum()),"incomplete partition")
    if b:
        values += perturb(b,k+2,src,rounds,version,k,1+int(adaptive))
    return [encode(n,y,adaptive,bits,version) for n,y in zip(names,values,strict=True)]


def receive(first,second,k,adaptive,bits,version):
    probs,support = [],[]
    for a,b in zip(first,second,strict=True):
        v = np.zeros(K)
        selected = np.zeros(K,dtype=bool)
        for raw in (a,b):
            names,counts = decode(raw,k,adaptive,bits,version)
            v += vector(counts,names)
            selected[list(names)] = True
        probs.append(v/v.sum())
        support.append(selected)
    result = np.stack(probs)
    check(np.allclose(result.sum(axis=1),1,rtol=0,atol=1e-13),"normalization")
    return result,np.stack(support)
