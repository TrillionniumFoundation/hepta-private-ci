"""Lock training inventory, multi-output projection and every single-purpose control."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys

import numpy as np
from threadpoolctl import threadpool_limits

from prefix import DOMAINS,root
from ..amplitude import optimizer as opt,signals as s
from ..profile_edit.train import mark,duration
from . import multi, records

HERE=Path(__file__).parent
FILES=("PLAN.md","fit.py","records.py","multi.py","../../prefix.py","../../inputs.json",
       "../../transfer_domain/freeze.py","../../transfer_domain/visibility.py","../amplitude/signals.py",
       "../amplitude/optimizer.py","../profile_edit/train.py","../adaptive/compare.py","../adaptive/adaptive.rs")
BASE=("reply","role","coarse","now","routed","lag","lag_task","pair","ema","home","hepta")
GATES=("edit","bp")
ARMS=BASE+GATES


def design(view,name):
    v=view["batch"]
    if name=="coarse":
        return opt.augment(view["coarse"])
    if name in ("now","routed"):
        return opt.augment(v.x)
    if name in ("lag","lag_task"):
        return opt.augment(v.previous)
    other={"pair":v.previous,"ema":v.ema,"home":view["home"],"hepta":v.state}
    return np.column_stack((v.x,other[name],np.ones(len(v.x))))


def base(view,tasks,y,name):
    role=view["batch"].x[:,0]
    if name=="reply":
        return np.eye(1,y.shape[1])
    if name=="role":
        return np.stack([y[role==r].sum(axis=0) for r in (0,1)])
    z=design(view,name)
    if name=="routed":
        return np.stack([multi.ridge(z[role==r],y[role==r]) for r in (0,1)])
    w=None
    if name=="lag_task":
        ids,inverse,n=np.unique(tasks,return_inverse=True,return_counts=True)
        w=len(tasks)/(len(ids)*n[inverse])
    return multi.ridge(z,y,w)


def scores(view,name,model):
    role=view["batch"].x[:,0].astype(int)
    if name in GATES:
        return model.logits(view["batch"])
    if name=="role":
        return model[role]
    if name=="reply":
        return np.repeat(model,len(role),axis=0)
    z=design(view,name)
    if name!="routed":
        return z@model
    out=np.empty((len(role),model.shape[2]))
    for r in (0,1):
        out[role==r]=z[role==r]@model[r]
    return out


def digest(name,model):
    arrays=(model.theta,model.w) if name in GATES else (model,)
    h=sha256()
    for item in arrays:
        h.update(np.ascontiguousarray(item,dtype="<f8").tobytes())
    return dict(sha256=h.hexdigest(),scalars=sum(a.size for a in arrays))


def train(folder,binary,domain):
    data=records.read(folder,domain,True)
    options=records.catalog(domain,data)
    ids={t:j for j,t in enumerate(options)}
    labels=np.eye(len(options))[[ids[t] for t in data.labels]]
    graph=s.earlier.edge_map(data.packets)
    view,config=records.channels(binary,data,graph)
    models,measure={},{}
    for name in BASE:
        start=mark()
        model=base(view,data.tasks,labels,name)
        measure[name]=dict(total=duration(start))
        models[name]=model
    for name,solver in (("edit",multi.direct),("bp",multi.backprop)):
        result=solver(view["batch"],labels)
        models[name]=result
        measure[name]=result.info
    s.check(abs(measure["edit"]["initial"]-measure["bp"]["initial"])<1e-7)
    stamp=dict(archive=data.metadata(),choices=len(options),directory=root(options),
               graph=root(graph),states=config,measure=measure,
               models={k:digest(k,v) for k,v in models.items()})
    return data,graph,options,models,stamp


def freeze(folder,binaries):
    start=mark()
    binary=binaries/"adaptive"
    rust=sha256(binary.read_bytes()).hexdigest()
    s.check(rust=="6aa52fc79823154e6c8e41fc6b13354e62fc66e7214b8f26a7ebfc161e995746")
    trials={}
    for domain in DOMAINS:
        print("training",domain,file=sys.stderr,flush=True)
        trials[domain]=train(folder,binary,domain)[-1]
    return dict(domains=trials,rust=rust,elapsed=duration(start),
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                sources={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES})


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(freeze(*map(Path,sys.argv[1:])),sort_keys=True,allow_nan=False,indent=2))
