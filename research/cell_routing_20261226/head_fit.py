"""Ground two bounded affine rows on a fixed action head. No score partition is opened."""
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

import numpy as np

from compact import identity, logits, moments, q24, solve, transform
from evaluate_compact import locked
from head_profile import Head,Q,FILES,rust_fixture,verify_sources
from prefix import DOMAINS,HERE,load,require

LEVELS = (25,50,75)


def project(v):
    """Euclidean projection onto the l1 ball of radius one half."""
    order = np.sort(np.abs(v))[::-1]
    if order.sum()<=.5:
        return v
    theta = (order.cumsum()-.5)/np.arange(1,len(v)+1)
    cutoff = theta[np.flatnonzero(order>theta)[-1]]
    return np.sign(v)*np.maximum(np.abs(v)-cutoff,0)


def bounded(x,target):
    require((x[:,-1]==1).all() and (x<=1).all(),"binary input")
    z = x.astype(float)*2-1
    a = z.T@z+4*np.eye(z.shape[1])
    b = z.T@(target.astype(float)-.5)
    lipschitz = np.linalg.eigvalsh(a)[-1]
    v = np.zeros(z.shape[1])
    at,t = v.copy(),1.
    for _ in range(512):
        w = project(at-(a@at-b)/lipschitz)
        u = (1+math.sqrt(1+4*t*t))/2
        at = w+(t-1)/u*(w-v)
        v,t = w,u
    ticks = np.trunc(v*Q).astype(np.int64)
    require(np.abs(ticks).sum()<=Q//2,"coefficient budget")
    q = 2*ticks
    q[-1] = Q//2+ticks[-1]-ticks[:-1].sum()
    lower = q[-1]+np.minimum(q[:-1],0).sum()
    upper = q[-1]+np.maximum(q[:-1],0).sum()
    require(0<=lower<=upper<=Q,"range")
    fixed = ticks/Q
    grad = a@fixed-b
    gap = float(grad@fixed+.5*np.max(np.abs(grad)))
    return q,dict(minimum=int(lower),maximum=int(upper),duality_gap_bound=gap)


def panel(root,d,columns,phase):
    p = load(root,d,(phase,))
    if phase!="score":
        p = p.subset(p.source<3)
    return p,transform(p,columns)


def action(x,p,allowed):
    keep = allowed & p.success
    return solve(moments(x[keep],p.y[keep],p.actions))


def gap(scores):
    top = np.partition(scores[:,:-2],-2,axis=1)[:,-2:]
    return top[:,1]-top[:,0]


def heads(d,base,m,threshold):
    # Each threshold defines a different immutable head, all sharing the encoder.
    cell = "cell:visible-"+d
    obj = Head(cell,1,bytes.fromhex(base),64,m.shape[0]-2,
               tuple(map(int,m[:,:-1].flat)),tuple(map(int,m[:,-1])),int(threshold))
    return obj.sealed()


def calibrate(x,m):
    z = x.astype(np.int64)@m.T
    g = gap(z)
    table = {}
    for level in LEVELS:
        k = (level*len(x)+99)//100-1
        table[str(level)] = (int(np.sort(z[:,-1])[k]),int(np.sort(g)[-k-1]))
    return table


def fit(root,d):
    meta = locked()[d]
    cols = meta["columns"]
    base = identity(d,cols)
    require(base==meta["manifest"],"projection")
    p,x = panel(root,d,cols,"train")
    cal,dx = panel(root,d,cols,"dev")
    require(set(p.group).isdisjoint(cal.group),"crossed tasks")
    w = action(x,p,np.ones(len(x),bool))
    require(sha256(w.tobytes()).hexdigest()==meta["digest"]["direct_1_0"],"frozen action")
    wrong = np.zeros(len(x),bool)
    for fold in range(5):
        idx = p.group%5==fold
        require(idx.any() and (~idx).any(),"empty fold")
        held = action(x,p,~idx)
        wrong[idx] = logits(x[idx],held).argmax(axis=1)!=p.y[idx]
    value,v = bounded(x,p.success)
    risk,r = bounded(x,wrong)
    m = np.vstack([q24(w).T,value,risk])
    thresholds = calibrate(dx,m)
    keys = {k:heads(d,base,m,z[0]).key.hex() for k,z in thresholds.items()}
    info = {"rows":len(x),"calibration":len(dx),"groups":len(set(p.group)),
            "profile":base,"value":v,"uncertainty":r,"crossfit_errors":int(wrong.sum()),
            "train_success":int(p.success.sum()),"thresholds":thresholds,"heads":keys}
    return m,info


def main(root,source,folder,output):
    verify_sources(source)
    folder.mkdir(exist_ok=False)
    files = ("head_fit.py","head_profile.py","HEAD_PLAN.md","optimizers_lock.json")
    result = {"fixture":rust_fixture(),"rust":FILES,
              "code":{f:sha256((HERE/f).read_bytes()).hexdigest() for f in files}}
    for d in DOMAINS:
        m,info = fit(root,d)
        np.save(folder/(d+".npy"),m,allow_pickle=False)
        result[d] = info
    with output.open("x") as f:
        json.dump(result,f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    main(*(Path(arg) for arg in sys.argv[1:]))
