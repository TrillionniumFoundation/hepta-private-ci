"""A-only retrospective impossibility certificate in exact rational arithmetic.

The witness may be arbitrary. The verifier recomputes its bound without access
to any solver, post-hoc choices of active constraints, or the transfer repository.
"""
import io
import json
import math
from fractions import Fraction as Rat
from tempfile import TemporaryDirectory
import sys
from pathlib import Path
import numpy as np
from source import HERE,verify,require,sha
from upstream import f,a,Native,VERIFY,STEM
from confirm import load_source,verify_scores,pack

S = 1<<149
Q = 1<<36
R = Rat(200001,100000)
K_EPS = Rat(11,10**6)
DOUBLE = Rat(1,10**7)
DOT = Rat(1,10**9)
TAG = "0.1B"


def inputs():
    verify("PRE.sha256")
    verify("SUPPORT.sha256")
    first = json.loads((HERE/"SUPPORT.json").read_bytes())["sizes"][0]
    require(first["size"]==TAG,"size")
    x,_,end,*_ = load_source("A")
    m = f.Stem.load(STEM/"results"/TAG/"weights.npz")
    w0 = m.head[VERIFY].copy()
    with TemporaryDirectory(dir=HERE) as d:
        op = Native(d)
        full,state = m.run(x,native=op)
        require(f.digest(full)==first["keys"] and f.digest(state)==first["state"],"retention keys")
        t = full[end]
        old_t = verify_scores(m,full)[end]
        del full,state
        h,cal,_ = f.get_keys(TAG,op)
    k,_,p,*_ = f.subspace(cal)
    k = k.astype("f")
    old_k = verify_scores(m,k)
    _,_,_,group,_,target = f.examples()
    train = group<4
    old_h = verify_scores(m,h)[train]
    with np.load(HERE/(TAG+"_FIXED.npz"),allow_pickle=False) as values:
        require(np.array_equal(values["parent"],w0),"parent")
        m.head[VERIFY] = values["bounded"]
        old_b = verify_scores(m,h)[train]
        guard = values["guard"].astype("d")
        prior = values["bounded"].astype("d")
    initial = a.energy(a.center(-target[train]))
    earlier = a.energy(a.center(old_b-old_h-target[train]))
    require(initial==first["old_loss"]["parent"] and earlier==first["old_loss"]["bounded"],"same loss")
    require(initial-.48<.5*(initial-earlier),"threshold")
    return dict(w=w0,h=h[train],t=t,k=k,p=p,history=target[train],old_h=old_h,
                old_t=old_t,old_k=old_k,move=guard-w0,prior=prior-w0,beta=first["math"]["beta"],
                maximum_loss=(initial+earlier)/2)


def witness(w,h,t,k,p,history,old_h,old_t,old_k,move,prior,beta,maximum_loss):
    # One construction only. The bound does not require these multipliers to be optimal.
    from posthoc import nonnegative
    def project(m):
        z = m.astype("d")
        z -= (z@p)@p.T
        z[:,-1] = 0
        return z
    y = a.center(h@move.T-history)
    distinct,idx = np.unique(t,axis=0,return_index=True)
    scores = old_t[idx]
    i,j = np.nonzero(scores.argmax(1)[:,None]!=np.arange(4))
    top = scores.argmax(1)[i]
    gap = scores[i,top]-scores[i,j]
    c = np.eye(4)[top]-np.eye(4)[j]
    x = project(h)
    g = project(distinct)[i]
    u,s,v = np.linalg.svd(x,full_matrices=False)
    gv = g@v.T
    ug = g-gv@v
    ev = project(prior)
    pv = ev@v.T
    up = ev-pv@v
    alpha = .001+beta
    inv = 1/(s*s+alpha)
    start = ((a.center(history).T@u*s+.001*pv)*inv)@v+(.001/alpha)*up
    inner = ((gv*inv)@gv.T+(ug@ug.T)/alpha)*(c@c.T)
    scale = np.sqrt(np.diag(inner))
    q = (inner/scale[:,None])/scale[None,:]
    linear = (np.sum((g@start.T)*c,axis=1)+.5*gap)/scale
    dual = nonnegative(q,linear)[0]/scale
    eta = y.T@h-(dual[:,None]*c).T@distinct[i]
    z = eta[:,:-1]@np.linalg.pinv(k[:,:-1].astype("d"),rcond=1e-4)
    Y = np.rint(Q*y).astype("i8")
    Y[:,-1] = -Y[:,:-1].sum(axis=1)
    V = np.zeros((len(t),4),"i8")
    np.add.at(V,idx[i],(np.rint(Q*dual)[:,None]*c).astype("i8"))
    Z = np.rint(Q*z.T).astype("i8")
    stream = io.BytesIO()
    np.savez(stream,Y=Y,V=V,Z=Z)
    return stream.getvalue()


