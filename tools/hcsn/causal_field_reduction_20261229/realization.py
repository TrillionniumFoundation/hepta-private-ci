"""Finite-horizon response and balanced realization of the released seven heads."""
from pathlib import Path
import argparse
import json
import sys
import time
import numpy as np

HERE = Path(__file__).resolve().parent
RANK = HERE.parent / "causal_field_rank_20261229"
sys.path.insert(0,str(RANK))
from physical import PINS, check, digest, load
from tangent import coefficients

HORIZON = 96
ORDERS = (4,16,48,96)
PRIMARY = 48


def impulse(m):
    """Column j of G_i is the response to unit coordinate j, lag i."""
    d = m.d
    h = np.zeros((HORIZON+1,32,d),dtype="d")
    h[0] = m.input.T
    for l in range(m.layers):
        db,g,da,kb,ka,out,_ = coefficients(m,l)
        # One real linearized path; the underlying matrices are generated FP32.
        data = (h.reshape(-1,d) @ m.matrix(l,0).astype("d").T).reshape(h.shape)
        b,a = np.zeros((2,32,d))
        for i in range(HORIZON+1):
            b,a = db*b+g*a+kb*data[i],da*a+ka*data[i]
            data[i] = out*b
        h += (data.reshape(-1,d) @ m.matrix(l,3).astype("d").T).reshape(h.shape)
        del data
    return np.ascontiguousarray((h@m.head[:,:-1].astype("d").T).transpose(0,2,1))


def identify(G,bias):
    n = HORIZON//2
    def hankel(lag):
        return np.block([[G[lag+i+j] for j in range(n)] for i in range(n)])
    H,K = hankel(1),hankel(2)
    U,s,Vt = np.linalg.svd(H,full_matrices=False)
    planes = {}
    for r in ORDERS:
        z = np.sqrt(s[:r])
        u,v = U[:,:r],Vt[:r]
        A = (u.T @ K @ v.T)/z[:,None]/z[None,:]
        B = z[:,None]*v[:,:32]
        C = u[:28]*z
        planes[r] = dict(A=A,B=B,C=C,D=G[0].copy(),bias=bias.astype("d"))
    return planes,s


def generate(size,folder):
    m = load(size)
    start = time.process_time()
    G = impulse(m)
    after = time.process_time()
    planes,s = identify(G,m.head[:,-1])
    stop = time.process_time()
    with (folder/(size+"-marks.npy")).open("xb") as f:
        np.save(f,G,allow_pickle=False)
    with (folder/(size+"-singular.npy")).open("xb") as f:
        np.save(f,s,allow_pickle=False)
    report = {}
    for r,w in planes.items():
        path = folder/f"{size}-{r}.npz"
        with path.open("xb") as f:
            np.savez(f,**w)
        with np.load(path,allow_pickle=False) as data:
            check(all(np.array_equal(data[k],v) for k,v in w.items()),"weight replay")
        report[r] = dict(sha256={k:digest(x) for k,x in w.items()},scalars=sum(x.size for x in w.values()))
    result = dict(size=size,source=PINS[size],impulse=digest(G),singular=digest(s),orders=report)
    return result,dict(impulse_seconds=after-start,era_seconds=stop-after)


def run(folder):
    folder.mkdir(mode=0o700,exist_ok=False)
    records,elapsed = [],{}
    for size in PINS:
        row,elapsed[size] = generate(size,folder)
        records.append(row)
        print(size,elapsed[size],file=sys.stderr,flush=True)
    (folder/"build_times.json").write_text(json.dumps(elapsed,indent=2))
    body = json.dumps(records,indent=2,sort_keys=True,allow_nan=False)+"\n"
    (folder/"weights.json").write_text(body)
    return body


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    print(run(parser.parse_args().folder),end="")
