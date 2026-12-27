"""Fixed-head obstruction, one added channel, minimax raw-input locality."""
from pathlib import Path
import json
import sys
import numpy as np
from threadpoolctl import threadpool_limits
from .residual_edit import (REV,read,geometry,pin,request,ordered,decode,require,f32_checks)


def design(repo,seed,task,protect):
    other = {"semantic":"skill","skill":"semantic"}[task]
    one,two = read(repo,seed,task),read(repo,seed,other)
    for name in ("encoder_sha256","canonical_feature_file_sha256"):
        require(one[name]==two[name],"different input identities")
    params,x,_,_,_ = geometry(one,task)
    extras = geometry(two,other)[1]
    a,b,c,w = params
    audit = np.vstack((x,extras))
    require(len(np.unique(audit,axis=0))==16,"duplicate")
    require(abs(np.linalg.norm(audit,axis=1)-1).max()<1e-6,"scale")
    u = audit if protect else x
    t = u@a.T
    z = u+t@b.T
    invx,info = pin(u)
    invw,dw = pin(w)
    invz,dz = pin(z)
    require(info["rank"]==dz["rank"]==len(u) and dw["rank"]==len(w),"rank")
    return dict(params=params,audit=audit,u=u,t=t,z=z,base=z@w.T+c,
                invx=invx,invw=invw,invz=invz,raw=info,hidden=dz)


def propose(g,task,i):
    a,b,c,w = g["params"]
    x,z,t,base = (g[k] for k in ("u","z","t","base"))
    xp,wp,zp = (g[k] for k in ("invx","invw","invz"))
    target,j,delta = request(base,i,task)
    d = target-base
    m = t@(w@b).T+d
    l,s,r = np.linalg.svd(m,full_matrices=False)
    # Optimal residual of rank at most four for the full table.
    a4 = ((xp@l[:,:4])*np.sqrt(s[:4])).T
    b4 = (wp@r[:4].T)*np.sqrt(s[:4])
    tail = float(np.linalg.norm(s[4:]))
    # A fifth channel exactly fits one additional outer product.
    q = xp[:,i]*delta
    h = wp[:,j]
    scale = np.sqrt(np.linalg.norm(h)/np.linalg.norm(q))
    a5 = np.vstack((a,q*scale))
    b5 = np.column_stack((b,h/scale))
    # Raw-space minimax row pulled back via the small Woodbury system.
    small = np.eye(len(a))+b.T@a.T
    v = q-a.T@np.linalg.solve(small,b.T@q)
    wraw,wstd = w.copy(),w.copy()
    wraw[j] += v
    wstd[j] += zp[:,i]*delta
    models = {"four":(a4,b4,c,w),"five":(a5,b5,c,w),
              "minimax":(a,b,c,wraw),"head":(a,b,c,wstd)}
    details = dict(i=i,j=j,delta=delta,tail=tail,s5=float(s[4]),s6=float(s[5]),
                   min_effect=float(np.linalg.norm(q)),woodbury_cond=float(np.linalg.cond(small)))
    return target,models,details


def effective(params):
    a,b,c,w = params
    return w+(w@b)@a


def run_one(g,task,i):
    target,models,d = propose(g,task,i)
    p0 = g["params"]
    w0 = effective(p0)
    x = g["audit"]
    prior = ordered(p0,x)
    d["scores"] = {}
    for name,params in models.items():
        w = effective(params)
        diff = float(np.linalg.norm(g["u"]@w.T+params[2]-target))
        require(abs(diff-(d["tail"] if name=="four" else 0.))<1e-9,"residual certificate")
        dx = w-w0
        effect = float(np.linalg.norm(dx,ord=2))
        if name in ("minimax","five"):
            require(abs(effect-d["min_effect"])<1e-8,"minimax")
        out = ordered(params,x)
        scores = f32_checks(out[:8],target[:8],task,i,d["j"])
        shift = abs(out[8:]-prior[8:])
        actual = np.array([decode(v,task)!=decode(z,task) for v,z in zip(out[8:],prior[8:],strict=True)])
        tests = f32_checks(out[:len(target)],target,task,i,d["j"])
        d["scores"][name] = dict(same_task=scores["accepted"],protected_set=tests["accepted"],
                                f64_error=diff,worst=effect,other_value_changes=int(actual.sum()),
                                other_indices=np.flatnonzero(actual).tolist(),other_max=float(shift.max()),
                                other_max_by_input=shift.max(axis=1).tolist())
    return d


def compact(groups):
    result = []
    for protect in (False,True):
        chosen = [r for g in groups if g["protect"]==protect for r in g["requests"]]
        def stats(v):
            return [float(np.min(v)),float(np.median(v)),float(np.max(v))]
        item = dict(protect=protect,s5=stats([r["s5"] for r in chosen]),
                    max_s6=max(r["s6"] for r in chosen),methods={})
        for key in ("four","five","minimax","head"):
            rows = [r["scores"][key] for r in chosen]
            item["methods"][key] = dict(passed=sum(r["protected_set"] for r in rows),
                                         original=sum(r["same_task"] for r in rows),
                                         changed=sum(r["other_value_changes"] for r in rows),
                                         max_other=max(r["other_max"] for r in rows),
                                         worst=stats([r["worst"] for r in rows]),
                                         ratio=stats([r["scores"][key]["worst"]/r["min_effect"] for r in chosen]))
        result.append(item)
    return result


def run(repo):
    groups = []
    for seed in (731,732,733):
        for task in ("semantic","skill"):
            for protect in (False,True):
                g = design(repo,seed,task,protect)
                groups.append(dict(seed=seed,task=task,protect=protect,raw=g["raw"],hidden=g["hidden"],
                                   requests=[run_one(g,task,i) for i in range(8)]))
    return dict(revision=REV,groups=groups,summary=compact(groups),
                other_labels_used=False,holdout=False,publication=False)


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(Path(sys.argv[1])),separators=(",",":"),sort_keys=True))
