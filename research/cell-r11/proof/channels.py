"""Necessary communication width for a schedule selected through a single finite channel."""
from info import *


def compact(table, workers, kind):
    """Unique outcome tuples, inverse map for every schedule."""
    # Repeatedly computing the linear score for 65,536 schedules is unnecessary.
    rows = []
    ids = []
    size = 0
    for p in workers:
        keys = p.astype(np.uint32) @ np.array([1,256,65536], dtype=np.uint32)
        if kind=="paired_controls":
            labels = np.ascontiguousarray(np.column_stack([keys,keys[INDEX & ONLY_TOP],
                                                         keys[INDEX & ONLY_JUDGE]]))
            keys = labels.view("V12").ravel()
        _,first,back = np.unique(keys,return_index=True,return_inverse=True)
        z = values(table,p[first])
        v = z - values(table,p[[0]])
        if kind=="all_controls":
            v = np.column_stack([v, z-values(table,p[[ONLY_TOP]]),z-values(table,p[[ONLY_JUDGE]])])
        if kind=="paired_controls":
            v = np.column_stack([v,z-values(table,p[first & ONLY_TOP]),z-values(table,p[first & ONLY_JUDGE])])
        rows.append(v+1-DELTA)
        ids.append(back+size)
        size += len(first)
    return np.vstack(rows),np.stack(ids).astype(np.int32)


def discover(raw,ids):
    """A polyhedral relaxation of the K-codeword problem; generate cuts from violated subsets."""
    from scipy.optimize import linprog
    n=len(ids)
    V = raw/DELTA
    d=V.shape[1]
    objective = np.r_[np.ones(n),np.zeros(d)]
    best = 0.
    cuts = [np.r_[-np.ones(n),V[ids[:,0]].sum(axis=0)]]
    for step in range(400):
        fit = linprog(objective,A_ub=np.stack(cuts),b_ub=np.ones(len(cuts)),
                      bounds=[(-50.,50.)]*n+[(0.,20.)]*d,method="highs")
        assert fit.success
        h = fit.x[:n]
        lam = fit.x[n:]
        a = (V@lam)[ids]-h[:,None]
        sums = np.maximum(0.,a).sum(axis=0)
        ratio = -h.sum()/max(sums.max(),1.)
        if ratio > best:
            best = ratio
            direction = lam/lam.sum()
            best_v = (h/lam.sum(),direction)
        if step%20==0:
            print(step,len(cuts),-fit.fun,best,flush=True)
        if sums.max() <= 1.+1.e-7:
            break
        chosen = np.argpartition(sums,-100)[-100:]
        # Many schedules share the same worker outcomes. Avoid duplicate constraints.
        pick = np.unique(np.where(a[:,chosen]>0,ids[:,chosen]+1,0).T,axis=0,return_index=True)[1]
        for index in chosen[pick]:
            if sums[index] > 1.+1.e-7:
                section = a[:,index] > 0
                cuts.append(np.r_[-section.astype(float), V[ids[section,index]].sum(axis=0)])
    r,weights=best_v
    dual=np.rint(weights*Q).astype(np.int64)
    dual[np.argmax(dual)] += Q-dual.sum()
    return np.rint(r*DELTA).astype(int).tolist(),dual.tolist()


def check(A,r):
    assert len(r)==len(A) and all(type(x)==int for x in r)
    assert (int(np.abs(A).max()) + max(map(abs,r))*Q)*len(r) < 2**63
    y = np.maximum(0,A-np.array(r,dtype=np.int64)[:,None]*Q)
    c = int(y.sum(axis=0).max())
    numerator = -sum(r)*Q
    assert c>0 and numerator>0
    return dict(threshold_numerator=numerator,max_column=c,required=ceildiv(numerator,c))


def main():
    data = np.load("v10_inputs.npz")
    table = payoffs(data)
    workers = np.load("workers.npz")["workers"]
    results = []
    for kind in ["both","all_controls","paired_controls"]:
        raw, ids = compact(table,workers,kind)
        print(kind,raw.shape,flush=True)
        r,dual = discover(raw,ids)
        A = project(dual, workers, table, kind)
        assert np.array_equal((raw@dual)[ids],A)
        value = check(A,r)
        print(kind,value,flush=True)
        results.append(dict(kind=kind,dual=dual,r=r,**value))
        Path("channels.json").write_text(json.dumps(results,indent=2)+"\n")


if __name__=="__main__":
    main()
