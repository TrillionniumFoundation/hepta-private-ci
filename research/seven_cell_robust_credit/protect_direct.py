"""Finite-anchor edits on original pre-head states. This never writes to a live model."""
import json
from pathlib import Path
import sys
import numpy as np

from direct_arrays import PINS, check, sha

SHIFT = 1 / 32


def free_direction(h, y):
    a = np.column_stack((h.astype(float),np.ones(len(h))))
    key = np.r_[y.astype(float),1.]
    _,s,v = np.linalg.svd(a,full_matrices=False)
    basis = v[s>max(1.,s[0])*np.finfo(float).eps*max(a.shape)]
    perp = key-(key @ basis.T) @ basis
    denominator = float(perp @ key)
    if denominator<=1e-10:
        return None
    return SHIFT*perp/denominator, len(basis), denominator


def write_patch(weight,bias,step):
    w,b = weight.copy(),bias.copy()
    w[0] = weight[0].astype(float)+step[:-1]
    b[0] = float(bias[0])+step[-1]
    return w,b


def summary(v):
    return dict(max_abs=float(abs(v).max()),median_abs=float(np.median(abs(v))),
                size=int(v.size),above=int((abs(v)>2e-5).sum()))


def measure(a,w,b,u,c):
    op = lambda h,m,r: h @ m.T + r
    check(np.array_equal(w[1:],u[1:]) and np.array_equal(b[1:],c[1:]))
    stats = {}
    for mode in ("cpu","sequential","parallel","streamed","future","history"):
        h = a[mode+".hidden"]
        y = op(h,w,b)
        check(np.max(abs(y-a[mode+".head.ACT"]))<=2e-5)
        dy = op(h,u,c)-y
        check(not np.any(dy[...,1:]))
        shift = dy[...,0]
        if mode in ("cpu","sequential","parallel","streamed"):
            ref,move = shift.ravel()[:-1],float(shift.ravel()[-1])
            stats[mode] = dict(summary(ref),target=move,qualified=bool(
                abs(move-SHIFT)<=2e-4 and np.max(abs(ref))<=2e-5))
        else:
            # Only use the post-perturbation portion, excluding unchanged prefixes.
            stats[mode] = summary(shift[:,3:])
    d = np.r_[u[0].astype(float)-w[0],float(c[0])-float(b[0])]
    stats["norm"] = float(np.linalg.norm(d))
    stats["radius_for_increment_2e_minus_5"] = 2e-5/stats["norm"]
    return stats


def case(folder,scale,path,output):
    data = (folder/(scale+"_cuda.json")).read_bytes()
    check(sha(data)==PINS[scale])
    meta = json.loads(data)
    check(sha(path.read_bytes())==meta["raw_outputs"]["sha256"])
    head = path.with_name("head_edit.npz")
    check(sha(head.read_bytes())==meta["head_patch"]["arrays_sha256"])
    with np.load(path,allow_pickle=False) as arrays:
        a = {n:arrays[n] for n in arrays.files if n.endswith(".hidden") or n.endswith(".head.ACT")}
    with np.load(head,allow_pickle=False) as patch:
        w,b = patch["old_weight"],patch["old_bias"]
        parent_w,parent_b = patch["weight"],patch["bias"]
    h = a["cpu.hidden"].reshape(24,-1)
    check(w.shape==(4,h.shape[1]) and b.shape==(4,))
    two = measure(a,w,b,parent_w,parent_b)
    check(free_direction(h,h[-1]) is None)
    step,r,den = free_direction(h[:-1],h[-1])
    child_w,child_b = write_patch(w,b,step)
    expanded = measure(a,w,b,child_w,child_b)
    check(all(expanded[k]["qualified"] for k in ("cpu","sequential","parallel","streamed")))
    raw = child_w[0].astype("<f4").tobytes()+child_b[:1].astype("<f4").tobytes()
    file = output / (scale+".row")
    with file.open("xb") as stream:
        stream.write(raw)
    saved = np.frombuffer(file.read_bytes(),dtype="<f4")
    q,p = w.copy(),b.copy()
    q[0],p[0] = saved[:-1],saved[-1]
    check(np.array_equal(q,child_w) and np.array_equal(p,child_b))
    check(measure(a,w,b,q,p)==expanded)
    return dict(two=two,all_others=expanded,rank=r,denominator=den,bytes=len(raw),
                row_sha256=sha(raw),parent_manifest=meta["head_patch"]["parent_manifest_sha256"],
                conflicting_edit="rejected")


if __name__=="__main__":
    _,folder,output,*archives=sys.argv
    dest=Path(output)
    dest.mkdir()
    results={k:case(Path(folder),k,Path(path),dest) for k,path in zip(PINS,archives,strict=True)}
    print(json.dumps(results,sort_keys=True,separators=(",",":"),allow_nan=False))
