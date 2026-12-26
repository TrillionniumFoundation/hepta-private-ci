"""Broadcast fit-only priors. Late adaptation and all score actions stay local."""
from dataclasses import dataclass

import numpy as np

from ..calendar.snapshots import SEEDS, cut
from ..calendar.study import SHAPE, STREAMS, snapshot_forecast
from ..robust.experiment import assignments
from ..robust.partitions import DOMAINS, receivers
from ..selector import check
from ..sequence.events import schedule
from ..sequence.online import Gate, release_terms
from .wire import N, counts, reduce


ARMS = ("calendar","pool","equal","blind","alternating",
        "history","pool_h","equal_h","blind_h","alternating_h",
        "history_all","alternating_all","alternating_h_all","refit_all","neutral_all")
EPS = 1e-12


def broadcast(models,epoch):
    rows,charges = [],[]
    for seed in SEEDS:
        model = models[seed]
        table = np.stack([counts(m) for m in model.fit])
        active = table[:, :, 0].sum(axis=1)>0
        check(np.array_equal(active,model.levels>=2), "invalid donor set")
        for layout in assignments(seed)[:2]:
            index = layout[active[layout]]
            packet = reduce(table[index],active,epoch)
            rows.append(packet.priors)
            charges.append(packet.bill)
    check(all(np.array_equal(row[0],rows[0][0]) and np.array_equal(row[2],rows[0][2])
              for row in rows),"ownership changed pooled forecast")
    return np.stack(rows),charges


def roles(inputs):
    return np.asarray([x[0] for x in inputs.raw],dtype=np.int64)


class History:
    def __init__(self):
        self.seen = set()
        self.m = np.zeros(2,dtype=np.int64)
        self.s = np.zeros(2,dtype=np.int64)

    def settle(self,idx,x,y):
        check(idx not in self.seen and len(x)>0 and x.shape==y.shape
              and ((x==0)|(x==1)).all() and ((y==0)|(y==1)).all(), "bad receipt")
        self.m += np.bincount(x,minlength=2)
        self.s += np.bincount(x[y==1],minlength=2)
        self.seen.add(idx)

    def posterior(self,prior):
        return (self.s+4*prior)/(self.m+4)


def baselines(priors, history):
    # Deployment x arm x previous visible role. No row length or domain.
    neutral = np.full((len(priors),1,2),.5)
    heuristic = np.broadcast_to(np.array([.75,.25]),neutral.shape)
    base = np.concatenate((neutral,priors,heuristic),axis=1)
    return np.concatenate((base,history.posterior(base)),axis=1)


def decisions(role, tables, p, d, alpha, empty):
    calendar = p+alpha*d
    role_prob = tables[:,:,role].transpose(2,0,1)
    # All receivers have seen the same earlier score episodes in each paired
    # deployment. Broadcasting here is vectorization of local state, not IPC.
    local = np.broadcast_to(role_prob[:,:,None,:],
                (len(role),len(tables),N,role_prob.shape[2])).reshape(len(role),STREAMS,-1)
    check(np.all(calendar[:,empty]==.5) and np.all(d[:,empty]==0), "cold warm-up")
    variants = np.where(empty[None,:,None],local,calendar[...,None])
    check(np.array_equal(variants[...,0],calendar), "changed reference")
    control = np.stack((local[...,5],local[...,4],local[...,9],p,local[...,0]),axis=2)
    out = np.concatenate((variants,control),axis=2)
    check(out.shape==(len(role),STREAMS,len(ARMS)) and
          np.all((out>=-EPS)&(out<=1+EPS)), "invalid forecasts")
    return out


def score(values, y):
    truth = y[:,None,None]
    loss = ((values-truth)**2).mean(axis=0)
    hits = np.where(truth,values>.5+EPS,values<.5-EPS).mean(axis=0)
    ties = ((values>=.5-EPS)&(values<=.5+EPS)).mean(axis=0)
    # Same tie convention on both sides, including near the tolerance.
    check(np.all(hits+ties<=1+EPS),"tie overlap")
    q = values[...,ARMS.index("history")]
    d = values[...,ARMS.index("pool_h")]-q
    parts = np.stack(((2*d*(q-y[:,None])).mean(axis=0),(d*d).mean(axis=0)),axis=1)
    change = loss[:,ARMS.index("pool_h")]-loss[:,ARMS.index("history")]
    check(np.allclose(parts.sum(axis=1),change,rtol=0,atol=EPS), "loss identity")
    return np.stack((loss,hits,ties),axis=2),parts


@dataclass(frozen=True)
class Row:
    metrics: np.ndarray
    attribution: np.ndarray
    strata: np.ndarray
    domain: str
    same: bool
    prior_history: bool
    first: bool
    actions: int


def classify(models, domain):
    levels = np.stack([models[s].levels for s in SEEDS])
    # Audit labels only. 0 global empty, 1 no fit anywhere, 2 donor, 3 local.
    any_data = np.any(levels>0,axis=1)
    donor = np.any(levels>=2,axis=1)
    same = np.any(levels[:,receivers(DOMAINS.index(domain))]>=2,axis=1)
    for field in (any_data,donor,same):
        check((field==field[0]).all(),"assignment changed domain availability")
    code = np.where(levels>0,3,2 if donor[0] else (1 if any_data[0] else 0))
    return np.broadcast_to(code[:,None,:],SHAPE).reshape(-1),bool(same[0])


def trial(events, snapshots, minutes):
    clock = schedule(events,"recorded")
    active = {}
    gate,history = Gate((STREAMS,1)), History()
    result,visits = [],{d:0 for d in DOMAINS}
    for t,i in enumerate(clock.order):
        current = events[i]
        for j in clock.release[t]:
            past = events[clock.order[j]]
            check(j<t and past.end<current.start, "premature credit")
            p,d = active.pop(j)
            gate.settle(j,*release_terms(p,d[...,None],past.observed))
            history.settle(j,roles(past.panel.inputs),past.observed)
        alpha = gate.begin()[0][:,0]
        stamp = cut(current.start,minutes)
        check(stamp<=current.start,"future model")
        models,priors,_ = snapshots[stamp]
        empty = np.stack([models[s].levels==0 for s in SEEDS])
        empty = np.broadcast_to(empty[:,None,:],SHAPE).reshape(-1)
        table = baselines(priors,history)
        p,d,_ = snapshot_forecast(models,current.panel.inputs)
        active[t] = p,d
        out = decisions(roles(current.panel.inputs),table,p,d,alpha,empty)
        # The audit has no path back into the gate or transfer policy.
        metrics,parts = score(out,current.panel.y)
        strata,same = classify(models,current.domain)
        check(np.array_equal(empty,strata!=3),"recipient selection")
        visits[current.domain] += 1
        result.append(Row(metrics,parts,strata,current.domain,same,bool(history.seen),
                          visits[current.domain]<=8,len(current.observed)))
    check(len(history.seen)==clock.info["before_final_start"] and history.seen==gate.seen,
          "lost receipts")
    return result
