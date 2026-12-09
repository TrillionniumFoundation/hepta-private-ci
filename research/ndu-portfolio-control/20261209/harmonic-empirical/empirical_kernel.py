"""Recover the empirical quadratic law objective from complete registered deliveries."""
from decimal import Decimal, localcontext
from fractions import Fraction as F
import json
from pathlib import Path

import numpy as np

SCALE = 10**15
KERNEL_ERROR = F(2, SCALE)
RISK_ERROR = 3*KERNEL_ERROR
INVERSE_ERROR = F(3, SCALE)


def load_arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {k: archive[k].astype(np.int64) for k in archive.files}


def gram(rows):
    distances = []
    for key, scale in (("image",255),("audio",32767),("video",255)):
        matrix = np.stack([row[key].reshape(-1) for row in rows])
        product = matrix @ matrix.T
        squared = product.diagonal()[:,None] + product.diagonal()[None,:] - 2*product
        assert (squared>=0).all()
        distances.append((squared,matrix.shape[1]*scale**2))
    labels=np.stack([r["text"] for r in rows])
    tokens=(labels[:,None,:]!=labels[None,:,:]).sum(-1)
    result=np.empty((len(rows),len(rows)),dtype=np.int64)
    entries=[]
    with localcontext() as ctx:
        ctx.prec = 64
        for i in range(len(rows)):
            for j in range(i+1):
                d=F(int(tokens[i,j]))+sum(F(int(table[i,j]),div) for table,div in distances)
                assert 0<=d<=8
                z=Decimal(d.numerator)/Decimal(d.denominator)
                k=((z*(-50)).exp()+(z*(-50)/9).exp()+(z*(-1)/2).exp())/3
                fixed=int((k*SCALE).to_integral_value())
                assert 0<=fixed<=SCALE
                result[i,j]=result[j,i]=fixed
                entries.append([i,j,fixed])
    assert np.all(result.diagonal()==SCALE)
    return result,entries


def coefficients(root, fold, out):
    records=json.loads((root/f"receipts/{fold.upper()}_RECORDS.json").read_bytes())
    rows=[]
    bits=[]
    for rec in records:
        n=rec["block"]
        for rep,b in enumerate(rec["bits"]):
            bits.append(b)
            for act in ("text","audio"):
                rows.append(load_arrays(root/f"observations/{fold}/block-{n:03d}/rep-{rep}/{act}/OBSERVATION.npz"))
    rows.append(load_arrays(root/"target/OBSERVATION.npz"))
    N=len(bits)
    K,entries=gram(rows)
    np.save(out/f"{fold}-gram-scaled-int64.npy",K,allow_pickle=False)
    # Feature difference is [v0 + s0*v1 + s1*v2] / N in the full Gram basis.
    v=np.zeros((3,len(rows)),dtype=np.int64)
    v[0,-1]=-N
    vals=[[[],[]] for _ in range(2)]
    for rep,b in enumerate(bits):
        v[0,2*rep]=1
        v[b+1,2*rep]=-1
        v[b+1,2*rep+1]=1
        for a in (0,1):
            exact=F(SCALE,SCALE+int(K[2*rep+a,-1]))
            vals[b][a].append(round(SCALE*exact))
    assert all(vals[b][a] for b in (0,1) for a in (0,1))
    product=v.astype(object)@K.astype(object)@v.T.astype(object)
    names=[(0,0,1),(0,1,2),(0,2,2),(1,1,1),(1,2,2),(2,2,1)]
    coeff=tuple(F(int(product[i,j])*w,N*N*SCALE) for i,j,w in names)
    z=tuple(tuple(F(sum(nums),len(nums)*SCALE) for nums in group) for group in vals)
    return {"r":coeff,"z":z,"p":F(bits.count(1),N),"prefixes":N,"gram_entries":len(entries)}
