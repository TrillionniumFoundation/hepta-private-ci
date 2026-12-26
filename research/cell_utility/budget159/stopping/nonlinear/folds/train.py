"""Five cyclic task splits, with separate causal designs and matched full BP."""
from collections import Counter
import json
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns, process_time_ns
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if __package__:
    from ..greedy.sequence import stepwise, fit
    from ..memory.history import expand
    from ..interaction import pairs, readout
    from ..replay import check, sha, verified, write
else:
    sys.path[:0] = list(map(str,(ROOT,ROOT/"greedy",ROOT/"memory",ROOT/"paths")))
    from history import expand
    from interaction import pairs, readout
    from replay import check, sha, verified, write
    from sequence import stepwise, fit

ARMS = ("bp65","bp130","direct65","lift","temporal","frozen","prior")
BP = ("bp65","bp130")


def tick():
    return np.array([perf_counter_ns(),process_time_ns()],dtype=np.int64)


def digest(params):
    return [sha256(a.tobytes()).hexdigest() for a in params]


def assignment(n,k):
    if n<5 or k not in range(5):
        raise ValueError("split")
    block = np.repeat(np.arange(5),np.diff(np.arange(6)*n//5))
    return np.where(block==(4+k)%5,2,np.where(block==(3+k)%5,1,0))


def subset(raw,n,k):
    from compact import batch, features
    phase = assignment(n,k)[raw.group]
    train = raw.subset((phase==0)&(raw.source<3)&raw.success)
    dev = raw.subset((phase==1)&(raw.source<3))
    ids = features(train.subset(train.source<2))
    check(not set(train.group)&set(dev.group), "task overlap")
    return ids,batch(train,ids),batch(dev,ids)


def design(data,arm):
    return expand(data, "none" if arm in ("bp65","direct65") else "previous")


def projection(raw,y):
    # Move the actual constant (index 64) to the end for candidate enumeration.
    # The previous bias is informative at the start of a trial and may be selected.
    check(raw.shape[1]==130 and raw[:,64].all(), "missing present bias")
    perm = [*range(64),*range(65,130),64]
    ids,z = pairs(raw[:,perm])
    trace = stepwise(raw.astype(float),y,z,4,64)
    u = np.zeros((130,64))
    edges = []
    for col,(idx,_) in enumerate(trace):
        a,b = (perm[j] for j in ids[idx])
        u[a,col] = u[b,col] = 1
        u[64,col] = -1
        edges.append([a,b])
    check(len(edges)==64, "insufficient candidates")
    counts = Counter("now" if b<65 else "past" if a>64 else "cross" for a,b in edges)
    return u, {"pairs":edges,"types":dict(counts),"candidates":len(ids)}


def candidates(data,arm):
    from optimizers import adam_steps, loss_grad
    if arm=="direct65":
        params,_ = fit(data)
        yield 1,params,{}
        return
    raw = design(data,arm)
    x = raw.astype(float)
    y = np.eye(data.actions)[data.y]
    old = data.teacher<2
    if arm in BP:
        a,b = x[old],y[old]
        w = np.linalg.solve(a.T@a+4*np.eye(x.shape[1]),a.T@b)
        u = np.random.default_rng(528).normal(0,.1,(len(w),64))
        initial = [w,u,np.zeros((64,data.actions))]
        for j,params in adam_steps(initial,lambda p: loss_grad(x,y,p)[1]):
            yield j,params,{}
        return
    if arm=="lift":
        base,_ = fit(data)
        u,info = np.pad(base[1],((0,65),(0,0))),{}
    elif arm in ("frozen","prior"):
        u,info = projection(raw[old],y[old])
        if arm=="prior":
            x,y = x[old],y[old]
    else:
        check(arm=="temporal","unknown model")
        u,info = projection(raw,y)
    yield 1,readout(x,y,u,4),info


def train(data,dev,arm):
    from optimizers import infer
    from compact import score
    x = design(dev,arm)
    scores, snapshots, times = {}, {}, {}
    cum = np.zeros(2,np.int64)
    start = tick()
    for k,params,meta in candidates(data,arm):
        cum += tick()-start
        times[k] = cum.tolist()
        snapshots[k] = [p.copy() for p in params]
        scores[str(k)] = score(dev,infer(x,params))
        start = tick()
    best = max(times,key=lambda j:scores[str(j)]["old"]+scores[str(j)]["new"])
    chosen = snapshots[best]
    row = dict(digest=digest(chosen), step=best, dev=scores, shape=[list(p.shape) for p in chosen],
               **meta)
    return row,chosen,{"selected":times[best],"all":cum.tolist()}


def append_check(data,prior,updated):
    from compact import q24,rls_block
    mask = data.teacher==2
    base,extra = data.subset(~mask),data.subset(mask)
    check(np.array_equal(prior[1],updated[1]), "projection difference")
    u = prior[1]

    def design_matrix(q):
        x = design(q,"frozen").astype(float)
        return np.column_stack((x,np.maximum(x@u,0)))

    def moments(z,t):
        return z.T@z,z.T@np.eye(data.actions)[t]

    def solve(g,b):
        return np.linalg.solve(g+4*np.eye(len(g)),b)

    a = design_matrix(base)
    g,b = moments(a,base.y)
    w = np.vstack((prior[0],prior[2]))
    check(np.array_equal(w,solve(g,b)), "old fit")
    start = tick()
    z = design_matrix(extra)
    dg,db = moments(z,extra.y)
    merged = solve(g+dg,b+db)
    merge_ns = (tick()-start).tolist()
    check(np.array_equal(merged,np.vstack((updated[0],updated[2]))),"distributed pooled weights")
    direct_g,direct_b = moments(design_matrix(data),data.y)
    check(np.array_equal(direct_g,g+dg) and np.array_equal(direct_b,b+db), "pooled statistics")
    check(np.array_equal(solve(direct_g-dg,direct_b-db),w), "withdrawal")
    start = tick()
    inv = np.linalg.inv(g+4*np.eye(len(g)))
    r = w
    trials = 0
    for sl in extra.blocks():
        inv,r = rls_block(inv,r,z[sl],extra.y[sl])
        trials += 1
    rls_ns = (tick()-start).tolist()
    drift = float(np.max(np.abs(merged-r)))
    check(drift<1e-8,"recursive solve")
    return dict(rows=len(z),trials=trials,drift=drift,ticks=int((q24(merged)!=q24(r)).sum()),
                summary=digest([dg,db]),bytes_int64=8*(len(g)*(len(g)+1)//2+db.size)), dict(
                    aggregate_with_features=merge_ns,rls_from_features=rls_ns)


def split_count(root,dom):
    files = json.loads((root/"pinned/sources.json").read_bytes())["objects"]
    counts = []
    for file in files:
        if "_"+dom+"_" in file["name"]:
            counts.append(len(json.loads((root/"taudata"/file["name"]).read_bytes())["tasks"]))
    check(len(counts)==4 and len(set(counts))==1,"task count")
    return counts[0]


def load_data(root,dom):
    from prefix import load
    t = tick()
    n = split_count(root,dom)
    all_rows = load(root/"taudata",dom,("train","dev","score"))
    check(set(map(int,all_rows.group))==set(range(n)), "absent task")
    check(np.array_equal(assignment(n,0)[all_rows.group],
                         np.array([{"train":0,"dev":1,"score":2}[s] for s in all_rows.phase])),
          "original split")
    return all_rows,n,(tick()-t).tolist()


def run_split(raw,n,k,dom,reference,repeat):
    t = tick()
    cols,data,dev = subset(raw,n,k)
    timing = {"prepare":(tick()-t).tolist(),"passes":[]}
    spec = dict(columns=cols,train=len(data.y),dev=len(dev.y),arms={})
    fits = {}
    for j in range(repeat):
        trial = {}
        for arm in ARMS if (k+j)%2==0 else ARMS[::-1]:
            row,params,meter = train(data,dev,arm)
            check(row==spec["arms"].setdefault(arm,row), "deterministic fits")
            fits[arm] = params
            trial[arm] = meter
        extra,trial["append"] = append_check(data,fits["prior"],fits["frozen"])
        check(extra==spec.setdefault("append",extra), "repeated update")
        timing["passes"].append(trial)
    rows = spec["arms"]
    check(rows["temporal"]["shape"]==rows["bp130"]["shape"],"matched architecture")
    if k==0:
        original = json.loads((ROOT/"memory/memory.json").read_bytes())["selections"][dom]
        for arm,key in (("direct65","none"),("lift","previous")):
            check(rows[arm]["digest"]==original[key]["digest"],"reference direct")
        known = reference["methods"]["full_bp"]["selected"]
        check(rows["bp65"]["step"]==known and rows["bp65"]["digest"]==
              [reference["digest"][f"full_bp_{known}_{i}"] for i in range(3)],"reference bp")
    return spec,timing,fits


def sources():
    files = ("PLAN.md","train.py","test_train.py","../inputs.json",
             "../greedy/sequence.py","../memory/history.py","../memory/memory.json",
             "../replay.py","../interaction.py")
    return {p:sha(HERE/p) for p in files}


def main(root):
    ref = verified(root)
    from prefix import DOMAINS
    record = {"files":sources(),"numpy":np.__version__}
    clock = {}
    for dom in DOMAINS:
        raw,n,load = load_data(root,dom)
        record[dom] = []
        clock[dom] = {"load":load,"splits":[]}
        for k in range(5):
            row,measure,_ = run_split(raw,n,k,dom,ref[dom],2)
            record[dom].append(row)
            clock[dom]["splits"].append(measure)
            print(dom,k,row["train"],row["arms"]["temporal"]["types"],row["append"]["ticks"],flush=True)
    write(root/"folds.json",record)
    clock["selection"] = sha(root/"folds.json")
    write(root/"folds_time.json",clock)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
