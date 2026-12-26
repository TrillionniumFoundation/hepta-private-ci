"""Recover only digest-bound aggregate input matrices in memory on the authorized host."""
from fractions import Fraction as F
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
import tarfile
import zipfile

import numpy as np

from registered_replay import ARCHIVE,pin,verify
from registered_native import snapshots

MATRIX = {"bytes":1799753,"sha256":"fa15d5c26bcc6cfa2c747e220eb20be58637cdfc2c58b9b5e0bcbf7ff8e4ebcc"}
RECEIPT = {"bytes":14121,"sha256":"fac7fb5eaf3b58eba6925cb78889b47987e0a0020609c6acaf9510cc9b60b95a"}
SIZES = dict(safety=5740,old_occupancy=221,wait=2,read=2,terminal=2,repair=0)
TARGETS = ("wait","read","terminal","repair")


def material(archive,items):
    with archive.open("rb") as stream:
        data = stream.read(5479751)
    verify(pin(data)==dict(bytes=5479750,sha256=ARCHIVE),"archive")
    need = {v["sha256"]:name for name,v in items.items()}
    verify(len(need)==len(items),"distinct")
    found = {}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        manifest = json.loads(z.read("MANIFEST.json"))
        for key,identity in items.items():
            verify(manifest["objects"][identity["sha256"]]==identity,"archive identity")
            entries = [m for path,m in manifest["files"].items() if Path(path).name==key]
            verify(any(all(x[k]==v for k,v in identity.items()) for x in entries),"named entry")
        with tarfile.open(mode="r|xz",fileobj=io.BytesIO(z.read("objects.tar.xz"))) as t:
            for u in t:
                if not u.isfile() or u.size not in {x["bytes"] for x in items.values()}:
                    continue
                raw = t.extractfile(u).read(u.size+1)
                name = need.get(sha256(raw).hexdigest())
                if name is not None:
                    verify(name not in found and items[name]==pin(raw),"content")
                    found[name] = raw
    verify(found.keys()==items.keys(),"objects")
    return found


def problem(archive):
    inputs = material(archive,{"COMPILED.json":RECEIPT,"MARGIN_PROBLEMS.private.npz":MATRIX})
    receipt = json.loads(inputs["COMPILED.json"])
    verify(receipt["matrix"]==MATRIX,"matrix binding")
    with np.load(io.BytesIO(inputs["MARGIN_PROBLEMS.private.npz"]),allow_pickle=False) as data:
        verify(set(data.files)=={q+"_"+k for k in SIZES for q in ("A","b")},"members")
        pairs = {k:(data["A_"+k],data["b_"+k]) for k in SIZES}
    for k,(a,b) in pairs.items():
        verify(a.shape==(SIZES[k],147) and b.shape==(SIZES[k],),"dimensions "+k)
        verify(a.dtype==b.dtype==np.dtype("<f8") and np.isfinite(a).all() and np.isfinite(b).all(),"words")
        if k in TARGETS:
            meta = receipt["anchors"][k]
            verify(meta["available"]==bool(len(b)),"anchor")
            expected = [float(F(y)) for y in meta.get("compiled_anchor_rhs_exact_before_F64",[])]
            verify(b.tolist()==expected,"rhs")
        else:
            verify((b<=0).all(),"baseline")
    return pairs


def weights(source,archive):
    _,pair = snapshots(source,archive)
    def slice_rows(v):
        w = np.frombuffer(v.network,dtype="<f8")
        return np.column_stack((w[4128:4272].reshape(3,48),w[4320:4323])).ravel()
    return tuple(slice_rows(pair[k]) for k in sorted(pair))


def features(A):
    """Undo signs on the nonzero comparison blocks. Verify every reconstruction."""
    rows = A.reshape(-1,3,49)
    tags = rows[:,:,-1]
    verify(((tags==0)|(tags==1)|(tags==-1)).all(),"bias")
    verify((np.abs(tags.sum(axis=1))<=1).all() and (np.count_nonzero(tags,axis=1)<=2).all(),"type")
    nonzero = np.any(tags!=0,axis=1)
    parts = rows[np.arange(len(rows)),np.argmax(np.abs(tags),axis=1)]
    normed = parts * parts[:,48:49]
    verify(np.array_equal(rows,tags[:,:,None]*normed[:,None,:]),"blocks")
    return normed[nonzero],tags
