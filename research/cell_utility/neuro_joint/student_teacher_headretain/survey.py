"""Screen lower bounds and construct honest pure-readout proposals at each archived version."""
from pathlib import Path
import sys

import numpy as np

from . import core as g

c,m,r,check=g.c,g.m,g.r,g.check


def census(q,d,a,h):
    locked=np.flatnonzero(~(a[:,d!=0]!=0).any(axis=1))
    deficits=h-q@a.T
    broken=deficits[:,locked]>0
    blocked=np.full(len(q),-1,np.int64)
    if len(locked):
        pick=broken.argmax(axis=1)
        blocked=np.where(broken.any(axis=1),locked[pick],-1)
    unique,idx,rev=np.unique(q,axis=0,return_index=True,return_inverse=True)
    packing=g.pack(a,deficits[idx])
    sizes=np.array(list(map(len,packing)))[rev.ravel()]
    rows={tuple(v):i for i,v in enumerate(a.tolist())}
    opposite=[idx for row,idx in rows.items() if tuple(-v for v in row) in rows and any(row)]
    check(not h[opposite].any())
    return dict(versions=len(unique),constraints=len(h),active=g.support(a).tolist(),
        ties=int((a@d==0).sum()),ties_active=g.support(a[a@d==0]).tolist(),
        paired=len(opposite)//2,blocked=int((blocked>=0).sum()),fixed_proof=blocked.tolist(),
        min_lower=int(sizes.min()),max_lower=int(sizes.max()),packing=packing)


def evaluate(q,d,keys,out):
    times={}
    now=c.tick()
    a,h,equal=g.table(keys,d)
    active=g.support(a)
    orders={"forward":active,"reverse":active[::-1],
            "incidence":sorted(active,key=lambda j:(np.count_nonzero(a[:,j]),int(j)))}
    times["setup"]=c.time_since(now)
    now=c.tick()
    facts=census(q,d,a,h)
    times["census"]=c.time_since(now)
    data={}
    for name in g.METHODS:
        now=c.tick()
        if name=="full":
            w=g.direct(q,d)
        elif name=="active":
            w=g.masked(q,d,active)
        elif name=="tied":
            w,level,reset=g.tie_anchor(q,d,a,h)
        elif name in orders:
            w=g.restore(q,data["tied"],a,h,orders[name])
        else:
            check(name=="fewest")
            candidates=np.stack([data[k] for k in g.METHODS[:-1]])
            j=(candidates!=q).sum(axis=2).argmin(axis=0)
            w=candidates[j,np.arange(len(q))]
        data[name]=w
        times[name]=c.time_since(now)
    now=c.tick()
    costs={}
    for name,w in data.items():
        costs[name]=g.description(q,w,a,h)
        out.write(w.astype("<i4").tobytes())
    times["validate_write"]=c.time_since(now)
    return dict(duplicate=equal,statistics=facts,proposals=costs,fallback=int(reset.sum()),
        steps=[int(level.min()),int(level.max())]),times


def run(repo,reference,archive):
    start=c.tick()
    q=r.inputs(reference)
    cases=g.source.b.groups(repo)
    costs=dict(setup=c.time_since(start))
    reports={}
    with archive.open("xb") as sink:
        for mode in m.MODES:
            reports[mode],costs[mode]=evaluate(q,r.direction(mode),r.keys_for(cases,mode),sink)
    digest=g.sha256(archive.read_bytes()).hexdigest()
    costs["total"]=c.time_since(start)
    return dict(files=g.files(),digest=digest,methods=g.METHODS,results=reports),costs


if __name__=="__main__":
    check(len(sys.argv)==5)
    m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
