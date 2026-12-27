"""Synthetic four-corner tests of a structural restriction on pre-sigmoid logits."""
from itertools import combinations,permutations

import numpy as np

from ..graph import BASE,ring
from ..model import check,forward


PAIRS = tuple(combinations(range(8),2))
ORDERS = np.array([(0,*tail) for tail in permutations(range(1,8)) if tail[0]<tail[-1]])
POSITIONS = np.argsort(ORDERS,axis=1)
DISTANCE = np.abs(POSITIONS[:,[i for i,j in PAIRS]]-POSITIONS[:,[j for i,j in PAIRS]])
REACH = np.minimum(DISTANCE,8-DISTANCE)<=2
check(len(ORDERS)==2520 and np.all(REACH.sum(axis=1)==16),"ring count")


def paired_rows(ids,eligible,x,stage,strict):
    # One anchor per dialogue, then a different dialogue as donor. No labels.
    rng = np.random.default_rng([2412840,stage])
    active = np.flatnonzero(eligible[ids])
    keys,first,counts = np.unique(ids[active],return_index=True,return_counts=True)
    check(np.all(np.diff(ids[active])>=0),"dialog order")
    anchors = active[first+rng.integers(0,counts)]
    check(np.array_equal(ids[anchors],keys),"wrong anchor")
    rng = np.random.default_rng([2412840,stage,1+int(strict)])
    groups = {}
    for j in anchors:
        key = x[j,:64].tobytes() if strict else None
        groups.setdefault(key,[]).append(j)
    rows,donors = [],[]
    for group in groups.values():
        if len(group)>1:
            order = rng.permutation(group)
            rows.extend(order)
            donors.extend(np.roll(order,-1))
    rows,donors = np.array(rows),np.array(donors)
    check(len(rows)>0 and (ids[rows]!=ids[donors]).all(),"identity collision")
    if strict:
        check(np.array_equal(x[rows,:64],x[donors,:64]),"structure changed")
    return rows,donors,len(keys)-len(rows)


def swap(x,y,*cols):
    z = x.copy()
    for j in cols:
        z[:,j::8] = y[:,j::8]
    return z


def evaluate(x,y,models):
    """No probabilities or action labels. Use the same fitted coefficients as float64."""
    n = len(x)
    count,changed = 0,0
    def probe(z):
        nonlocal count,changed
        norm = np.linalg.norm(z[:,64:],axis=1)
        changed += int(((norm>1e-6)&(np.abs(norm-1)>1e-6)).sum())
        count += len(z)
        output = []
        for p,g in models:
            raw = np.concatenate([forward(p,z[j:j+512],g)[0] for j in range(0,n,512)])
            output.append(raw)
        return np.array(output).reshape(2,3,n)
    f = probe(x)
    check(changed==0,"baseline lexical norm")
    singles = [probe(swap(x,y,i)) for i in range(8)]
    strengths,gaps,numeric = [],[],[]
    for i,j in PAIRS:
        both = probe(swap(x,y,i,j))
        diff = both-singles[i]-singles[j]+f
        strengths.append((diff[0]**2).mean(axis=1))
        numeric.append(float(np.abs(diff[1]).max()))
        gap = np.mean([np.mean((z[0]-z[1])**2) for z in (f,singles[i],singles[j],both)])
        gaps.append(gap)
    strengths = np.array(strengths).T
    energy = strengths.mean(axis=0)
    check(np.all(energy>=0) and energy.sum()>0,"degenerate teacher")
    max_zero = float(np.max(np.array(numeric)[~REACH[0]]))
    check(max_zero<1e-10,"numeric support violation")
    lower = float(energy[~REACH[0]].sum()/(16*len(PAIRS)))
    check(lower<=np.mean(gaps)+1e-12,"intervention bound violation")
    return dict(energy=energy.tolist(),by_seed=strengths.tolist(),numeric_abs_max=numeric,
                max_missing_contrast=max_zero,lower_bound_numeric=lower,
                actual_mse_numeric=float(np.mean(gaps)),anchors=n,
                synthetic_rows=count-n,nonstandard_norm=changed,
                nonstandard_fraction=float(changed/(count-n)))


def summarize(report,chosen):
    energy = np.array(report["energy"])
    lost = ((~REACH)*energy).sum(axis=1)
    bounds = lost/(16*len(PAIRS))
    rows = {}
    for name,j in chosen.items():
        rows[name] = dict(id=int(j),order=ORDERS[j].tolist(),floor=float(bounds[j]),
                          missed=float(lost[j]/energy.sum()),rank=int(1+(lost<lost[j]).sum()))
    return dict(rings=rows,uniform_floor=float(bounds.mean()),
                uniform_missed=float(lost.mean()/energy.sum()),
                hindsight_min=float(bounds.min()),hindsight_max=float(bounds.max()))


def choose(report):
    energy = np.array(report["energy"])
    missed = ((~REACH)*energy).sum(axis=1)
    return dict(numeric=0,selected=int(np.argmin(missed)),worst=int(np.argmax(missed)))


def pair_probe(data,mask,stage,models):
    result = {}
    for condition in ("aligned","unrestricted"):
        a,b,excluded = paired_rows(data.ids,mask,data.x,stage,condition=="aligned")
        report = evaluate(data.x[a].astype(float),data.x[b].astype(float),models)
        report["unpaired"] = excluded
        result[condition] = report
    return result
