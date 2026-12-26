"""Check integer optimality with an independently enumerated neighbourhood."""
from itertools import product
import json
from pathlib import Path
from statistics import median
import struct
import sys
from tempfile import TemporaryDirectory

import numpy as np

from prefix import Q, root
from transfer_domain.score import read_target
from transfer_domain.visibility import aligned
from .pairs import HERE, require, reference, fixtures, frame, invoke
from .study_pair import blocks, normal, models, score


def exhaustive(c,r):
    w = reference(c,r)
    h,rhs = normal(c)
    h = h.astype(np.int64)+(r-4)*np.eye(2,dtype=np.int64)
    rhs = rhs.astype(np.int64)
    # Evaluate local objective *differences* to avoid overflowing a full squared norm.
    base = w.transpose(1,0,2)
    grad = h@base-Q*rhs
    # Prefer no correction, then intercept only, then slope only.
    first = [(0,0),(-1,0),(1,0),(0,-1),(0,1)]
    options = first+[d for d in product(range(-3,4),repeat=2) if d not in first]
    mat = np.array(options)
    linear = 2*np.einsum("ki,mia->kma",mat,grad)
    cost = linear+np.einsum("ki,mij,kj->km",mat,h,mat)[:,:,None]
    index = cost.argmin(axis=0)
    require(index.max()<5,"not a single move")
    best = cost.min(axis=0)
    update = mat[index].transpose(2,0,1)
    return w+update,dict(bias=int((update[0]!=0).sum()),weight=int((update[1]!=0).sum()),
                         ties=int(((cost==best).sum(axis=0)>1).sum()),gain=int(-best.sum()))


def panel(groups):
    trial,stats = {},{}
    def add(k,raw,cap):
        _,n,a,r = struct.unpack("<4sIII",raw[:16])
        c = np.frombuffer(raw[16:],dtype="<u4").astype(np.int64).reshape(2,n,a)
        optimal,stat = exhaustive(c,r)
        trial[k] = b"HGI1"+raw[4:],cap,0,optimal.astype("<i4").tobytes()
        stats[k] = stat
    for k,(raw,cap,status,out) in fixtures(groups).items():
        if status:
            trial[k] = (b"HGI1"+raw[4:] if raw.startswith(b"HPC1") else raw),cap,status,out
        else:
            add(k,raw,cap)
    tab = np.array(list(product(range(7),repeat=4))).reshape(-1,2,2).transpose(1,0,2)
    for r in (1,4,65535):
        for start in range(0,tab.shape[1],64):
            c = tab[:,start:start+64]
            add(f"small-{r}-{start}",frame(c,r),c.size*4)
    trial["old-header"] = frame(groups["pooled"],4),1024,100,b""
    return trial,stats


def native_grid(chain,toolchain,compiler,groups):
    sys.path.insert(0,str(chain/"qualification/trajectory-useful-learning"))
    import hia_residual_probe as loader
    import hia_full_residual_probe as probe
    _,cc,meta = loader.pinned_source(chain,toolchain.resolve(),compiler)
    source = (HERE/"grid.hepta").read_bytes()
    trial,stats = panel(groups)
    with TemporaryDirectory() as d:
        lib,build = loader.build_kernel(source,cc,Path(d))
        digest = build["artifact_sha256"]
        require(not build["fallback_used"] and not build["python_emitter_used"],"native only")
        output,_ = invoke(probe,lib,digest,trial)
        repeated = {str(i):trial["pooled"] for i in range(51)}
        _,times = invoke(probe,lib,digest,repeated)
    info = dict(native=build,source=probe.digest(source),compiler=meta["compiler_sha256"],
                tests=len(trial),valid=len(stats),rejections=len(trial)-len(stats),
                coefficients=sum(len(b)//4 for b in output.values()),regions=7**4*3,
                cases=root([[k,probe.digest(v[0]),v[1],v[2],probe.digest(output[k])]
                            for k,v in trial.items()]),
                corrections={k:stats[k] for k in groups if not k.startswith("removed_")},
                all_cases={metric:sum(x[metric] for x in stats.values())
                           for metric in ("bias","weight","gain","ties")},
                time_ns=times[1:],median_ns=median(times[1:]))
    data = {k:np.frombuffer(output[k],dtype="<i4").reshape(c.shape).astype(np.int64)
            for k,c in groups.items()}
    return info,data


def evaluate(chain,toolchain,compiler,archive,folder,binary):
    groups,full,_,_ = blocks(archive)
    info,data = native_grid(chain,toolchain,compiler,groups)
    for k,v in data.items():
        if k.startswith("removed_"):
            require(np.array_equal(v,data[k.replace("removed_","no_")]),"refit")
    frozen = json.loads((HERE/"pair_results.json").read_bytes())
    info["panels"] = {}
    for teacher in ("o4","gpt"):
        eps,_ = read_target(folder,teacher)
        views,y,_,_ = aligned(eps)
        x = views["agent"]
        detail = {}
        for key in full:
            c = groups[key]
            stat = info["corrections"][key]
            require(stat["gain"]==frozen["grid"][key]["loss_gap_units"],"loss identity")
            old = models(c,reference(c,4),None)["independent"]
            new = models(c,data[key],None)["independent"]
            a,b = x@old.sum(axis=0).T,x@new.sum(axis=0).T
            changed = int((np.sign(a[:,0]-a[:,1])!=np.sign(b[:,0]-b[:,1])).sum())
            require(int((a[np.arange(len(y)),y]>a[np.arange(len(y)),1-y]).sum())==
                    frozen["panels"][teacher][key]["independent"]["hit"],"baseline")
            detail[key] = dict(flips=changed,largest_q24_change=int(np.abs(a-b).max()),
                               **score(binary,x,y,new))
        info["panels"][teacher] = detail
    return info


if __name__=="__main__":
    print(json.dumps(evaluate(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
