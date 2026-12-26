"""No inference side effects. Stress test the frozen support intersection."""
import json
from pathlib import Path
import sys

import numpy as np

from prefix import DOMAINS,root
from ..score import decide,readout
from .fit import require,controls
from .panels import HERE,others,collect
from .study import scores
from .consensus import workflow,train,predict,by_source,make_context,rates


def point(domain,b,h):
    return (b<=.005)&(h>=-.005) if domain in DOMAINS else (b<0)&(h>=0)


def stats(domain,d,draw):
    b,h = d.mean(axis=0)[:2]
    qs = np.quantile(d[:,0][draw].mean(axis=1),[.025/16,.025,.975,1-.025/16])
    return dict(brier=float(b),hit=float(h),ci=qs[1:3].tolist(),
                adjusted=qs[[0,3]].tolist(),pass95=bool(point(domain,qs[2],h)),
                pass16=bool(point(domain,qs[3],h)),point=bool(point(domain,b,h)))


def groups(ids):
    labels,index = np.unique(ids,return_inverse=True)
    count = np.bincount(index)
    def mean(s):
        return np.column_stack([np.bincount(index,weights=t)/count for t in s.T])
    return labels,index,mean


def ranges(domain,d):
    b,h = d[:,:2].T
    return dict(brier=[float(b.min()),float(b.max())],hit=[float(h.min()),float(h.max())],
                fail=int((~point(domain,b,h)).sum()))


def study(values,q,index,ctx,out,prior):
    panels,draws,parts = {},{},{}
    rng = np.random.default_rng(24122674)
    for name,(domain,(x,y,ids)) in values.items():
        labels,task,mean = groups(ids)
        n = len(labels)
        if domain not in draws:
            draws[domain] = rng.integers(0,n,(12000,n))
        require(draws[domain].shape==(12000,n),"inconsistent task exposure")
        keys = index[name]
        require(np.array_equal(q[keys],x),"inverse indexing")
        prev = ctx[0][keys]
        reference = scores(prev,y)
        ref = mean(reference)
        mask = (x[:,23]==1)
        report = {}
        for k,(z,r) in out.items():
            branch = r[keys]
            diff = mean(scores(z[keys],y))-ref
            rec = stats(domain,diff,draws[domain])
            if k=="previous":
                recorded = prior["panels"][name]["scores"]["success"]
                require(rec["pass95"]==recorded["passed"] and
                    np.allclose(rec["ci"],recorded["delta"]["ci"],rtol=0,atol=1e-14) and
                    int(branch.sum())==recorded["routed"],"single-support drift")
            if k=="primary":
                rec["delete_evaluation"] = ranges(domain,(diff.sum(axis=0)-diff)/(n-1))
                parts[name] = (task,mean,ref)
            changed = decide(z[keys])!=decide(prev)
            rec.update(routes=[int((branch&u).sum()) for u in [~mask,mask]],
                action_changes=int(changed.sum()),tasks_changed=len(set(task[changed])))
            report[k] = rec
        # Uniform sampling without replacement. Expectations are over losses and hits.
        projected = {k:(None,r[keys]) for k,(_,r) in out.items()}
        p = rates(projected,[np.arange(len(y))])
        require(abs(p.sum()-sum(report["primary"]["routes"]))<1e-9,"matched route count")
        baseline = scores(out["previous"][0][keys],y)
        marginal = p[:,None]*baseline+(1-p[:,None])*reference
        report["uniform_expected"] = stats(domain,mean(marginal)-ref,draws[domain])
        panels[name] = dict(domain=domain,rows=len(y),tasks=n,roster=root(labels.tolist()),
            visible=int(mask.sum()),models=report)
    return panels,parts


def erase(values,panels,parts,q,index,ctx,primary,valid,anchor,p0):
    records = {name:[] for name in values}
    base_z,base_r = primary
    base_actions = decide(base_z)
    any_failure = []
    require(set(valid.task)==set(range(76)),"successful workflow tasks")
    for i in range(76):
        pool = train(valid.keep(valid.task!=i),anchor,p0)
        z,r = predict(q,ctx,pool)
        changed = decide(z)!=base_actions
        routed = r!=base_r
        failures = 0
        for name,(domain,(_,y,_)) in values.items():
            keys = index[name]
            task,mean,ref = parts[name]
            b,h,_ = (mean(scores(z[keys],y))-ref).mean(axis=0)
            a,m = changed[keys],routed[keys]
            records[name].append([b,h,int(m.sum()),int(a.sum()),len(set(task[m])),len(set(task[a]))])
            failures += not point(domain,b,h)
        any_failure.append(failures)
    for name,data in records.items():
        d = np.asarray(data)
        rec = ranges(values[name][0],d)
        for col,key in enumerate(("route_rows","action_rows","route_tasks","action_tasks"),2):
            t = d[:,col].astype(int)
            rec[key] = dict(any=int((t!=0).sum()),total=int(t.sum()),worst=int(t.max()))
        panels[name]["models"]["primary"]["delete_training"] = rec
    return dict(training_failures=sum(f>0 for f in any_failure),
                training_max=max(any_failure),tested=len(any_failure))


def run(archive,folder,binary,repo):
    raw,p0,chunks,early,_ = collect(archive,folder)
    anchor = raw.astype(np.int64)
    models,_ = controls(raw,p0,chunks)
    adapted = models["soft"][-1]
    data = workflow(folder,set(early["o4"][2]))
    valid = data.keep(data.valid)
    pool,attempts = [train(v,anchor,p0) for v in [valid,data]]
    prior = json.loads((HERE/"bilateral_results.json").read_bytes())
    for label,arms in [("success",pool),("all",attempts)]:
        require([root(w.anchored.tolist()) for w in arms]==
                [r["anchored"] for r in prior["audit"][label]],"expert drift")
    values = {name:(name if name in DOMAINS else "telecom",p) for name,p in early.items()}
    values.update(others(repo,folder))
    require(len(values)==16,"missing panel")
    blocks = [p[0] for _,p in values.values()]
    q,inv = np.unique(np.vstack(blocks),axis=0,return_inverse=True)
    index = dict(zip(values,np.split(inv.reshape(-1),np.cumsum(list(map(len,blocks)))[:-1])))
    ctx = make_context(q,anchor,p0,chunks,adapted)
    out = predict(q,ctx,pool,by_source(valid))
    out["attempts"] = predict(q,ctx,attempts)
    original = predict(anchor,make_context(anchor,anchor,p0,chunks,adapted),pool)
    require(not original[1].any() and np.array_equal(original[0],anchor@p0),"old drift")
    for head in [p0,adapted]+[w.anchored for w in pool+attempts]:
        require(np.array_equal(readout(binary,[head.T.tolist()],q),q@head),"native drift")
    panels,parts = study(values,q,index,ctx,out,prior)
    check = erase(values,panels,parts,q,index,ctx,out["primary"],valid,anchor,p0)
    check["evaluation_failures"] = sum(v["models"]["primary"]["delete_evaluation"]["fail"]
                                        for v in panels.values())
    counts = {k:{metric:sum(v["models"][k][metric] for v in panels.values())
                 for metric in ["point","pass95","pass16"]} for k in [*out,"uniform_expected"]}
    return dict(counts=counts,panels=panels,deletion=check,rows=len(inv),unique=len(q),
                anchor_rows=len(anchor),primary=counts["primary"]["pass95"]==16,
                stable=check["training_failures"]==0 and check["evaluation_failures"]==0)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2,allow_nan=False))
