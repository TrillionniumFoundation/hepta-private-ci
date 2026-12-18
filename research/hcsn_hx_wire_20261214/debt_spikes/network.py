"""Reproduce a multi-width example and show that tiny source perturbations matter."""
import sys
sys.dont_write_bytecode = True
import os
for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[key] = "1"
from continuous import HERE
sys.path.insert(0,str(HERE.parent/"debt_put"))
import numpy as np
import json
from solution import contract, PANELS, pair


def run(pulse, noise, *, total=1024, cut=640):
    # Direct formulas, with the resting value evaluated at the same batch shape.
    widths = [1,7,11,13,17]
    rng = np.random.default_rng(374)
    offsets = np.cumsum([0]+widths)
    groups = [slice(k,l) for k,l in zip(offsets[:-1],offsets[1:])]
    x = np.full(sum(widths),.32)
    u = np.zeros_like(x)
    m = np.zeros_like(x)
    h,q = contract(**PANELS["A"])
    c0,p0 = pair(h,q,x)[:2]
    gains = np.full_like(x,.65)
    gains[0]=1.8
    events = [[] for _ in x]
    state=[]
    for t in range(1,total+1):
        bias = np.zeros_like(x)
        if t==1:
            bias[0]=pulse
        for j,(prev,now) in enumerate(zip(groups,groups[1:])):
            mat = rng.uniform(.01,1.,(widths[j+1],widths[j]))
            mat *= rng.uniform(1.951,2.049,(widths[j+1],1))/mat.sum(1,keepdims=True)
            if j!=0 or t<=cut:
                bias[now]=.171*np.tanh(mat@m[prev])
        c,p = pair(h,q,x)[:2]
        regen = gains*(p-p0)
        perturb = rng.uniform(-noise,noise,(3,len(x)))
        nx = x+.38*(.32-x-.8*(c-c0)-regen+u)+bias+perturb[0]
        u = u+.152*(regen-u)+perturb[1]
        m = .35*m+2.6*(nx-.32)+perturb[2]
        for j in np.flatnonzero((x>0)&(nx<=0)):
            events[j].append(t)
        x = nx
        if t in (15,16,17,18,19,20,21,38,cut,cut+195,total):
            state.append(dict(t=t,range_by_layer=[[float(x[g].min()),float(x[g].max())]
                                                   for g in groups]))
    by_layer = []
    for j,g in enumerate(groups):
        down = events[g]
        first = [a[0] for a in down if a]
        count = [sum(t<=cut for t in a) for a in down]
        post = [t-cut for a in down for t in a if t>cut]
        if j:
            limit = [None,21,73,133,195][j]
            assert all(t<limit for t in post)
        by_layer.append(dict(first=[min(first),max(first)] if first else None,
                             before_cut=[min(count),max(count)],last_after_cut=max(post,default=None)))
    return dict(pulse=pulse,error_bound=noise,cut=cut,total=total,widths=widths,
                layers=by_layer,states=state)


if __name__=="__main__":
    runs=[run(.03,8e-8),run(0.,0.,total=256,cut=256),run(1e-10,0.,total=256,cut=256)]
    for r in runs:
        print(r["layers"])
    assert all(v["first"] is None for v in runs[1]["layers"])
    assert all(v["first"] for v in runs[2]["layers"])
    (HERE/"network.json").write_text(json.dumps(runs,allow_nan=False,separators=(",",":"))+"\n")
