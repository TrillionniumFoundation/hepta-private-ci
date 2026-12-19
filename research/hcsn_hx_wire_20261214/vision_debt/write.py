"""Fixed two-tower CCA and sample/feature block edits of a shared affine ridge head."""
from collections import defaultdict
import sys
from time import thread_time

from common import (np, pen, retrieve, edits, SEEDS, TASKS, BRANCHES,
                    branch_context, get_data, aggregate, save)


def prepare(task,args):
    if task=="photo":
        tokens, ids, lookup, grams = args
        n = retrieve.N
        x = retrieve.fixed_visual(tokens)
        text = retrieve.normalized(grams.reshape(len(grams)*5,-1))
        y = text[:5*n].reshape(n,5,-1).mean(1)
        target = text[5*n:]
    else:
        (tokens,pressures),_ = args
        n = pen.N
        x,y = [retrieve.normalized(pen.encode(None,z,"quadratic")) for z in (tokens,pressures)]
        y,target = y[:n], y[n:]
    return tokens, np.column_stack([x,np.ones(len(x))]), y, target


def pooling(task,kind,seed,tokens):
    net = pen.Tower(kind,tokens.shape[-1],seed)
    if task=="photo":
        z = retrieve.features(net,tokens,"hx_time")
    else:
        z = pen.encode(net,tokens,"hx_time")
    return retrieve.normalized(z)


def direct(task,args,kind,seed):
    if task=="photo":
        row,score = retrieve.cca(kind+"_time",seed,*args)
        return row,retrieve.metrics.by_image(score)
    row,matrix = pen.direct(kind+"_time",seed,*args)
    return row,matrix[:,:6]


def add_columns(x,y,z,w,p):
    """Fit the new columns AND the changed old coordinates. Return the block inverse."""
    d = p @ (x.T @ z)
    s = z.T @ (z - x @ d) + edits.LAMBDA*np.eye(z.shape[1])
    np.linalg.cholesky(s)
    r = np.linalg.solve(s,np.eye(len(s)))
    h = r @ (z.T @ (y-x@w))
    a = d @ r
    q = np.block([[r,-a.T],[-a,p+a@d.T]])
    return np.vstack([h,w-d@h]), q, float(np.sum(h*(s@h)))


def drop_columns(weights,inverse,k):
    """Remove the first k columns and refit all retained coordinates."""
    u = inverse[:k,:k]
    b = inverse[k:,:k]
    solve = np.linalg.solve(u,b.T).T
    return weights[k:]-solve@weights[:k], inverse[k:,k:] - solve@b.T


def replay(x,y,z):
    n, d = len(y),z.shape[1]
    if len(x) != n or len(z) != n:
        raise ValueError("training rows only")
    first = n//2
    groups = np.array_split(np.arange(first,n),5)
    raw = np.column_stack([z,x])
    w0,p0 = edits.base(x[:first],y[:first])
    w,p,_ = add_columns(x[:first],y[:first],z[:first],w0,p0)
    stats = defaultdict(float)
    stats["weight"] = stats["inverse"] = 0.
    def compare(w,p,u,q):
        stats["weight"] = max(stats["weight"],edits.error(w,u))
        stats["inverse"] = max(stats["inverse"],edits.error(p,q))
    for sign in (1,-1):
        for ids in groups if sign==1 else reversed(groups):
            start = thread_time()
            w,p = edits.update(w,p,raw[ids],y[ids],sign)
            stats["row_seconds"] += thread_time()-start
            m = int(ids[-1]+1 if sign==1 else ids[0])
            start = thread_time()
            u,q = edits.base(raw[:m],y[:m])
            stats["ref_seconds"] += thread_time()-start
            compare(w,p,u,q)
            if sign==1 and m==n:
                inserted, pinserted = w.copy(),p.copy()
    compare(*drop_columns(w,p,d),w0,p0)
    # Independent route: fit all base rows before exposing the feature block.
    old, inv = edits.base(x,y)
    full, pinv, gain = add_columns(x,y,z,old,inv)
    stats["commute"] = edits.error(full,inserted)
    stats["inverse_commute"] = edits.error(pinv,pinserted)
    stats["objective"] = edits.objective(x,y,old)
    stats["gain"] = gain
    stats["gain_error"] = abs(stats["objective"]-edits.objective(raw,y,full)-gain)
    compare(*drop_columns(full,pinv,d),old,inv)
    compare(full,pinv,*edits.base(raw,y))
    return inserted,full,dict(stats)


def evaluate(task,pred,args):
    if task == "photo":
        return retrieve.metrics.by_image(pred)
    widths = args[1][pen.N:]
    same = np.where(widths[:,None] == widths[None,:],pred,-np.inf)
    return np.column_stack([pen.topk(m) for m in (pred,pred.T,same,same.T)])


def run(task):
    args, info = get_data(task)
    tokens,x,y,target = prepare(task,args)
    n = len(y)
    origin = y.mean(0)
    baseline = edits.predict(x[n:],edits.base(x[:n],y)[0],origin,target)
    base_quality = evaluate(task,baseline,args)
    records=[]
    groups=defaultdict(list)
    cca=defaultdict(list)
    same=defaultdict(list)
    groups["base"].append(base_quality[:,:6])
    if task=="pen":
        same["base"].append(base_quality[:,6:])
    for seed in SEEDS:
        for branch in np.random.default_rng(777+seed).permutation(["old","leak",*BRANCHES]).tolist():
            with branch_context(branch) as kind:
                row,q = direct(task,args,kind,seed)
                z = pooling(task,kind,seed,tokens)
            cca[branch].append(q)
            w,v,stats = replay(x[:n],y,z[:n])
            xt = np.column_stack([z[n:],x[n:]])
            actual = edits.predict(xt,w,origin,target)
            alt = edits.predict(xt,v,origin,target)
            stats["score_max"] = edits.error(actual,alt)
            mat = evaluate(task,actual,args)
            groups[branch].append(mat[:,:6])
            if task=="pen":
                same[branch].append(mat[:,6:])
            records.append(dict(branch=branch,seed=seed,stats=stats,
                                recall=pen.pct(mat),cca=pen.pct(q),cca_time=row["seconds"]))
        print(task,seed,"direct and block updates checked",flush=True)
    out = dict(task=task,data=info,rows=records,regularizer=edits.LAMBDA,
               start_n=n//2,batches=[len(t) for t in np.array_split(np.arange(n//2,n),5)],
               before=x.shape[1],extra=z.shape[1],target=y.shape[1],
               ridge=aggregate(groups),cca=aggregate(cca))
    if same:
        out["same_width"] = aggregate(same)
    for row in records:
        validate_row(row)
    save(out,task+"_write.json")


def validate_row(row):
    stats = row["stats"]
    if not all(0<=stats[k]<1e-8 for k in ("score_max","weight","inverse","commute","inverse_commute","gain_error")):
        raise ValueError("block edit identity")
    if not (0<=stats["gain"]<=stats["objective"]):
        raise ValueError("training loss increased")


if __name__ == "__main__":
    with pen.threadpool_limits(limits=1):
        for task in sys.argv[1:] or TASKS:
            run(task)
