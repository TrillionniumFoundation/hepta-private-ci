"""Temporal training sensitivity. No test data. GPU or independent NumPy execution."""
import hashlib
import itertools
import json
from pathlib import Path
import sys
import time

import numpy as np

INPUT = None
Q = 1<<22
C = Q//32
N = 8192
M = 69
B = 128


def check(ok):
    if not ok:
        raise ValueError("replicate invariant")


def encode(data):
    return json.dumps(data,sort_keys=True,separators=(",",":")).encode()+b"\n"


def draw():
    prefix = b"hepta.uci357.timeblocks.v1\0"
    # Uniform residues among accepted 16-bit words. Row 0 keeps each block once.
    chunks = []
    j = size = 0
    while size<N*M:
        raw = b"".join(hashlib.sha256(prefix+k.to_bytes(8,"little")).digest()
                       for k in range(j,j+1024))
        j += 1024
        a = np.frombuffer(raw,dtype="<u2")
        b = a[a<(65536//M)*M] % M
        chunks.append(b)
        size += b.size
    choices = np.concatenate(chunks)[:N*M].reshape(N,M)
    return np.concatenate([np.arange(M)[None,:],choices]).astype("<i8")


def keys(prefix,*shape):
    return [prefix+"".join(map(str,row)) for row in itertools.product(*(range(k) for k in shape))]


PROB = keys("a",8)+keys("b",8,2)+keys("c",8,8)+keys("d",8,8,2)+keys("e",8,2,8)
ACT = keys("m",8)+keys("s",8,8)+keys("f",8)


def states(counts,xp,gpu):
    def total(a,dims):
        return a.sum(dim=dims) if gpu else a.sum(axis=dims)
    def risk(dims):
        levels = total(counts,dims)
        n = levels[...,0]+levels[...,1]
        s = levels[...,1]
        return n,(s*Q+n//2)//n,(s*(n-s)*Q+n//2)//n
    def compare(left,right,n):
        r = right+n*C
        return (r<left).long() if gpu else (r<left).astype(np.int64)
    ax,a,ra = risk((2,4,5,6))
    _,b,rb = risk((4,5,6))
    cx,c,rc = risk((2,3,5))
    _,d,rd = risk((2,3))
    _,e,re = risk((3,5))
    first = total(rb,-1)
    second = total(rd,-1)
    m = compare(ra,first,ax)
    s = compare(rc,second,cx)
    wait = ra+total(xp.minimum(rc,second+C*cx),-1)
    buy = first+total(re,(2,3))
    f = compare(wait,buy,ax)
    nrows = counts.shape[0]
    parts = [v.reshape(nrows,-1) for v in (a,b,c,d,e,m,s,f)]
    return xp.cat(parts,dim=1) if gpu else xp.concatenate(parts,axis=1)


def run(blocks,gpu):
    clock = time.perf_counter()
    population = np.zeros((M,1024),dtype=np.int64)
    check(len(blocks)==M)
    for i,block in enumerate(blocks):
        for k,n in block:
            check(0<=k<1024 and 0<n<=59 and population[i,k]==0)
            population[i,k] = n
    check((population.sum(1)==59).all())
    active = np.flatnonzero(population.sum(0))
    row = draw()
    if gpu:
        import torch as xp
        check(xp.cuda.is_available() and "T4" in xp.cuda.get_device_name(0))
        device = xp.cuda.get_device_name(0)
        values = xp.from_numpy(population[:,active]).to("cuda")
        where = xp.from_numpy(active.astype(np.int64)).to("cuda")
        indices = xp.from_numpy(row).to("cuda")
    else:
        xp = np
        device = "cpu"
        values,where,indices = population[:,active],active,row
    h = hashlib.sha256()
    output = []
    for i in range(0,N+1,B):
        selected = indices[i:i+B]
        k = len(selected)
        raw = values[selected]
        if gpu:
            joint = xp.ones((k,1024),device="cuda",dtype=xp.int64)
            joint[:,where] += 256*raw.sum(dim=1)
        else:
            joint = xp.ones((k,1024),dtype=xp.int64)
            joint[:,where] += 256*raw.sum(axis=1)
        y = states(joint.reshape(k,8,2,2,8,2,2),xp,gpu)
        check(y.shape==(k,len(PROB)+len(ACT)))
        host = (y.cpu().numpy() if gpu else y).astype("<i8")
        h.update(host.tobytes())
        output.append(host)
    data = np.concatenate(output)
    E = len(PROB)
    check((data[:,:E]>0).all() and (data[:,:E]<Q).all())
    check(((data[:,E:]==0)|(data[:,E:]==1)).all())
    rep = data[1:]
    votes = rep[:,E:].sum(0)
    p = (rep[:,:E].sum(0)+N//2)//N
    a = (4*votes>=3*N).astype(np.int64)
    def mapping(names,array):
        return dict(zip(names,array.tolist(),strict=True))
    def policy(prob,action):
        return dict(probs=mapping(PROB,prob),rules={str(C):mapping(ACT,action)})
    return dict(population=hashlib.sha256(encode(blocks)).hexdigest(),
                model=policy(p,a),control=policy(data[0,:E],data[0,E:]),
                votes=mapping(ACT,votes),hardware=device,version=str(xp.__version__),
                draws=hashlib.sha256(row.tobytes()).hexdigest(),
                output=h.hexdigest(),words=int(data.size),sample=N,
                seconds=round(time.perf_counter()-clock,5))


if __name__=="__main__":
    if INPUT is None:
        result = run(json.loads(Path(sys.argv[1]).read_bytes()),False)
        sys.stdout.buffer.write(encode(result))
    else:
        result = run(INPUT,True)
        Path("result.json").write_bytes(encode(result))
        print(result["hardware"],result["output"],result["words"])
