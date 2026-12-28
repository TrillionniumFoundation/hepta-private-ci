"""Fit fixed PRED families and apply integer HIA readouts. No test labels."""
from fractions import Fraction
from pathlib import Path
import sys

import numpy as np
import scipy
from scipy.optimize import lsq_linear

from room_data import check,digest,encode
from site_data import HERE,read
from site_native import BASE,PINS,case
from linear_native import D,Q,U,W,Linear

ARMS = ("original","bias","gain","both","last","mean","trend","zero","frequency")
SCALES = (Q,Q,Q,Q,D,D,D,Q,Q)
WIDTHS = (25,25,25,25,7,7,13,1,1)


def reference(folder):
    root = Path(folder).resolve(strict=True)
    for name in ("wire.py","signed_oracle.py","fraction_oracle.py"):
        check(digest((root/name).read_bytes())==PINS[name],"original reference")
    sys.path.insert(0,str(root))
    import signed_oracle
    check(Path(signed_oracle.__file__).resolve().parent==root,"oracle path")
    return signed_oracle


def columns(r,oracle):
    phi = oracle.forward_and_eligibility(case(r,dict(theta=BASE)))["phi"]
    check(phi[-1]==Q and all(abs(x)<=174762 for x in phi[:-1]),"eligibility")
    raised = [48*z for z in phi[:-1]]+[Q]
    rows = r["values"]
    final = [16*z for z in rows[-1]]
    mean = [sum(c) for c in zip(*rows,strict=True)]
    trend = mean+[16*(b-a) for a,b in zip(rows[0],rows[-1],strict=True)]
    return (phi,phi,raised,raised,final+[D],mean+[D],trend+[D],[Q],[Q])


def design(rows,oracle):
    return [list(x) for x in zip(*(columns(r,oracle) for r in rows),strict=True)]


def fit_arm(j,x,target):
    check(len(target)==len(x) and set(target)<={0,1},"target")
    A = np.asarray(x,dtype=np.float64)/SCALES[j]
    check(A.shape==(len(x),WIDTHS[j]) and np.all(A[:,-1]==1),"geometry")
    y = np.asarray(target,dtype=np.float64)
    if j<4:
        lo,hi = ((.25,.75) if j in (0,2) else (0,1))
        low,high = np.array([-1.]*24+[lo]),np.array([1.]*24+[hi])
        opt = lsq_linear(A,y,bounds=(low,high),method="bvls",tol=1.e-12,max_iter=1000)
        check(opt.success and np.all(opt.x>=low-1.e-12) and np.all(opt.x<=high+1.e-12),
              "BVLS feasibility")
        w = np.clip(opt.x,low,high)
        g = A.T@(A@w-y)
        residual = np.max(abs(w-np.clip(w-g,low,high)))
        solver = dict(iterations=int(opt.nit),status=int(opt.status),
                      box_faces=int(np.sum((w==low)|(w==high))))
    elif j<7:
        X = A[:,:-1]
        centered = X-X.mean(0)
        v = np.linalg.solve(centered.T@centered+np.eye(X.shape[1]),centered.T@(y-y.mean()))
        w = np.r_[v,y.mean()-X.mean(0)@v]
        residual = np.max(abs(A.T@(A@w-y)+np.r_[v,0]))
        solver = dict(penalty=1)
    else:
        w = np.array([0. if j==7 else (sum(target)+1)/(len(target)+2)])
        residual = 0.
        solver = dict(fixed=True)
    check(residual<1.e-7 and np.all(np.isfinite(w)),"training optimality")
    raw = np.rint(w*U)
    weights = np.clip(raw,-W,W).astype(np.int64).tolist()
    if j==8:
        check(weights==[round(Fraction(U*(sum(target)+1),len(target)+2))],"frequency")
    sv = np.linalg.svd(A,compute_uv=False)
    return dict(name=ARMS[j],scale=SCALES[j],weights=weights,weight_bytes_i32=4*len(weights),
                clipped=int(np.sum(abs(raw)>W)),residual=float(residual),solver=solver,
                singular_values=sv.tolist(),rank=int(np.linalg.matrix_rank(A)),
                design=digest(encode(x)),min=float(A.min()),max=float(A.max()))


def train(rows,y,oracle):
    table = design(rows,oracle)
    models = [fit_arm(j,x,y) for j,x in enumerate(table)]
    return dict(n=len(rows),positives=sum(y),models=models,labels=digest(encode(y)),
                inputs=digest(encode(rows)),numpy=np.__version__,scipy=scipy.__version__)


def score(libs,models,rows,oracle):
    kernel = Linear(libs)
    table = design(rows,oracle)
    streams = []
    limits = {}
    for i,(name,m,x) in enumerate(zip(ARMS,models,table,strict=True)):
        check(name==m["name"] and SCALES[i]==m["scale"] and len(m["weights"])==WIDTHS[i],
              "arm identity")
        p = [kernel.score(m["weights"],r,SCALES[i]) for r in x]
        streams.append(p)
        limits[name] = dict(min=min(p),max=max(p),sum=sum(p),
                            zeros=p.count(0),ones=p.count(U),design=digest(encode(x)))
    return list(map(list,zip(*streams,strict=True))),dict(native=kernel.audit(),ranges=limits)


def loss(rows,y):
    check(len(rows)==len(y) and set(y)<={0,1},"loss")
    return {a:sum((z-t*U)**2 for z,t in zip(p,y,strict=True))
            for a,p in zip(ARMS,zip(*rows,strict=True),strict=True)}


def validate(libs,model,rows,y,oracle):
    p,detail = score(libs,model["models"],rows,oracle)
    sums = loss(p,y)
    return dict(n=len(y),positives=sum(y),labels=digest(encode(y)),inputs=digest(encode(rows)),
                predicted=digest(encode(p)),loss_q44=sums,winner=min(ARMS,key=sums.get),**detail)
