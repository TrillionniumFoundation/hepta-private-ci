"""All edits are assignments to existing F32 parameters. No change to inference graph."""
from pathlib import Path
import sys,hashlib
D=Path(__file__).resolve().parent
E=D.parent
BLOCK=34
BIAS=3/1024
GAIN=512
GLOBAL=1/256

def sha(raw):return hashlib.sha256(raw).hexdigest()
def need(v,m="invariant"):
    if not v:raise ValueError(m)

def init(work):
    for k in [D/"DEPENDENCIES.sha256",E/"joint_transport/REVIEW.sha256"]:
        for row in k.read_text().splitlines():
            h,f=row.split()
            need(sha((k.parent/f).read_bytes())==h,f)
    sys.path[:0]=[str(work/"np"),str(E/"joint_export"),str(E/"joint_transport"),str(E)]
    import model as export
    import arithmetic
    obj,spec=export.load("ten_linked")
    need(obj[0]["authority"]=="DENY_ALL")
    need(sha((work/"signal/linked/source34.u8").read_bytes())==sha(obj[1][BLOCK].tobytes()))
    return obj,spec,export.K,arithmetic

def choose(P):
    import numpy as np
    need(P.shape==(20,128,28))
    need(not (P>0).all(axis=0).any(),"positive constant")
    for q in range(128):
        for left in range(1,19):
            for right in range(left+1,19):
                if np.array_equal(P[left,q],P[right,q]):
                    return q,left,right
    raise ValueError("no duplicate row")

def centered(P):
    return P-P.mean(axis=0,keepdims=True)

def coefficients(P,slot,alpha=BIAS,gain=GAIN):
    import numpy as np
    q,left,right=slot
    need(0<=q<128 and 1<=left<right<19)
    need(np.array_equal(P[left,q],P[right,q]),"unsafe merge")
    C=centered(P)
    rows=np.arange(20)!=right
    C[rows,q]=centered(P[rows,q])
    C[right,q]=-alpha
    return gain*C

def rewrite(block,obj,mode,slot):
    import numpy as np
    from recode import write
    _,b,Q,_,params=obj
    P=2*b[BLOCK].astype("f8").reshape(20,128,28)-1
    amp,alpha,beta,scale,tb,gb=params
    def index(j):return j*128+slot[0]
    dst=dict(block)
    if mode=="base":return dst
    if mode=="center":
        dst["out.weight"]=write(block["out.weight"],Q,scale,centered(P).reshape(20,-1))[0]
        return dst
    need(mode in {"local","no_intercept"})
    q,i,j=slot
    C=coefficients(P,slot,alpha=BIAS if mode=="local" else 0.)
    r=index(i);v=index(j)
    # Every incoming row except the three groups below is shared with the parent.
    for k in ("drive","time","gate"):
        W=dst[k+".weight"]=block[k+".weight"].copy()
        bias=dst[k+".bias"]=block[k+".bias"].copy()
        if k in ("drive","time"):
            W[r]=W[r]+W[v]
            W[v]=0
            bias[v]=.8 if k=="drive" else tb
        else:
            # A query-independent gate. On the designated type its ideal gain is 128/129.
            tag=np.array([12,13,14,15,16,31])
            h=2*((BLOCK>>np.arange(6))&1)-1
            W[v]=(alpha*h)@Q[:,tag].T
            bias[v]=np.log(128)-6*alpha
    dst["out.weight"]=write(block["out.weight"],Q,scale,C.reshape(20,-1))[0]
    return dst

def describe(block,edited):
    import numpy as np
    out={}
    for k in block:
        a,b=block[k],edited[k]
        need(a.shape==b.shape and a.dtype==b.dtype==np.float32 and np.isfinite(b).all())
        if np.array_equal(a,b):continue
        out[k]=dict(before=sha(a),after=sha(b),
                    changed_values=int((a!=b).sum()),bytes=b.nbytes)
    return out
