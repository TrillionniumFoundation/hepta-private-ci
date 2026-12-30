"""Reconstitute exact local 0.1B patches from named raw sources. No network, no model training."""
from pathlib import Path
import json
import argparse
from hashlib import sha256
import numpy as np
from . import sparse_field as f,sparse_office as c,alias_ceiling as a,verify_sparse
from .scale_replay import require


def export(root,archive,census,out):
    require(archive.is_file() and census.is_file() and not out.exists(),"raw sources or output")
    ref=json.loads((f.af.HERE/"sparse_results.json").read_bytes())
    verify_sparse.verify(ref)
    raw=census.read_bytes()
    require(sha256(raw).hexdigest()==ref["source"]["reference_sha256"],"county evidence")
    graphs=(a.data(archive)[0],c.county(raw)[0])
    model=f.Coupled(root)
    require(model.zero==ref["empty"],"template")
    blocks={}
    for i,target in enumerate(graphs):
        s,d=f.sites(i)
        u=ref["editions"][i]["update"]
        # Rebuild the OUT coordinates; the returned slices are copied from the physical model.
        q=f.adj([(int(x),int(y)) for x,y in zip(*np.nonzero(np.triu(target)))])
        z=model.bank(i)
        z[:]=q.T*np.float32(ref["edge_weight"])
        require(sha256(z.copy()).hexdigest()==u["block_sha256"] and model.digest()==u["full_sha256"],"edit")
        blocks[f.DOMAINS[i]]=z.copy()
    # Check standalone import from the sparse coordinate deltas, without rescoring the source.
    for i in range(2):
        model.bank(i)[:]=0
    require(model.digest()==model.zero,"empty")
    coords=[]
    for i,key in enumerate(f.DOMAINS):
        s,d=f.sites(i)
        full=model.w[f.OUT]
        block=blocks[key]
        for x,y in zip(*np.nonzero(block)):
            coords.append((d.start%full.shape[0]+x,s.start+y,block[x,y]))
    payload=np.array(coords,dtype=[("row","<u2"),("col","<u2"),("value","<f4")])
    def replay(p):
        require(p.dtype==payload.dtype and p.shape==(1332,),"payload shape")
        full[p["row"],p["col"]]=p["value"]
        require(model.digest()==ref["editions"][-1]["update"]["full_sha256"],"import")
    replay(payload)
    with out.open("xb") as dest:
        np.save(dest,payload,allow_pickle=False)
    for i in range(2):
        model.bank(i)[:]=0
    replay(np.load(out,allow_pickle=False))
    return dict(payload_sha256=sha256(payload).hexdigest(),coefficients=len(payload),
         array_bytes=payload.nbytes,npy_bytes=out.stat().st_size,template=model.zero,tensor=f.OUT,
         file_sha256=sha256(out.read_bytes()).hexdigest(),full_sha256=model.digest())


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for key in ("root","archive","census","out"):
        p.add_argument(key,type=Path)
    print(json.dumps(export(**vars(p.parse_args())),sort_keys=True,indent=2))
