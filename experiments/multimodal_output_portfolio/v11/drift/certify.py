"""External audit of frozen uniform-history laws and their limited-support oracle."""
from review import (np, Path, json, sys, observed, m, fit, predict, scale, LIMIT,
                    score_batch, residual_bank, PARAM)
from itertools import chain
from tail import M, bounds, scales, F, LEVEL


def lower_for_palette(lo, hi, labels=None):
    """Pairwise exchanges suggest witnesses. All inequalities use integers.

    Relax the frozen weights to a simplex per label, with total mass 1/4.
    A tangent at any feasible rational law bounds all mixtures on this support.
    """
    q = len(hi)
    assert lo.dtype == hi.dtype == np.int64 and lo.shape == hi.shape == (q,q)
    if labels is None:
        assert q == 64
        labels = np.repeat(np.arange(4),16)
    assert len(labels)==q and set(labels)==set(range(4))
    groups = [np.flatnonzero(labels==j) for j in range(4)]
    gram = (lo + hi) / (2*M)
    x = .25/np.bincount(labels)[labels]
    total = 1 << 16
    den = M*total*total
    lower = -den
    upper = 4*den
    for k in range(2500):
        z = np.floor(x * total).astype(np.int64)
        for group in groups:
            remain = total//4-int(z[group].sum())
            assert 0 <= remain <= len(group)
            order = np.argsort(z[group]-total*x[group])
            z[group[order[:remain]]] += 1
        assert z.min() >= 0 and all(z[g].sum()==total//4 for g in groups)
        ub = int((z @ hi) @ z)
        upper = min(upper, ub)
        linear = lo @ z
        lower = max(lower, 2*sum(int(linear[g].min()) for g in groups)*(total//4)-ub)
        assert lower <= upper
        if F(lower,den)>LEVEL or F(upper,den)<=LEVEL:
            break
        grad = gram @ x
        pairs = []
        for group in groups:
            use = group[x[group]>1.e-14]
            i,j = use[grad[use].argmax()], group[grad[group].argmin()]
            pairs.append((grad[i]-grad[j],i,j))
        gap,i,j = max(pairs)
        if gap<1.e-12:
            break
        slope = gram[i,i]+gram[j,j]-2*gram[i,j]
        step = min(x[i],gap/max(1.e-18,slope))
        x[i] -= step
        x[j] += step
    return F(lower,den), F(upper,den)


def classify(lb, ub, lo, hi, labels=None):
    if ub <= LEVEL:
        return "pass"
    if lb <= LEVEL:
        return "border"
    lower, upper = lower_for_palette(lo,hi,labels)
    if lower > LEVEL:
        return "impossible"
    return "reachable" if upper <= LEVEL else "open"


def certificate(out, truth, w, exact):
    original = score_batch(out, truth, w)[:,0]
    boundary = []
    for p, t, value in zip(zip(*out),zip(*truth),original,strict=True):
        lo, hi = bounds(p,t,exact)
        q = len(lo)
        lb, ub = F(int(lo.sum()),M*q*q), F(int(hi.sum()),M*q*q)
        assert float(lb) <= value <= float(ub)
        status = classify(lb,ub,lo,hi)
        boundary.append((status,lb,ub))
    return boundary


def summarize(rows, actors):
    result = dict(n=len(rows))
    for key in ("pass","border","reachable","impossible","open"):
        result[key] = sum(r[0] == key for r in rows)
    result["worst_interval"] = [float(max(r[j] for r in rows)) for j in (1,2)]
    result["people_with_impossible"] = len(set(a for a,r in zip(actors,rows,strict=True)
                                                   if r[0]=="impossible"))
    return result


def audit(bags, both, lock):
    tr = bags[0]
    bank = residual_bank(tr,PARAM)
    w, exact = scale(tr), scales(tr[2])
    actor = np.concatenate([b[0] for b in bags[2:]])
    y = [np.concatenate(g) for g in zip(bags[2][2],bags[3][2],strict=True)]
    results = {}
    for mode, plan in lock["rules"].items():
        seen = both[mode]
        spec = plan["spec"]
        center = fit(tr, seen[0], spec)
        context = list(chain(*seen[2:]))
        rows = []
        for i in range(0,len(actor),8):
            s = slice(i,i+8)
            pred = predict(center, context[s], bank, spec)
            rows.extend(certificate(pred, [t[s] for t in y], w, exact))
        results[mode] = dict(all=summarize(rows,actor),
                             reference=summarize(rows[:133],actor[:133]),
                             additional=summarize(rows[133:],actor[133:]))
    return results


if __name__ == "__main__":
    lock = json.loads(Path(sys.argv[3]).read_text())
    args = list(map(Path,sys.argv[1:3]))
    history = Path(sys.argv[4]) if len(sys.argv) == 5 else None
    bags, both, _, digest = observed(*args, history, lock["history"])
    assert lock["history"] == digest
    print(json.dumps(audit(bags,both,lock), allow_nan=False))
