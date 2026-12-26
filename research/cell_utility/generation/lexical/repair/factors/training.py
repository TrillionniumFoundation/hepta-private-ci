"""Two independent local training samples with measured, matched intervention budgets."""
import hashlib
import json
from math import prod
from pathlib import Path
import sys
from time import process_time_ns as clock

import numpy as np
import torch

from ....data import require
from ..simulator import Local,classes,inventory
from .. import fit
from .model import errors,consensus,transport

HERE = Path(__file__).resolve().parent
LAYOUTS = ("GC","CG","GG","CC","UU","UV")
CAPS = (10,16,24,32)
REPEATS = 32
PAIRS = tuple(m for m in fit.MASKS if m.bit_count()<=2)
LOC = {m:i for i,m in enumerate(PAIRS)}
SYNTHETIC = fit.dictionary(np.array([[bool(i&(1<<j)) for j in range(8)] for i in range(256)]))


def explore(users):
    require(len(PAIRS)==46,"mask inventory")
    x,success = [],[]
    for user in users:
        x.append(user.read())
        rows = []
        for m in PAIRS:
            u = user.copy()
            for a in fit.SUBSETS[m]:
                u.request(a)
            rows.append(u.available())
        success.append(rows)
    return np.array(x,bool),np.array(success,bool)


def draw(seed,reports):
    rng = np.random.default_rng(seed)
    groups = rng.permutation(82).reshape(2,41)
    u,v = rng.permutation(512),rng.permutation(512)
    def order(weight,random):
        return sorted(PAIRS,key=lambda m:(m.bit_count(),
                      -prod(weight[i] for i in fit.SUBSETS[m]),int(random[m])))
    plans = {"U":order([1]*9,u),"V":order([1]*9,v)}
    for k,source in (("G","gpt"),("C","claude")):
        plans[k] = order([1+n for n in reports[source]["counts"]],u)
    return groups,plans


def local(x,success,group,prefix):
    """Access feedback only for the prescribed prefix on this endpoint."""
    ordered = np.array(sorted(prefix,key=lambda m:(m.bit_count(),m)))
    subset = success[np.ix_(group,[LOC[m] for m in ordered])]
    use = subset.any(axis=1)
    labels = ordered[subset[use].argmax(axis=1)]
    rows = x[group[use]]
    return rows,labels,transport(errors(rows,labels))


def budget(n,cap):
    return dict(reads=5*n,writes=n*(9+2*(cap-10)),checks=n*cap,requests=n*(3*cap-6))


def summarize(raw):
    return dict(mean=float(np.mean(raw)),low=int(min(raw)),high=int(max(raw)))


def training(x,success,reports):
    models = {}
    record = hashlib.sha256()
    def pin(array):
        record.update(np.ascontiguousarray(array).tobytes())
    pin(x)
    pin(success)
    stats = {}
    for cap in CAPS:
        for layout in LAYOUTS:
            rows = []
            for r in range(REPEATS):
                groups,plans = draw(24123300+r,reports)
                aa,bb = [local(x,success,part,plans[k][:cap]) for part,k in zip(groups,layout)]
                ax,ay,a = aa
                bx,by,b = bb
                pooled_x,pooled_y = np.vstack((ax,bx)),np.concatenate((ay,by))
                require(np.array_equal(a+b,errors(pooled_x,pooled_y)),"pooled equality")
                require(np.array_equal((a==0)&(b==0),a+b==0),"intersection")
                pin(a)
                pin(b)
                net = None
                if r==0 and len(pooled_y):
                    net,layers = fit.neural(pooled_x,fit.BITS[pooled_y])
                    for layer in layers:
                        pin(layer)
                live = ((a+b)==0).sum(axis=1)
                sufficient = consensus(SYNTHETIC,a+b)>=0
                alone = (consensus(SYNTHETIC,a)>=0)|(consensus(SYNTHETIC,b)>=0)
                rows.append(dict(left=len(ay),right=len(by),success=len(pooled_y),
                                 components=int((live==1).sum()),identified=int((live==1).all()),
                                 unsupported=int((live==0).sum()),certifiable=int(sufficient.sum()),
                                 beyond_both=int((sufficient & ~alone).sum())))
                models[cap,layout,r] = (a,b,net)
            stats[f"{layout}{cap}"] = dict(
                **{k:summarize([item[k] for item in rows]) for k in rows[0]},
                first_success=rows[0]["success"],empty_net=models[cap,layout,0][2] is None)
    return models,dict(digest=record.hexdigest(),trials=stats)


def prepare(repo):
    torch.set_num_threads(1)
    start = clock()
    roster,reports = fit.sources(repo)
    cases,counts = inventory(repo,roster)
    lib = classes(repo)
    users = [Local(lib,c) for c in cases.pop("train")]
    times = dict(input_ns=clock()-start)
    start = clock()
    x,success = explore(users)
    times["explore_ns"] = clock()-start
    start = clock()
    models,report = training(x,success,reports)
    times["train_ns"] = clock()-start
    lock = dict(**report,actual=budget(len(users),len(PAIRS)),groups=counts,sources=reports,
                per_endpoint={str(k):budget(41,k) for k in CAPS},
                combined={str(k):budget(82,k) for k in CAPS},
                pooled_checks=len(models),count_bytes=324,mask_bytes=42)
    return lock,times,(models,lib,cases)


if __name__=="__main__":
    output,times,_ = prepare(Path(sys.argv[1]))
    print(json.dumps(times,sort_keys=True),file=sys.stderr)
    fit.emit(output)
