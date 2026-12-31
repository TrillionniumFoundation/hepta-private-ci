"""Frozen time transforms, direct finite table, and existing-width W34 rewrite."""
from pathlib import Path
import sys,hashlib,math
D=Path(__file__).resolve().parent
E=D.parent
sys.path[:0]=[str(E/"joint_intercept"),str(E/"joint_transport"),str(E)]
from patch import init as previous,need,sha,choose,describe,BLOCK
from stabilize import revised
from trial import addresses
from coordinates import responses

def init(work):
    for f in (D/"DEP.sha256",E/"joint_intercept/REVIEW.sha256"):
        for line in f.read_text().splitlines():
            pin,name=line.split()
            need(sha((f.parent/name).read_bytes())==pin,name)
    return previous(work)

def theta(t):
    import numpy as np
    return t/512-(511/32768)*np.expm1(-64*t)

def elapsed(mode,dt):
    if mode=="slow":return dt/256
    if mode in ("spectrum","clock_only"):return theta(dt)
    return dt

def durations(d,timing,ids):
    import numpy as np
    if timing=="nominal":return d
    if timing=="mixed":return (((ids*73+19)%257)/32).astype("<f4")[...,None]
    return np.full((1,),float(timing),dtype="<f4")

def coefficients(t):
    import numpy as np
    hit=(.625+.5*.825)*math.exp(-1.65)
    lam=.5+hit
    dt=np.asarray(t,dtype="f8")-.35
    b=np.exp(.75*dt)
    a=(3*hit/16)*b*np.expm1((lam-.75)*dt)/(.75-lam)
    return b,a

def table():
    import numpy as np
    from stem import advance
    b,a=advance(np.zeros(1),.5,.5,1.e3)
    weights=np.column_stack(coefficients(np.arange(1025)/128)).astype("<f4")
    constants=np.array([b.item(),a.item()],dtype="<f8")
    return weights,constants

def sample(T,t):
    import numpy as np
    pos=np.asarray(t,dtype="f8")*128
    need(np.isfinite(pos).all() and pos.min()>=0 and pos.max()<=1024,"outside table")
    idx=np.minimum(pos.astype("i8"),1023)
    f=pos-idx
    return tuple((1-f)*col[idx]+f*col[idx+1] for col in T.T)

def output(mode,data,t,b,a):
    # The first state has gone. Only the two final scalars and a time are consumed.
    import numpy as np
    if mode not in ("table","exact","q16","offset","clamp"):return b
    T,(p,q)=data
    if mode=="q16":
        b=np.rint(b*65536)/65536;a=np.rint(a*65536)/65536
    if mode=="offset":t=np.minimum(8.,t+.125)
    if mode=="clamp":t=np.clip(t,0.,8.)
    v,k=coefficients(t) if mode=="exact" else sample(T,t)
    return (p+v*(b.astype("f8")-p)+k*(a.astype("f8")-q)).astype("<f4")

def weights(block,obj,K,slot,kind):
    import numpy as np
    if kind=="parent":return block
    if kind in ("guard","scaled"):
        dst=revised(block,obj,"guard",slot)
        if kind=="scaled":dst["out.weight"]=dst["out.weight"]/np.float32(128)
        return dst
    need(kind=="anchor")
    from joint_scale.geometry import Layout
    from recode import write
    dst=dict(block)
    _,data,Q,_,c=obj
    amp,alpha,beta,scale,tb,gb=c
    U=responses(Layout("10"),1/64)
    P=2*data[BLOCK].astype("f8").reshape(20,-1)-1
    # Static coordinate change at the chosen anchor, not regression.
    fixed=np.linalg.inv(U)@P
    g=K.Portable()(K.gate(BLOCK,2560,alpha,3*beta),Q[:,:32].T).astype("<f4")
    dst["gate.weight"]=np.tile(g,(20,1))
    dst["gate.bias"]=np.full(2560,gb-14*np.log(128),dtype="<f4")
    dst["out.weight"]=write(block["out.weight"],Q,scale,fixed)[0]
    return dst

def stats(scores,target,ref):
    import numpy as np
    need(np.isfinite(scores).all(),"nonfinite score")
    bits=scores>0
    margin=scores.astype("f8")*(2*target.astype("f8")-1)
    diff=abs(scores.astype("f8")-ref)
    return dict(count=target.size,errors=int((bits!=target).sum()),
                max_abs=float(abs(scores).max()),min_signed=float(margin.min()),
                max_error_to_unit=float(abs(margin-1).max()),
                max_reference_shift=float(diff.max()),rms_reference_shift=float(np.mean(diff*diff)**.5),
                amplitude=bool(margin.min()>=.9 and margin.max()<=1.1),
                continuous_005=bool(diff.max()<=.005),
                score_digest=sha(np.ascontiguousarray(scores,dtype="<f4")))
