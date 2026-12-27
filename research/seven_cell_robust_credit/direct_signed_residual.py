"""A lower bound using three real feature vectors, and a one-sided residual.

The residual is a separate readout. It is never installed as a linear patch.
"""
from fractions import Fraction as F
from math import isqrt
import json
from pathlib import Path
import sys

import numpy as np

from direct_arrays import PINS, check, sha
from protect_direct import SHIFT, summary


def norm_bounds(x, y, zero, d):
    # For any affine response f=h@w+b, the offset cancels in f(x)+f(y)-2f(z).
    # All original feature coordinates are recorded binary32 values.
    r2 = sum((F(float(a))+F(float(b))-2*F(float(c)))**2
             for a,b,c in zip(x,y,zero,strict=True))
    separation = F(1,32)-F(1,5000)-3*F(1,50000)
    needed2 = separation**2/r2
    present2 = sum(F(float(v))**2 for v in d)
    check(needed2 > present2)
    return dict(affine_weight_norm_lower_nano=isqrt(int(needed2*10**18)),
                residual_norm_upper_nano=isqrt(int(present2*10**18))+1,
                factor_floor=isqrt(int(needed2/present2)))


def gate(features, delta):
    # All arithmetic in this residual is explicit. The existing head is separate.
    benefit = features.astype(np.float64) @ delta[:-1] + delta[-1]
    return np.clip(benefit,0.,SHIFT).astype("<f4")


def inspect(folder, edits, case, scale, archive):
    row = (edits/(scale+".row")).read_bytes()
    record = case[scale]
    check(sha(row)==record["row_sha256"])
    header = (folder/(scale+"_cuda.json")).read_bytes()
    check(sha(header)==PINS[scale])
    report = json.loads(header)
    check(sha(archive.read_bytes())==report["raw_outputs"]["sha256"])
    original = archive.with_name("head_edit.npz")
    check(sha(original.read_bytes())==report["head_patch"]["arrays_sha256"])
    with np.load(original,allow_pickle=False) as saved:
        p = np.r_[saved["old_weight"][0],saved["old_bias"][0]].astype(float)
    d = np.frombuffer(row,dtype="<f4").astype(float)-p
    with np.load(archive,allow_pickle=False) as files:
        a = {n:files[n] for n in files.files if n.endswith("hidden") or n.endswith("head.ACT")}
    x = a["sequential.hidden"]
    y = a["future.hidden"]
    result = norm_bounds(x[3,5],y[3,5],x[0,0],d)
    twin = float(y[3,5].astype(float) @ d[:-1]+d[-1])
    check(abs(twin+SHIFT)<2e-4)
    result["twin_linear"] = twin
    entries = {}
    for name in ("sequential","parallel","streamed","cpu","cold","rollback","history","future"):
        features = a[name+".hidden"]
        parent = a[name+".head.ACT"]
        increment = gate(features,d)
        check(np.isfinite(increment).all() and np.min(increment)>=0 and np.max(increment)<=SHIFT)
        candidate = parent.copy()
        candidate[...,0] += increment
        change = candidate[...,0]-parent[...,0]
        check(np.array_equal(candidate[...,1:],parent[...,1:]))
        if name in ("history","future"):
            values = summary(change[:,3:])
        else:
            values = summary(change.ravel()[:-1])
            values.update(target=float(change[3,5]))
            check(abs(values["target"]-SHIFT)<=2e-4)
        check(values["above"]==0)
        entries[name] = values
    result["gated"] = entries
    return result


if __name__=="__main__":
    _,folder,edits,report,*archives=sys.argv
    counts=json.loads(Path(report).read_bytes())
    print(json.dumps({n:inspect(Path(folder),Path(edits),counts,n,Path(p))
                      for n,p in zip(PINS,archives,strict=True)},
                     sort_keys=True,separators=(",",":"),allow_nan=False))
