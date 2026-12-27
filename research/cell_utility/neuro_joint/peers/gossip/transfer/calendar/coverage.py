"""Do not count repeated uses of the same task as independent sources."""
from collections import Counter, defaultdict

import numpy as np

from ..robust.partitions import DOMAINS, receivers
from ..selector import check
from .snapshots import LEVELS, MODES, SEEDS, cut, eligible, owners


def selections(domains):
    return {"overall":np.ones(len(domains),dtype=bool),
            **{k:domains==k for k in DOMAINS}}


def home(levels, domains):
    return np.stack([x[...,receivers(DOMAINS.index(name))] for x,name in zip(levels,domains,strict=True)])


def availability(events, mask):
    cases = defaultdict(list)
    for event, included in zip(events,mask,strict=True):
        cases[event.key].append(bool(included))
    return dict(trials=int(mask.sum()), actions=sum(len(e.observed) for e,x in zip(events,mask,strict=True) if x),
                identities_any=sum(any(items) for items in cases.values()),
                identities_all=sum(all(items) for items in cases.values()))


def source_counts(keys):
    values = Counter((domain,part) for domain,part,_,_ in keys)
    return {name:dict(fit=values[i,0],validation=values[i,1]) for i,name in enumerate(DOMAINS)}


def eligibility(events, levels):
    # Trials x assignments x endpoints. Do not multiply by layout.
    lengths = np.array([len(e.observed) for e in events])
    shape = levels.shape
    check(shape[:2]==(len(events),len(SEEDS)),"coverage axes")
    counts = np.bincount(levels.ravel(),minlength=len(LEVELS))
    rows = np.bincount(levels.ravel(),
                       weights=np.broadcast_to(lengths[:,None,None],shape).ravel(),
                       minlength=len(LEVELS)).astype(np.int64)
    def count(mask):
        return dict(starts=int(counts[mask].sum()), actions=int(rows[mask].sum()))
    statuses = {key:count(i) for i,key in enumerate(LEVELS)}
    statuses["no_fit"] = count([0,1])
    statuses["no_validation"] = count([0,2])
    statuses["permissive"] = count([4,5])
    return dict(starts=levels.size, actions=int(rows.sum()), by_level=statuses,
                nobody_has_data=availability(events, (levels==0).all(axis=(1,2))),
                nobody_ready=availability(events, (levels!=LEVELS.index("ready")).all(axis=(1,2))))


def audit(raw, orders, streams, minutes):
    events = [e for series in streams for e in series]
    domains = np.array([e.domain for e in events])
    boundaries = [cut(e.start,minutes) for e in events]
    versions = sorted(set(boundaries))
    availability_by_time = {t:eligible(raw,t) for t in versions}
    source = [availability_by_time[t] for t in boundaries]
    local = [{k for k in available if k[0] == DOMAINS.index(d)}
             for available,d in zip(source,domains,strict=True)]
    subsets = selections(domains)
    archive = {}
    for group,mask in subsets.items():
        subset = [e for e,ok in zip(events,mask,strict=True) if ok]
        def measure(row):
            return availability(subset,np.array(row)[mask])
        archive[group] = dict(total=measure([True]*len(events)),
                              no_completed_data=measure([not row for row in source]),
                              no_domain_data=measure([not row for row in local]),
                              no_domain_fit=measure([not any(k[1]==0 for k in row) for row in local]),
                              no_domain_validation=measure([not any(k[1]==1 for k in row) for row in local]))
    result = {}
    for mode in MODES:
        by_time = {t:np.stack([owners(keys,orders,mode,seed)[1] for seed in SEEDS])
                   for t,keys in availability_by_time.items()}
        levels = np.stack([by_time[t] for t in boundaries])
        nested = home(levels,domains)
        result[mode] = {}
        for group,mask in subsets.items():
            subset = [e for e,ok in zip(events,mask,strict=True) if ok]
            result[mode][group] = dict(all=eligibility(subset,levels[mask]),
                                       home=eligibility(subset,nested[mask]))
    released = availability_by_time[versions[-1]]
    return dict(versions=len(versions),released=len(released),unreleased=len(raw)-len(released),
                last=source_counts(released),never=source_counts(set(raw)-released),
                archive=archive,modes=result)


def pricing(versions, streams, minutes):
    union = sorted(versions)
    plans = [sorted(set(cut(e.start,minutes) for e in stream)) for stream in streams]
    def bill(marks):
        prices = [sum(versions[t][seed].prices[j]["total"] for t in marks)
                  for seed in SEEDS for j in range(2)]
        roster = sum(versions[t][SEEDS[0]].prices[0]["membership"] for t in marks)
        return dict(versions=len(marks),peer=prices,membership=roster,
                    combined=[p+roster for p in prices])
    results = [[snap.prices[0]["active"] for snap in versions[t].values()] for t in union]
    return dict(calendar=bill(union),per_reset=[bill(x) for x in plans],
                active_by_boundary=results, max_peer=max(item["total"] for states in versions.values()
                  for s in states.values() for item in s.prices))
