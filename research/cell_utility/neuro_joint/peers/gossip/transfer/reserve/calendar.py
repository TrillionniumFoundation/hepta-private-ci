"""Trusted fixture. Expose fit-only contributions, no current or future outcomes."""
from dataclasses import dataclass

import numpy as np

from ..calendar.snapshots import MODES, SEEDS, cut, ledger, owners, release
from ..cold_start.causal import roles
from ..cold_start.wire import N, reduce
from ..robust.partitions import DOMAINS
from ..selector import check
from ..sequence.events import records, schedule
from .policy import ARMS, BOUNDED, BUDGET, EPS, Reserve, score


REGIMES = ("minute","credit60","never","stale","five")
SHAPE = (len(MODES),len(SEEDS),N)
SIZE = int(np.prod(SHAPE))


@dataclass(frozen=True)
class Supply:
    priors: np.ndarray
    active: bool
    cold: np.ndarray
    cost: np.ndarray


def broadcast(allowed, orders, tick):
    tables = {}
    for k,v in allowed.items():
        if k[1]==0:
            x = roles(v.inputs)
            tables[k] = np.stack((np.bincount(x,minlength=2),
                                  np.bincount(x[v.y==1],minlength=2)),axis=1)
    candidates,cost,cold = [],[],[]
    for mode in MODES:
        for seed in SEEDS:
            assignments,levels = owners(allowed,orders,mode,seed)
            active = levels>=2
            counts = np.zeros((N,2,2),dtype=np.int64)
            for i,(first,_) in enumerate(assignments):
                for key in first:
                    counts[i] += tables[key]
            result = reduce(counts[active],active,tick)
            candidates.append(result.priors[[0,2]])
            cost.append(result.bill["extra"])
            cold.append(levels==0)
    check(all(np.array_equal(k,candidates[0]) for k in candidates),"ownership drift")
    return Supply(candidates[0],bool(tables),np.concatenate(cold),np.array(cost))


def prepare(repo):
    raw,orders = ledger(repo)
    streams,visible = records(repo)
    snapshots = {}
    for minutes in (1,5):
        marks = sorted({cut(e.start,minutes) for stream in streams for e in stream})
        cache,versions = {},{}
        last = Supply(np.full((2,2),.5),False,np.ones(SIZE,dtype=bool),np.zeros(4,dtype=int))
        for i,stamp in enumerate(marks):
            allowed = release(raw,stamp,cache)
            supply = broadcast(allowed,orders,i)
            check(not (supply.cold & ~last.cold).any(),"lost local material")
            check(not last.active or supply.active,"lost donor")
            versions[stamp] = supply,last
            last = supply
        snapshots[minutes] = versions
    return streams,snapshots,visible


@dataclass(frozen=True)
class Stream:
    metrics: np.ndarray
    reserved: np.ndarray
    intervals: np.ndarray
    domains: np.ndarray
    early: np.ndarray
    eligible: np.ndarray
    pending: int


def replay(events,snapshots,regime):
    check(regime in REGIMES,"unknown experiment")
    minutes = 5 if regime=="five" else 1
    clock = {"credit60":"delay60","never":"none"}.get(regime,"recorded")
    timeline,calendar = schedule(events,clock),schedule(events,"recorded")
    check(timeline.order==calendar.order,"order")
    policy = Reserve()
    values,eligible,domains,early = [],[],[],[]
    receipts = 0
    for t,i in enumerate(timeline.order):
        event = events[i]
        for j in timeline.release[t]:
            old = events[timeline.order[j]]
            delay = 60 if regime=="credit60" else 0
            check(j<t and (event.start-old.end).total_seconds()>delay,"premature credit")
            policy.settle(j,roles(old.panel.inputs),old.observed)
        stamp = cut(event.start,minutes)
        check(stamp<=event.start,"future supply")
        current,last = snapshots[minutes][stamp]
        proposal = last if regime=="stale" else current
        accept = current.cold & proposal.active
        d = policy.issue(proposal.priors,accept)
        check((d[~accept]==0).all(), "warm rows changed")
        values.append(score(d,roles(event.panel.inputs),event.panel.y))
        # These flags are bookkeeping only and do not participate in forecasting.
        receipts += len(calendar.release[t])
        original = snapshots[1][cut(event.start,1)][0]
        early.append(event.domain=="airline" and not receipts and original.active and original.cold.any())
        eligible.append(accept)
        domains.append(event.domain)
    metrics = np.stack(values)
    actual = policy.audit(metrics[...,0])
    groups = np.array(domains)
    for domain in DOMAINS:
        ids = np.flatnonzero(groups==domain)
        check(len(ids)>=15 and ids[-1]-ids[0]+1==len(ids),"domain is not one sufficient block")
        check(np.all(metrics[ids,...,0].mean(axis=0)[:,BOUNDED]<=.001+EPS),"domain cap")
    return Stream(metrics,np.stack(policy.book),actual,groups,np.array(early),
                  np.stack(eligible),len(policy.pending))
