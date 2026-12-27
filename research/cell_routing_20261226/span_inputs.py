"""Frozen training-only projection, split-rank fixtures and inspectable basis records."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from collect_inputs import arrays,split
from collect_stats import body,digest,need
from open_decoder import BASE
from open_tasks import normalized
from three_audit import accepted,read
from three_learn import inputs


def stamp(a,kind="<f8"):
    return sha256(np.asarray(a,dtype=kind).tobytes()).hexdigest()


def fit(x):
    a = np.asarray(x,np.float64)
    need(a.shape==(128,711) and np.isfinite(a).all(),"unlabelled training inputs")
    _,s,b = np.linalg.svd(a,full_matrices=False)
    rank = int(np.sum(s > s[0]*max(a.shape)*np.finfo(np.float64).eps))
    need(rank==103 and s[rank-1]>0.06 and s[rank]<1e-10,"rank")
    b = b[:rank].copy()
    b[b[np.arange(rank),np.argmax(np.abs(b),axis=1)]<0]*=-1
    need(np.max(np.abs(b@b.T-np.eye(rank)))<1e-10 and
         np.max(np.abs(a-(a@b.T)@b))<1e-10,"basis verification")
    return s,b


def signature(x,s,b,z):
    return dict(numpy=np.__version__,rank=len(b),words=x.shape[1]-1,
                training=stamp(x[:128]),vector=stamp(b),coordinates=stamp(z),values=stamp(s),
                energy={str(r):float(s[:r]@s[:r]/(s@s)) for r in (31,63,103)},
                smallest=float(s[102]),discarded=float(s[103]),
                gram_gap=float(np.max(np.abs(x[:,:-1]@x[:128,:-1].T-z@z[:128].T))))


def banks(x,z):
    need(z.shape==(640,103) and x.shape==(640,712),"shapes")
    yield "wide",x
    rng = np.random.Generator(np.random.PCG64(8301))
    sign = 2*rng.integers(0,2,(711,31),dtype=np.int8)-1
    sketch = normalized((x[:,:-1]!=0).astype(np.float64)@sign.astype(np.float64))
    need(np.array_equal(np.rint(sketch*256),np.asarray(arrays()[0])),"prior random matrix")
    yield "random31",sketch
    for n in (31,63,103):
        prefix = z[:,:n]
        yield f"p{n}",np.column_stack((prefix,np.ones(len(prefix))))
        yield f"unit{n}",normalized(prefix)


def public():
    items,words,x = inputs()
    s,b = fit(x[:128,:-1])
    z = x[:,:-1]@b.T
    return items,words,x,s,b,z


def deploy(z,logs,profile):
    first = np.rint(np.column_stack([z[:,:31],np.ones(640)])*256).astype("<i2")
    second = np.rint(normalized(z[:,:31])*256).astype("<i2")
    need(max(np.abs(a.astype(np.int64)).max() for a in (first,second))<=1024,"feature limits")
    scope = dict(rule="train128_svd31_maxabs_positive_q8",terms=stamp(first,"<i2"),
                 q=stamp(second,"<i2"),width=31,query_count=512)
    queries,parts = split(first.tolist(),second.tolist(),logs,profile)
    # The previous arrays used different features. Never reuse their transform identifier.
    for part in parts:
        part["scope"]["transforms"] = digest(scope)
    return queries,parts,scope


def fixtures(src):
    verified = json.loads((Path(src)/"three_ledger.json").read_bytes())
    logs = accepted(read(src),verified)
    return deploy(public()[-1],logs,digest(verified))[:2]


def materialize(src,folder):
    verified = json.loads((Path(src)/"three_ledger.json").read_bytes())
    logs = accepted(read(src),verified)
    _,words,x,s,b,z = public()
    meta = signature(x,s,b,z)
    tests,parts,meta["deployed"] = deploy(z,logs,digest(verified))
    meta["scope"] = digest(parts[0]["scope"])
    folder.mkdir(mode=0o700)
    (folder/"queries.json").write_bytes(body(tests)+b"\n")
    for part in parts:
        (folder/("rank_"+str(part["rank"])+".json")).write_bytes(body(part)+b"\n")
    (folder/"span_basis.json").write_bytes(body(meta)+b"\n")
    # The full representation is deterministic under the pinned single-thread LAPACK build.
    # Other builds may pick a different orthonormal basis for repeated singular values.
    np.savez_compressed(folder/"projection.npz",terms=np.asarray(words),right=b,
                        singular=s,coordinates=z)
    print(meta["scope"],meta["gram_gap"])


if __name__=="__main__":
    materialize(Path(sys.argv[1]),Path(sys.argv[2]))
