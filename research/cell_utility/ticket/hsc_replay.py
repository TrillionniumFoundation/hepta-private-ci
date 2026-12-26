"""Run the two selected vocabulary banks through the pinned HSC1 binary counter."""
from pathlib import Path
from hashlib import sha256
import json
import struct
import sys
import tempfile
import numpy as np
from scipy import sparse
from threadpoolctl import threadpool_limits
from . import selection as sl
from . import entry as en
from .native import load
from .recurrent import measured,need,history,HERE,digest


def api(path):
    hgm = load(path)
    for name,k in (("hsc.py","4aaf89e6ffeb7ba0b860c61e52781e99522f0ef4227701efa4978863f08af28d"),
                   ("hsc.hepta","fff7a3798c9a0c949aea1ba7dddbb4aca840d3276f4124b0974318c05431ba04"),
                   ("hsc.json","038e1147dbe7db65e9601c274449f82a1f89a1d4828bb54445d26308df91b12e")):
        need(sha256((path/name).read_bytes()).hexdigest()==k)
    import hsc
    need(Path(hsc.__file__).resolve().parent==path.resolve() and hsc.hgm is hgm)
    return hsc


def encode(z,y):
    n,d = z.shape
    need(d==655 and 0<n<=16384 and n==len(y) and z.has_canonical_format)
    counts = np.diff(z.indptr)
    need(counts.min()>=1 and counts.max()<=d and np.all(z.data==1))
    need(np.all(z.indices[z.indptr[1:]-1]==654))
    need(np.issubdtype(y.dtype,np.integer) and np.all((y>=0)&(y<10)))
    h = z.indptr[:-1]+2*np.arange(n)
    a = np.empty(z.nnz+2*n,dtype="<u2")
    row = np.ones(len(a),dtype=bool)
    row[h] = row[h+1] = False
    a[h] = counts
    a[h+1] = y
    a[row] = z.indices
    return struct.pack("<4sI",b"HSC1",n)+a.tobytes()


def decode(buf,n):
    v = np.frombuffer(buf,dtype="<u2")
    need(len(v)==221390 and v.max()<=n)
    g = np.empty((655,655),dtype=np.float64)
    i,j = np.triu_indices(655)
    g[i,j] = g[j,i] = v[:len(i)]
    c = v[len(i):].astype(np.float64).reshape(655,10)
    need(g[-1,-1]==n and np.array_equal(g[:,654],np.diag(g)))
    need(np.array_equal(c.sum(axis=1),np.diag(g)))
    return sparse.csr_matrix(g),c


def inputs(blocks,wide,cols):
    docs = {}
    for i in range(8,14):
        x,y,o = blocks[i][0]
        p,s = history(y,o)
        meta = sl.structure(x,p,sl.steps(o))
        for k,keys in enumerate(cols):
            use = s==k
            z = sparse.hstack([wide[i][use][:,keys],meta[use]],format="csr")
            z.sort_indices()
            docs[f"{i}_{k}"] = z,y[use]
    return docs


def baseline(z,y):
    return (z.T@z).tocsr(),z.T@np.eye(10)[y]


def one(root,path,repo,hepta,binary):
    hsc = api(path)
    meta = json.loads((path/"hsc.json").read_bytes())["meta"]
    lock = json.loads((HERE/"selection_lock.json").read_bytes())
    def load_all():
        _,blocks = en.open_data(root,False)
        wide = {i:en.input_text(root,i) for i in range(8,14)}
        return blocks,wide
    (blocks,wide),load_cost = measured(load_all)
    (_,_,order),first = measured(lambda:sl.screen(blocks,wide))
    cols = [sl.selected(a,128) for a in order]
    bank,prep = measured(lambda:inputs(blocks,wide,cols))
    def frames():
        return [(k,encode(*pair),hsc.SIZE) for k,pair in bank.items()]
    payload,serialize = measured(frames)
    direct,cost = measured(lambda:{k:baseline(z,y) for k,(z,y) in bank.items()})
    with tempfile.TemporaryDirectory() as folder:
        (lib,m),build = measured(lambda:hsc.build(repo,hepta,binary,Path(folder)))
        need(meta==m)
        (results,worker),travel = measured(lambda:hsc.hgm.worker(lib,m,payload))
    report,wall = {},{}
    raw = {}
    for (key,x,n),(status,body,call) in zip(payload,results,strict=True):
        z,y = bank[key]
        need(status==0 and len(body)==n)
        raw[key] = body
        report[key] = dict(rows=len(y),nonzero=z.nnz,bytes=len(x),sha256=sha256(body).hexdigest())
        wall[key] = call
    value,unpack = measured(lambda:{k:decode(v,len(bank[k][1])) for k,v in raw.items()})
    for k,(g,c) in value.items():
        need((g-direct[k][0]).nnz==0 and np.array_equal(c,direct[k][1]))
    contributions = [[value[f"{i}_{k}"] for k in (0,1)] for i in range(8,14)]
    (weights,err),solve = measured(lambda:sl.build(contributions))
    got = dict(digest=digest((*cols,*weights)),error=err)
    need(got==lock["models"]["128"])
    data = dict(cases=report,model=got,artifact=m["build"]["artifact_sha256"])
    time = dict(load=load_cost,first=first,prep=prep,serialize=serialize,reference=cost,
                build=build,worker_wall=worker,round_trip=travel,calls_wall=wall,decode=unpack,solve=solve)
    return data,time


if __name__=="__main__":
    with threadpool_limits(limits=1):
        r,t = one(*map(Path,sys.argv[1:6]))
    Path(sys.argv[6]).write_text(json.dumps(t,indent=2,sort_keys=True)+"\n")
    print(json.dumps(r,indent=2,sort_keys=True))