def integer_matrix(values):
    # Cast each actual real input to an exactly checked rational with denominator S.
    def number(x):
        n,d = float(x).as_integer_ratio()
        require(S%d==0,"inexact scaling")
        return n*(S//d)
    return np.asarray([[number(v) for v in r] for r in values],dtype=object)


def dot(x,y):
    return sum(u*v for u,v in zip(x.ravel(),y.ravel(),strict=True))
def proof(payload,w,h,t,k,p,history,old_h,old_t,old_k,move,prior,beta,maximum_loss):
    with np.load(io.BytesIO(payload),allow_pickle=False) as archive:
        arrays = [archive[key] for key in ("Y","V","Z")]
    for arr,rows in zip(arrays,(h,t,k),strict=True):
        require(arr.shape==(len(rows),4) and arr.dtype==np.int64,"bad dimension")
    y,v,z = [arr.astype(object) for arr in arrays]
    require(np.all(y.sum(axis=1)==0),"task centering")
    require(np.all(v.sum(axis=1)==0) and
            np.all(v[np.arange(4)[None,:]!=old_t.argmax(1)[:,None]]<=0),"retention sign")
    require(w.shape==(4,1025) and h.shape==(686,1025) and t.shape==(77,1025)
            and k.shape==(49,1025),"fixed shapes")
    require(max(a.peak(h),a.peak(t),a.peak(k))<=16 and a.peak(w)<=1 and a.peak(history)<=1,"scale")
    require(a.peak(old_h)<=100000 and a.peak(old_k)<=100000,"reference scores")
    n = 2*w.shape[1]
    den = (1<<24)-n
    gamma = Rat(n,den)
    underflow = Rat(n*(1<<24),den*(1<<126))
    # C stacks dual rows. H stacks the actual FP32 inputs including the bias.
    # T stores the three reference targets, with no intermediate floating-point additions.
    C = np.vstack((y,-v,-z))
    H = integer_matrix(np.vstack((h,t,k)))
    T = np.vstack((integer_matrix(old_h)+integer_matrix(history),
                   np.zeros(v.shape,dtype=object),integer_matrix(old_k)))
    W = integer_matrix(w)
    B = C.T@H
    A = abs(C).T@abs(H)
    constant = (-Rat(dot(y,y),Q**2)-2*Rat(dot(C,T),S*Q)
                +2*Rat(dot(B,W),S*S*Q)-2*K_EPS*Rat(abs(z).sum(),Q))
    linear = den*abs(B[:,:-1])+n*A[:,:-1]
    norm2 = dot(linear,linear)
    root = math.isqrt(norm2)
    root += int(root*root<norm2)
    require(root*root>=norm2,"outward norm")
    radius = 2*R*Rat(root,den*S*Q)
    fp32 = (2*gamma*Rat(dot(A,abs(W)),S*S*Q)+2*underflow*Rat(abs(C).sum(),Q))
    fp64 = 2*DOUBLE*Rat(abs(y).sum(),Q)
    result = (1-DOT)*(constant-radius-fp32-fp64)-DOT
    require(result>Rat(48,100),"insufficient certificate")
    return dict(scope="fixed A and original 0.1B keys, conditional arithmetic model",
                certificate_sha256=sha(payload),scale=Q,weight_radius=str(R),anchor_slack=str(K_EPS),
                nonzero_guard_rows=int(np.any(v!=0,axis=1).sum()),constant=float(constant),
                movement_allowance=float(radius),single_precision_base_allowance=float(fp32),
                double_precision_component_allowance=float(fp64),threshold_midpoint=maximum_loss,
                strict_lower_witness="48/100",bound_decimal=float(result),
                bound_numerator=str(result.numerator),bound_denominator=str(result.denominator))


if __name__=="__main__":
    require(sys.argv[1:] in (["record"],["verify"]),"use record or verify")
    args = inputs()
    dest = HERE/"A_WITNESS.npz"
    report = HERE/"A_BOUND.json"
    record = sys.argv[1]=="record"
    payload = witness(**args) if record else dest.read_bytes()
    result = proof(payload,**args)
    print("A only",result["bound_decimal"],result["threshold_midpoint"],flush=True)
    if record:
        with dest.open("xb") as fp:
            fp.write(payload)
        with report.open("xb") as fp:
            fp.write(pack(result))
    else:
        require(report.read_bytes()==pack(result),"changed arithmetic")
        print("identical A_BOUND.json")
