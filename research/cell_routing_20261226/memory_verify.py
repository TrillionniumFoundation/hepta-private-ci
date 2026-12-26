"""Independent reconstruction of forward, reverse and deletion candidates on each split."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from edit_input import dataset,projected
from edit_verify import ONE,rounded
from prefix import HERE,require
from talk_eval import score
from talk_stream import spread

KEYS = ("first","rebuilt","joint","recent","preserve","rev_recent","rev_preserve","rounded",
        "subtract_joint","subtract_recent","subtract_preserve")
FILES = ("memory.rs","memory_verify.py","memory_install.py","EDIT_MEMORY_PLAN.md","edit_input.py",
         "edit_verify.py","edit_results.json","mentor_probe.rs")


def operator(u):
    s = u@u.T
    return np.linalg.solve(s,u).T


def solutions(a,b,ya,yb):
    both = np.vstack((a,b))
    ia,ib,ij = map(operator,(a,b,both))
    first,alone = ia@ya,ib@yb
    joint = ij@np.concatenate([ya,yb])
    recent = first+ib@(yb-b@first)
    backward = alone+ia@(ya-a@alone)
    keep = first+ij@np.concatenate([np.zeros(len(a)),yb-b@first])
    reverse = alone+ij@np.concatenate([ya-a@alone,np.zeros(len(b))])
    q = np.rint(ONE*first)/ONE
    coarse = q+ij@np.concatenate([np.zeros(len(a)),yb-b@q])
    leakage = ib@(b@first)
    require(np.max(abs(recent-first-alone+leakage))<1e-10,"subtraction identity")
    return np.stack([first,alone,joint,recent,keep,backward,reverse,coarse,
                     joint-first,recent-first,keep-first])


def cases(rows,public_root):
    x,y,g,orders = dataset(public_root)
    u = np.column_stack([projected(x,256),np.ones(len(g),dtype=np.int64)])
    for i,(trial,order) in enumerate(zip(rows,orders,strict=True)):
        require("Ok" in trial and trial["Ok"]["index"]==i,"native refusal or wrong trial")
        info = trial["Ok"]
        a,b = [np.concatenate([np.flatnonzero(g==v) for v in part]) for part in (order[:8],order[8:32])]
        c = ~np.isin(g,order[:32])
        require(len(a)+len(b)+int(c.sum())==230 and len(np.unique(g[c]))==46,"blocks")
        n = len(a)+len(b)
        require(info["ranks"]==[len(a),len(b),n,len(b),n,len(a),n,n],"rank")
        bits = np.array(info["decisions"])
        require(bits.shape==(len(y),) and (bits>=0).all() and (bits<2**len(KEYS)).all(),"actions")
        actions = (bits[None,:]&(1<<np.arange(len(KEYS)))[:,None])!=0
        params = solutions(u[a],u[b],y[a]-.5,y[b]-.5)
        repro = np.stack([rounded(u,v) for v in params])
        require(np.array_equal(actions,repro),"Q24 decision")
        eps = []
        for key,j in (("distance_joint",2),("distance_rebuilt",1)):
            expected = np.sqrt(2)*np.linalg.norm(params-params[j],axis=1)
            eps.append(max(abs(expected-info[key])))
        for key,idx in (("drift_first",a),("drift_second",b)):
            expected = np.max(abs(params@u[idx].T-(y[idx]-.5)),axis=1)
            eps.append(max(abs(expected-info[key])))
        origin = np.stack([np.zeros(u.shape[1])]*3+[params[0],params[0],params[1],params[1],
                         np.rint(ONE*params[0])/ONE])
        moves = np.sqrt(2)*np.linalg.norm(params[:8]-origin,axis=1)
        eps.append(max(abs(moves-info["jumps"])))
        require(max(eps)<1e-9 and max(info["jumps"])<=8 and max(info["residuals"])<1e-9,"geometry")
        per = {}
        for j,k in enumerate(KEYS):
            p = actions[j]
            r = score(p[c],y[c],g[c])
            per[k] = dict(first_errors=int((p[a]!=y[a]).sum()),second_errors=int((p[b]!=y[b]).sum()),
                later_false=r[0],later_miss=r[1],later_balanced=r[2],later_perfect=r[3],
                all_vs_rebuilt=int((p!=actions[1]).sum()),later_vs_rebuilt=int((p[c]!=actions[1,c]).sum()),
                all_vs_joint=int((p!=actions[2]).sum()),later_vs_joint=int((p[c]!=actions[2,c]).sum()),
                earlier_vs_first=int((p[a]!=actions[0,a]).sum()),
                d_joint=info["distance_joint"][j],d_rebuilt=info["distance_rebuilt"][j],
                first_max_error=info["drift_first"][j],second_max_error=info["drift_second"][j])
            if j<8:
                per[k]["jump"] = info["jumps"][j]
                per[k]["residual"] = info["residuals"][j]
        yield per,float(max(eps))


def main(root,raw):
    data = raw.read_bytes()
    rows = json.loads(data)
    samples,err = zip(*cases(rows,root))
    summary = {}
    for k in KEYS:
        summary[k] = {}
        for name in samples[0][k]:
            vals = [b[k][name] for b in samples]
            summary[k][name] = {**spread(vals),"positive":sum(v>0 for v in vals)}
    prior = json.loads((HERE/"edit_results.json").read_bytes())["panels"]["256_32"]["scores"]["edit"]
    require(summary["joint"]["later_balanced"]["mean"]==prior["balanced"]["mean"],"published joint")
    report = dict(trials=len(samples),native_calls=8*len(samples),heads=len(KEYS),
                  native_sha256=sha256(data).hexdigest(),max_check_error=max(err),
                  files={k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES},
                  metrics=summary)
    print(json.dumps(report,sort_keys=True,indent=2))


if __name__=="__main__":
    main(*(Path(v) for v in sys.argv[1:]))
