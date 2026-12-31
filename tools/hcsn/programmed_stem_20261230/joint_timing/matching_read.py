"""Evaluate every code using projected physical parameters and finite masks."""
from pathlib import Path
import sys,json
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from timing import *
from matching import original
from dense import ARMS

def project(A,obj,W,tests,data):
    import numpy as np
    _,bits,Q,_,_=obj
    L,d,_=bits.shape
    ids=BLOCK*d+np.arange(d)
    x=A.pairs(ids,d)
    src=x[:d:128]@Q[:,:32].astype("<f4").T
    ask=x[d:d+128]@Q[:,:32].astype("<f4").T
    read=Q[:,32:].T.astype("<f4")*4096
    base=ask@read.T
    def norm(z):return z/np.sqrt((z*z).mean(1,keepdims=True)+1.e-6)
    def transform(z,k):return z@W[k+".weight"].T+W[k+".bias"]
    def prep(z):
        z=norm(z)
        return transform(z,"drive"),.05+.95*A.logistic(transform(z,"time"))
    B=H=np.full((20,d),.5,dtype="<f4")
    B,H=A.step(*prep(src),B,H)
    drv,dt=prep(ask)
    mask=A.logistic(transform(norm(ask),"gate"))
    kernel=(read.astype("f8")@W["out.weight"].astype("f8"))/np.sqrt(L)
    for mode,times in tests.items():
        for timing in times:
            z=np.empty((20,128,28),dtype="<f4")
            for j in range(0,128,8):
                g=slice(j,j+8)
                obs=ids.reshape(20,128)[:,g]
                t=elapsed(mode,durations(dt[None,g],timing,obs))
                h,a=A.step(drv[None,g],t,B[:,None,:],H[:,None,:])
                h=output(mode,data,t,h,a)
                z[:,g]=((6*(h-.375))*mask[None,g])@kernel.T+base[None,g]
            yield mode+"_"+timing,z.reshape(d,28)

def run(work):
    import numpy as np
    obj,registry,K,A=init(work)
    T=table()
    base=original(work,obj,registry,K)
    target=obj[1][BLOCK]
    P=2*target.astype("f8").reshape(20,128,28)-1
    slot=choose(P)
    ref=None
    edits={}
    out={}
    for kind,tests in ARMS.items():
        W=weights(base,obj,K,slot,kind)
        edits[kind]=describe(base,W)
        for key,z in project(A,obj,W,tests,T):
            if ref is None:
                need(key=="base_nominal")
                ref=z
            out[key]=stats(z,target,ref)
        del W
    require_reject=False
    try:sample(T[0],np.array([8.0001]))
    except ValueError as ex:require_reject=str(ex)=="outside table"
    need(require_reject)
    # Optimistic minimax over positive scalar rescaling of correctly signed logits.
    passing=[out[k] for k in ("guard_nominal","guard_2")]
    hi=max(r["max_abs"] for r in passing)
    lo=min(r["min_signed"] for r in passing)
    control=dict(guard_peak=hi,guard_minimum=lo,scale=2/(hi+lo),error=(hi-lo)/(hi+lo),
                 cannot_repair_8=out["guard_8"]["errors"]>0)
    return dict(n=target.size,prior=sha(target),edits=edits,table=sha(T[0]),offset=sha(T[1]),
                full_network=False,scaling_diagnostic=control,table_refuses_outside=require_reject,
                reference_cache_is_identity=True,arms=out)

if __name__=="__main__":print(json.dumps(run(Path(sys.argv[1]).resolve()),indent=2,sort_keys=True,allow_nan=False))
