"""Native fitting with independent posterior error checks, on previously exposed tasks."""
import json
from pathlib import Path
from statistics import median
import sys
import time

import numpy as np

from prefix import DOMAINS, Q
from transfer_domain.freeze import TEACHERS
from transfer_domain.score import read_target
from transfer_domain.visibility import aligned
from .check import HERE,require
from .joint import native_joint, pack
from .study_pair import blocks,score


def moments(x,y):
    return np.c_[x.T@x,x.T@y]


def joint_sources(archive):
    _,frozen,x,y = blocks(archive)
    sizes = json.loads((HERE.parent/"transfer_domain/freeze.json").read_bytes())["sizes"]
    parts = {}
    start = 0
    for domain in DOMAINS:
        for teacher in TEACHERS:
            k = domain+"_"+teacher
            stop = start+sizes[k]
            parts[k] = moments(x[start:stop],y[start:stop])
            start = stop
    all_rows = moments(x,y)
    require(np.array_equal(sum(parts.values()),all_rows),"sum")
    groups = dict(pooled=all_rows)
    for teacher in TEACHERS:
        groups[teacher] = sum(v for k,v in parts.items() if k.endswith(teacher))
    for key,m in parts.items():
        groups["no_"+key] = all_rows-m
    return groups,frozen,x,y


def linear(t):
    return t[:,:65]+4*np.eye(65,dtype=np.int64), t[:,65:]


def reference(t):
    h,b = linear(t)
    return np.rint(Q*np.linalg.solve(h,b)).astype(np.int64)


def norm2(x):
    return sum(int(e)**2 for e in x.flat)


def bound(t,w,old):
    h,b = linear(t)
    ref = reference(t)
    require(np.array_equal(ref.T,old),"not the locked algorithm")
    r = h@w-Q*b
    return dict(rows=int(t[64,64]),changed=int((ref!=w).sum()),
                maximum_error_q24=int(np.abs(w-ref).max()),residual_norm_squared=norm2(r),
                objective_gap_upper=norm2(r)/(4*Q**2))


def guaranteed(x,t,w,use_witness):
    """Exact integer comparison. Any witness is valid. Solving for a tight one is optional."""
    h,b = linear(t)
    r = h@w-Q*b
    diff = w[:,1]-w[:,0]
    g = r[:,1]-r[:,0]
    k = 65536 if use_witness else 1
    z = np.rint(k*np.linalg.solve(h,g)) if use_witness else np.zeros(65)
    require(np.isfinite(z).all() and np.abs(z).max()<2**40,"witness arithmetic")
    z = z.astype(np.int64)
    e = h@z-k*g
    mass = norm2(e)
    signs = np.sign(x@diff)
    center = x@(k*diff-z)
    size = x.sum(axis=1)
    # max |H*z| <= 65 * 8004 * 2^40. Norm and squares use Python integers.
    gap = signs*center-k*size
    return np.array([a>0 and (4*int(a))**2>int(bi)*mass for a,bi in zip(gap,size,strict=True)])


def timed(t,x,y):
    out = {}
    for k,f in (("count",lambda:moments(x,y)),("reference",lambda:reference(t)),
                ("pack",lambda:pack(t,len(y)))):
        samples = []
        for _ in range(13):
            begin = time.perf_counter_ns()
            f()
            samples.append(time.perf_counter_ns()-begin)
        out[k+"_ns"] = median(samples[1:])
    return out


def run(chain,toolchain,compiler,archive,folder,binary):
    groups,old,x,y = joint_sources(archive)
    heads,info = native_joint(chain,toolchain,compiler,groups)
    info["measurement"].update(timed(groups["pooled"],x,y))
    info["fits"] = {k:bound(t,heads[k],old[k]) for k,t in groups.items()}
    frozen = json.loads((HERE/"pair_results.json").read_bytes())
    info["panels"] = {}
    for teacher in ("o4","gpt"):
        episodes,_ = read_target(folder,teacher)
        views,target,_,_ = aligned(episodes)
        features = views["agent"]
        detail = {}
        for key,t in groups.items():
            w = heads[key]
            ref = np.array(old[key])
            a,b = features@ref.T, features@w
            require(int((a[np.arange(len(target)),target]>a[np.arange(len(target)),1-target]).sum())
                    ==frozen["panels"][teacher][key]["joint"]["hit"],"frozen comparison")
            flip = np.sign(a[:,0]-a[:,1])!=np.sign(b[:,0]-b[:,1])
            base = guaranteed(features,t,w,False)
            tight = guaranteed(features,t,w,True)
            m = score(binary,features,target,w.T)
            detail[key] = dict(m,flips=int(flip.sum()),prior_hit=frozen["panels"][teacher][key]["joint"]["hit"],
                               direct=int(base.sum()),tight=int(tight.sum()),
                               observed_conflicts=int(((base|tight)&flip).sum()),
                               largest_gap_q24=int(np.abs(a-b).max()))
        info["panels"][teacher] = detail
    return info


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
