"""Constrained Q24 edit using anchors only. No validation or holdout data enters."""
import json
from pathlib import Path
import sys
import tempfile
import numpy as np
from .kernels import Native, F, Q, N, need, sha
from ..hxpanel_20261229.policy import module

PIN="8dc8cb5c5488c133e44345cdc64149643386800122e9b9377d5cf101428a5675"
MEM="e976e759765940cd8b17fc862a07604adf380b96c06a233eac315334e29bee5b"
PLAN="ea0ebfa189546278665b0f4633757a9ce1feb5dc"
PUB=Path(__file__).resolve().parents[3]/"research/hcsn_theta_q24_20261229"


def inputs(main):
    d=main/"tools/hcsn"
    src=d/"theta_memory_20261229/memory.py"
    need(sha(src.read_bytes())==MEM,"memory")
    m=module("locked_boundary",src).from_tolerance(1e-6)
    blob=(d/"theta_edit_selection_20261229/SELECTION.lock.json").read_bytes()
    need(sha(blob)==PIN,"selection")
    data=json.loads(blob)
    need(data["selected_id"]=="ridge_1e-8" and m.size==N,"candidate")
    u=np.asarray(data["selected_candidate"],dtype="<f8")
    need(u.shape==(N,) and np.isfinite(u).all() and max(abs(u))<=1,"candidate bounds")
    return m,u


def bits(x):
    need(np.isfinite(x).all() and x.min()>=0 and x.max()<=1,"exponential feature")
    return np.ascontiguousarray(np.rint(x*F),dtype="<u8")


def pair(base,mat,target):
    # For each support i,j, the mass constraint leaves one free integer.
    gap=Q-int(base.sum())
    i,j=np.triu_indices(N,1)
    k=mat[1]
    good=abs(k[i]-k[j])>=1e-12
    i,j=i[good],j[good]
    goal=(target[1]-float(mat[1]@base/Q))*Q
    solve=(goal-gap*k[j])/(k[i]-k[j])
    ok=np.abs(solve)<=Q+1
    i,j,solve=i[ok],j[ok],solve[ok]
    q=bits(mat).astype("<i8")
    init=q@base
    for a in [np.floor(solve).astype("<i8"),np.ceil(solve).astype("<i8")]:
        b=gap-a
        f=(base[i]+a>=0)&(base[j]+b>=0)
        ids=np.flatnonzero(f)
        err=(init[1]+q[1,i[ids]]*a[ids]+q[1,j[ids]]*b[ids])/(Q*F)-target[1]
        for idx in ids[np.abs(err)<=1e-10]:
            out=base.copy()
            out[i[idx]]+=a[idx]
            out[j[idx]]+=b[idx]
            yield out


def gate(v,prior,x,target):
    ordinary=x@(v/Q)
    integer=bits(x)@v.astype("<u8")/(Q*F)
    d=np.stack([ordinary,integer])-target
    if (np.any(v<0) or int(v.sum())!=Q or np.linalg.norm(v/Q-prior)>10 or
        np.max(abs(d))>1e-10 or max(np.linalg.norm(d,axis=1))>1e-10*max(1,np.linalg.norm(target))):
        return None
    return float(np.max(abs(d)))


def search(u,prior,x):
    init=np.rint(u*Q).astype("<i8")
    need(init.min()>=0,"nearest signed value")
    target=x@prior
    def order(v):
        changed=np.flatnonzero(v!=init)
        return (int(abs(v-init).sum()),gate(v,prior,x,target),tuple(changed),tuple(v[changed]))
    def best(vals):
        return min((v for v in vals if gate(v,prior,x,target) is not None),key=order,default=None)
    v=best(pair(init,x,target))
    if v is not None:
        return init,v,1
    # Feasible starting pairs that restore the mass by editing one coordinate,
    # followed by one mass-preserving transfer between two other coordinates.
    def extra():
        for n in range(N):
            b=init.copy()
            b[n]+=Q-int(b.sum())
            if b[n]>=0:
                yield from pair(b,x,target)
    v=best(extra())
    need(v is not None,"no feasible repair")
    return init,v,2


def lock(main):
    m,u=inputs(main)
    x=m.features(np.array([0.,.2]))
    target=x@m.weights
    a,b,passes=search(u,m.weights,x)
    with tempfile.TemporaryDirectory() as temp:
        h=Native(temp)
        v=h.repair(a,b-a)
        got=h.run(v,bits(x))[:,0]/(Q*F)
    need(gate(b,m.weights,x,target) is not None,"anchor")
    need(np.array_equal(got,bits(x)@v/(Q*F)),"anchors parity")
    changes=np.flatnonzero(a!=b)
    source={k:sha(Path(__file__).with_name(k).read_bytes()) for k in
            ["lock.py","theta.hepta","kernels.py","evaluate.py"]}
    return dict(plan=PLAN,selection=PIN,source=source,built=h.report,passes=passes,
        target=target.tolist(),weights=v.tolist(),q24_le_u64=sha(v.tobytes()),
        corrections=[[int(i),int(a[i]),int(b[i])] for i in changes],
        units=int(abs(a-b).sum()),physical_norm=float(np.linalg.norm(b/Q-m.weights)),
        drift_f64=(x@u-target).tolist(),drift_f32=(x@u.astype("<f4")-target).tolist(),
        drift_nearest=(x@(a/Q)-target).tolist(),drift_balanced=(x@(v/Q)-target).tolist(),
        drift_integer=(got-target).tolist(),l1=float(np.linalg.norm(v/Q-u,ord=1)),
        ideal_feature_bound=float(np.linalg.norm(v/Q-u,ord=1)+.5/F))


if __name__=="__main__":
    print(json.dumps(lock(Path(sys.argv[1]).resolve()),indent=2,allow_nan=False))
