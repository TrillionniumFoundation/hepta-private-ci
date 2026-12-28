"""Permit only completed fit and validation trials at each calendar cutoff."""
from dataclasses import dataclass
from datetime import datetime

import numpy as np

from ..compact.fields import N, narrow
from ..directions.local import fit as grouped
from ..directions.reduce import slots
from ..policy import Inputs, Panel, archive, empty_audit, fit, panel, split
from ..projection.study import forecast
from ..robust.experiment import assignments
from ..robust.partitions import DOMAINS, receivers
from ..scarce.ownership import allocation, private_packet
from ..selector import check, decode
from .tree import candidates, reduce, roster


SEEDS = (2412426,2412427)
MODES = ("balanced","fit_skew")
LEVELS = ("empty","validation_only","fit_only","alone","low","ready")


def cut(stamp, minutes):
    if not minutes:
        return stamp
    check(minutes in (1,5), "schedule")
    return stamp.replace(minute=stamp.minute-stamp.minute%minutes,second=0,microsecond=0)


@dataclass(frozen=True)
class Entry:
    end: datetime
    source: dict


def ledger(repo):
    raw, orders, sizes = {},{},{}
    for d,name in enumerate(DOMAINS):
        keys, by_trial = archive(repo,name)
        for j,ids in enumerate(split(keys)[:2]):
            sizes[d,j] = len(ids)
            cases = {}
            for t,k in enumerate(ids):
                for h in range(4):
                    event = by_trial[k,h]
                    start,end = (datetime.fromisoformat(event[a]) for a in ("start_time","end_time"))
                    check(start<end, "invalid training clock")
                    cases[t,h] = Entry(end,event)
            raw[d,j] = cases
            for mode in MODES:
                for seed in SEEDS:
                    order, _ = allocation(mode,seed,d,j,len(ids))
                    for i,records in zip(receivers(d),order,strict=True):
                        orders[mode,seed,i,j] = tuple((d,j,t,h) for t,h in records)
        del by_trial
    check(sum(len(q) for q in raw.values())==740, "training total")
    return {(d,j,t,h):v for (d,j),bucket in raw.items() for (t,h),v in bucket.items()}, orders


def eligible(raw, cutoff):
    return {k for k,item in raw.items() if item.end < cutoff}


def release(raw, cutoff, cache):
    # This function is invoked at monotonically increasing snapshot boundaries.
    keys = eligible(raw,cutoff)
    check(cache.keys() <= keys, "cutoff went backwards")
    for k in sorted(keys-cache.keys()):
        event = raw[k]
        check(event.end < cutoff, "premature projection")
        audit = empty_audit()
        original = panel([event.source],audit)
        check(not audit["user_invocations"] and not audit["empty_episodes"], "training projection")
        cache[k] = original
    return {k:cache[k] for k in keys}


def owners(allowed, orders, mode, seed):
    assigned, levels = [],[]
    for i in range(N):
        first, second = [tuple(k for k in orders[mode,seed,i,j] if k in allowed) for j in (0,1)]
        assigned.append((first,second))
    active = sum(bool(a) for a,b in assigned)
    for f,v in assigned:
        if not f:
            level = "validation_only" if v else "empty"
        elif not v:
            level = "fit_only"
        elif active<2:
            level = "alone"
        elif len({k[2] for k in v}) < 4:
            level = "low"
        else:
            level = "ready"
        levels.append(LEVELS.index(level))
    check(sum(len(a)+len(b) for a,b in assigned)==len(allowed),"inventory")
    return assigned,np.array(levels,dtype=int)


def concatenate(selected):
    if not selected:
        return None
    x = Inputs(tuple(r for p in selected for r in p.inputs.raw),
               np.concatenate([p.inputs.bins for p in selected]),
               np.repeat(np.arange(len(selected)),[len(p.y) for p in selected]),len(selected))
    return Panel(x,np.concatenate([p.y for p in selected]))


@dataclass(frozen=True)
class Snapshot:
    levels: np.ndarray
    fit: tuple
    refit: tuple
    priors: tuple
    prices: list


def train(allowed, orders, mode, seed, step):
    cases, levels = owners(allowed,orders,mode,seed)
    models,combined,items,counters = [None]*N,[None]*N,[None]*N,[None]*N
    active = levels >= LEVELS.index("fit_only")
    for i,(f,v) in enumerate(cases):
        first = concatenate([allowed[k] for k in f])
        second = concatenate([allowed[k] for k in v])
        if first is None:
            if second is not None:
                combined[i] = fit(second)
            continue
        model = models[i] = fit(first)
        combined[i] = fit(first,second) if v else model
        items[i] = narrow(decode(private_packet(model,second,[k[2:] for k in v])))
        counters[i] = slots(model)
    prices, priors = [], []
    for layout in assignments(seed)[:2]:
        ids = layout[active[layout]]
        posteriors = [None]*N
        if len(ids):
            p = np.stack([items[i][0] for i in ids])
            table, labels, bill = reduce(p,np.stack([counters[i] for i in ids]),step)
            for i, label in zip(ids,labels,strict=True):
                if levels[i] >= LEVELS.index("low"):
                    posteriors[i] = grouped(items[i],*candidates(items[i],label,table)).prior
        else:
            bill = dict(up=0,down=0,total=0,frames=0,wide=0)
        shell = roster(active,step)
        prices.append(dict(**bill,membership=shell,with_membership=bill["total"]+shell,
                           active=len(ids),solves=int((levels>=LEVELS.index("low")).sum())))
        priors.append(posteriors)
    return Snapshot(levels,tuple(models),tuple(combined),tuple(priors),prices)


def predict(snapshot, inputs):
    p = np.full((len(inputs.raw),2,N),.5)
    alternate = np.zeros_like(p)
    for i,model in enumerate(snapshot.refit):
        if model is None:
            continue
        p[:,:,i] = model.predict(inputs)[0][:,None]
        if snapshot.levels[i] >= LEVELS.index("low"):
            prior = np.stack([one[i] for one in snapshot.priors])
            q = forecast(snapshot.fit[i],inputs,prior)
            alternate[:,:,i] = q-p[:,:,i]
    strict = alternate*(snapshot.levels==LEVELS.index("ready"))
    return p, strict, alternate
