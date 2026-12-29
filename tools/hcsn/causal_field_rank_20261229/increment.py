"""Add a mathematical 28-channel memory probe without modifying any released path."""
from pathlib import Path
import json
import sys
import tempfile
import numpy as np
from physical import HERE, Native, F, PINS, load, check, digest
from protected import edit

BUDGET = 160
TAU = .05


def targets(x):
    z = np.zeros(x.shape[:-1]+(28,),np.float64)
    for i in range(x.shape[1]):
        z[:,i] = .75*z[:,i-1]+.25*x[:,i,4:].astype("d")
    return z


def calibration():
    x = np.zeros((65,2,32),F)
    x[1:33,0] = np.eye(32,dtype=F)
    x[33:,0] = -x[1:33,0]
    protect = np.zeros(65,bool)
    protect[:5] = True
    protect[33:37] = True
    return x,protect


def tests():
    x = np.zeros((80,6,32),F)
    x[:28,0,4:] = .5*np.eye(28,dtype=F)
    x[28:56,0] = -x[:28,0]
    i,t,j = np.indices((12,6,32))
    z = ((19*i+17*t+7*j+13*i*j+5*t*j+3*i*t)%31-15)/16
    x[56:68,0] = z[:,0]
    x[68:] = z
    # In frame 4, only the four original channels can have a new impulse.
    x[68:,4,4:] = 0
    return x,{"half":slice(56),"superposition":slice(56,68),"interference":slice(68,80)}


def score(y,p):
    d = abs(p-y)
    denom = float(abs(y).sum())
    check(denom>0,"reference scale")
    return dict(mae=float(d.mean()),peak=float(d.max()),normalized=float(d.sum()/denom),
                by_lag=[float(d[:,k].sum()/abs(y[:,k]).sum()) for k in range(y.shape[1])])


def run(size,op,check_weights=False):
    m = load(size)
    prev = digest(m.head)
    x,mask = calibration()
    h,_ = m.run(x,native=op)
    k = h[mask].reshape(-1,m.d+1)
    w0 = np.zeros((28,m.d+1),dtype=F)
    result = dict(size=size,original_head=prev,budget=BUDGET,threshold=TAU)
    try:
        w,stats = edit(w0,h[~mask].reshape(-1,m.d+1),
                       targets(x)[~mask].reshape(-1,28),k,max_norm=BUDGET)
    except ValueError as problem:
        result.update(status="rejected",reason=str(problem))
        return result
    path = HERE/(size+"-aux.npy")
    if check_weights:
        check(np.array_equal(w,np.load(path,allow_pickle=False)),"stored edit")
    else:
        with path.open("xb") as f:
            np.save(f,w,allow_pickle=False)
    x,groups = tests()
    h,_ = m.run(x,native=op)
    old = m.predict(h)
    out = h@w.T
    # Never concatenate the new head into the FP32 kernel for old predictions.
    check(digest(m.head)==prev and np.array_equal(old,m.predict(h)),"original outputs")
    y = targets(x)
    current = .25*x[:,:,4:].astype("d")
    exact = np.empty_like(y)
    state = np.zeros((len(x),28))
    for i in range(x.shape[1]):
        state = (3*state+x[:,i,4:])/4
        exact[:,i] = state
    check(np.array_equal(exact,y),"direct recurrence")
    rows = {}
    for group,idx in groups.items():
        rows[group] = {name:score(y[idx],p[idx]) for name,p in
                      (("edited",out),("zero",np.zeros_like(y)),("current",current),("direct",exact))}
    result.update(status="evaluated",edit=stats,groups=rows,stored=digest(w),bytes=int(w.nbytes),
                  all_groups_pass=all(v["edited"]["normalized"]<=TAU for v in rows.values()),
                  old_output_change=0)
    return result


if __name__=="__main__":
    if "--weights" in sys.argv:
        HERE = HERE / sys.argv[sys.argv.index("--weights")+1]
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        op = Native(tmp)
        all_rows = []
        for name in PINS:
            all_rows.append(run(name,op,check_weights="--check" in sys.argv))
            print(name,all_rows[-1]["status"],file=sys.stderr,flush=True)
    print(json.dumps(dict(results=all_rows,native=op.report),indent=2,sort_keys=True,allow_nan=False))
