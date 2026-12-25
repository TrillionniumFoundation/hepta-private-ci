"""Continuous profile gradients. Independent CPU reverse recurrence and differences."""
import json
from pathlib import Path
import sys

import numpy as np

from coupled_inputs import MATRICES, NAMES, source
from evaluate import require
from replay import HERE, digest, read, same
from swap import Q


def trajectory(u, m, derive=True):
    n = len(m)
    state = np.full((n,2),u[0])
    states = [state]
    jac = np.zeros((n,2,4))
    derivatives = [jac]
    for y in u[1:]:
        dx = state-y
        if derive:
            jac = m@jac
            jac[:,0,:2] += dx
            jac[:,1,2:] += dx
            derivatives.append(jac)
        state = y + (m*dx[:,None,:]).sum(-1)
        states.append(state)
    return np.array(states),np.array(derivatives)


def profile(u, states, frozen=None):
    error = np.zeros_like(states)
    obj = np.zeros(states.shape[1])
    heads = []
    for j,d in enumerate((1,4)):
        feature = states[:-d,:,j]-u[:-d,None]
        goal = (u[d:]-u[:-d])[:,None]
        if frozen is None:
            norm = np.sum(feature**2,0)
            require(np.all(norm>0),"degenerate features in gradient check")
            v = np.clip(np.sum(feature*goal,0)/norm,-2.,2.)
        else:
            v = frozen[:,j]
        residual = v*feature-goal
        obj += np.mean(residual**2,0)/4
        error[:-d,:,j] = residual*v/(2*len(feature))
        heads.append(v)
    return obj,np.stack(heads,-1),error


def verify(seq):
    u = np.asarray(seq,dtype=np.float64)/Q
    m = np.array(MATRICES,dtype=np.float64).reshape(-1,2,2)/1024
    states,jac = trajectory(u,m)
    loss,w,e = profile(u,states)
    g = (e[:,:,:,None]*jac).sum((0,2))
    a = np.zeros_like(e[0])
    reverse = np.zeros_like(m)
    for i in range(len(u)-1,0,-1):
        a += e[i]
        reverse += a[:,:,None]*(states[i-1]-u[i])[:,None,:]
        a = (a[:,:,None]*m).sum(1)
    err = dict(reverse=float(np.max(np.abs(reverse.reshape(len(m),4)-g))))
    eps = 1e-5
    for frozen,name in ((None,"profile_fd"),(w,"frozen_fd")):
        deviations = []
        for j in range(4):
            step = np.zeros_like(m)
            step[:,j//2,j%2]=eps
            def value(mat):
                return profile(u,trajectory(u,mat,False)[0],frozen)[0]
            fd = (value(m+step)-value(m-step))/(2*eps)
            deviations.append(float(np.max(np.abs(fd-g[:,j]))))
        err[name]=max(deviations)
    require(err["reverse"]<1e-11 and max(err.values())<1e-6,"continuous validation")
    return np.column_stack((loss,w,g)),err


def run(root,device=None):
    rows = []
    details = {}
    meta = read("coupled_inputs.json")
    same(digest(HERE/"COUPLED_PLAN.md"),meta["plan"],"plan")
    for name in NAMES:
        seq,m = source(root,name)
        result,details[name] = verify(seq[:m["a"]])
        rows.append(result)
    result = np.asarray(rows,dtype="<f8")
    require(np.all(np.isfinite(result)),"finite")
    report = dict(details=details,shape=list(result.shape),
                  worst={k:max(v[k] for v in details.values()) for k in details[NAMES[0]]},
                  script=digest(Path(__file__)),sources=digest(HERE/"coupled_inputs.json"))
    if device is not None:
        z = np.load(device,allow_pickle=False)
        require(z.shape==result.shape and z.dtype==result.dtype and np.isfinite(z).all(),"device format")
        d = np.max(np.abs(z-result),axis=(0,1))
        require(max(d)<1e-10,"device validation")
        report.update(device_sha256=digest(device),device_errors=d.tolist())
    return report


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
