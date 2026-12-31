"""Label-free synthetic interface tests. No formal tape is read."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from reset_scope import np,check,build,contract,S,START,save,arrays_sha
from series_bridge import batch
from online import local,ROUND
from reset_check import compare_all,primary
from reset_gate import forward,step,vote,areas
import hashlib


def fake(fn,lm,m,h):
    # Build a short-panel equivalent without lifting the locked 2048-stream ABI.
    n,t,_ = lm.shape
    history = np.empty((t+1,n,16),"<u4")
    history[0] = START
    cert = np.zeros((t+1,n),"<i8")
    means = np.empty((t,n))
    sha = hashlib.sha256()
    for j in range(t):
        x = np.exp(lm[:,j]-lm[:,j].max(1,keepdims=True))
        u = history[j]
        means[j] = step(u,np.full(n,.1),np.zeros(n),x,m[:,j])["series"]
        tr = batch(fn,u,np.rint(x*S).astype("<u4"))
        sha.update(tr.tobytes())
        history[j+1] = tr[:,:16]
        cert[j+1] = contract(cert[j],u,x)+local(u,x,history[j+1])+ROUND
    raw = vote(means,h.T)
    return dict(history=history,cert=cert,means=means,trace=sha.hexdigest(),sealed=arrays_sha(raw),
                recovery=np.ones_like(raw),raw=raw,result=raw,replay_cost=0)


def exercise(fn):
    rng = np.random.default_rng(2026123107)
    lm = -rng.uniform(0,35,(64,256,16))
    lm[:16,:,0] = 0
    lm[8:16,:,1] = -rng.uniform(.01,.5,(8,256))
    m = rng.uniform(-1,1,lm.shape)
    h = rng.uniform(-1,1,lm.shape[:2])
    # Exact boundary and near-boundary cases force both sides of the interval.
    m[:8] = .125
    # Synthetic fault injection. The evidence gate is independent of the head
    # scores. Center two differing combined scores around +1/8 by the same
    # affine transform on every head, then test the second-stage protection.
    prototype = fake(fn,lm,m,h)
    first,_ = forward(lm,m,h,prototype)
    reference = primary(lm,m,h)
    eligible = first["use"]&reference["use"]&(np.abs(first["joint"]-reference["joint"])>1.e-12)
    eligible[:,:8] = False
    offset = .125-.125*(first["joint"]+reference["joint"])
    mask = eligible.T
    m[mask] = .25*m[mask]+offset.T[mask,None]
    h[mask] = -1.
    check((abs(m)<=1).all())
    base = fake(fn,lm,m,h)
    run,seal = forward(lm,m,h,base)
    report = compare_all(lm,m,h,base,run,seal)
    flags = report["flags"]
    check(flags["selected_uncertain"]["count"]>=flags["selected_changed"]["count"]==int(mask.sum())>0)
    check(not any(v["count"] for k,v in flags.items()
                  if k.endswith("_violation") or k=="protected_changed"))
    check(not report["original"]["tv_violation"]["count"])
    return dict(steps=lm.shape[0]*lm.shape[1],injected=int(mask.sum()),unprotected=flags["selected_changed"]["count"],
                uncertain=flags["selected_uncertain"]["count"],protected=flags["protected_changed"]["count"],
                selected_digest=report["signed_selected"],seal=seal)


if __name__=="__main__":
    with build() as (fn,receipt):
        data = dict(build=receipt,interface_only=True,control=exercise(fn))
        save("CONTROL.json",data)
        print(data)
