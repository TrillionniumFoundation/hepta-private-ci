"""The trusted scorer sees all labels; the gate sees only previously released events."""
import numpy as np

from ..selector import check
from .events import DOMAINS, SERIAL, schedule
from .fixture import DEPLOYMENTS, home_indexes
from .online import RIDGE, choose, release_terms, replay


ARMS = ("adaptive", "half", "refit", "ward", "weighted", "random", "best_fixed", "oracle_task")


def oracle(a,b):
    return np.clip(np.divide(b,a,out=np.zeros_like(b),where=a>0),0.,1.)


def score_table(fixture):
    # Scorer-only. These values are never handed to the controller.
    return np.stack([np.stack(release_terms(*pair,e.panel.y))
                     for pair,e in zip(fixture.candidates,fixture.events,strict=True)])


def regret(a, b, chosen):
    # All tensors are task x simulation. Summed task regret, not average loss.
    prefix_a = np.zeros_like(a)
    prefix_b = np.zeros_like(b)
    prefix_a[1:] = a.cumsum(axis=0)[:-1]
    prefix_b[1:] = b.cumsum(axis=0)[:-1]
    immediate = choose(prefix_a,prefix_b)
    best = oracle(a.sum(axis=0),b.sum(axis=0))
    excess = ((chosen-best)*(a*(chosen+best)-2*b)).sum(axis=0)
    penalty = (2*np.sqrt(a)*np.abs(chosen-immediate)).sum(axis=0)
    original = RIDGE/4+2*np.log1p(a.sum(axis=0)/RIDGE)
    check((excess <= original + penalty + 1e-10).all(), "regret certificate")
    return best,excess,original,penalty


def hit_brier(p, d, y, alpha):
    pred = p + d*alpha
    correct = np.where(y[:,None],pred > .5+1e-12,pred < .5-1e-12)
    return np.stack((((pred-y[:,None])**2).mean(axis=0),correct.mean(axis=0)),axis=1)


def statistics(scores, weights, times, columns=None):
    part = scores[times]
    alpha = weights[times]
    if columns is not None:
        part = part[:,columns]
        alpha = alpha[:,columns]
    means = part.mean(axis=0).reshape(DEPLOYMENTS,-1,len(ARMS),2).mean(axis=1)
    return dict(scores=means,first=float(alpha[0].mean()),last=float(alpha[-1].mean()),
                mean=float(alpha.mean()),starts=len(alpha))


def execute(fixture, clock, full_report=False):
    schedule_ = schedule(fixture.events,clock)
    n = fixture.candidates[0][0].shape[1]
    chosen, weighted = replay(schedule_,n,fixture.disclose)
    # Scoring and oracles only after every gate decision above.
    terms = score_table(fixture)[list(schedule_.order)]
    a,b = terms[:,0,:,0],terms[:,1,:,0]
    weights = chosen[:,:,0]
    best,excess,original,penalty = regret(a,b,weights)
    if clock in SERIAL:
        check(float(penalty.max()) < 1e-10, "serial delay penalty")
    if clock == "none":
        check((chosen == .5).all() and (weighted == .5).all(), "unreleased labels")
    perfect = oracle(a,b)
    snapshots = []
    domains = []
    for j,i in enumerate(schedule_.order):
        e = fixture.events[i]
        p,d = fixture.candidates[i]
        alpha = (weights[j],.5,0.,1.,weighted[j],chosen[j,:,1],best,perfect[j])
        scores = [hit_brier(p,d[:,:,int(k=="random")],e.panel.y,w)
                  for k,w in zip(ARMS,alpha,strict=True)]
        snapshots.append(np.stack(scores,axis=1))
        domains.append(e.domain)
    scores = np.stack(snapshots)
    exact = (scores[:,:,0,0]-scores[:,:,ARMS.index("best_fixed"),0]).sum(axis=0)
    check(np.max(np.abs(exact-excess)) < 1e-10, "regret mismatch")
    if clock=="none":
        check(np.array_equal(scores[:,:,0],scores[:,:,1]), "none is not half")
    result = dict(overall=statistics(scores,weights,slice(None)))
    if full_report:
        for j,domain in enumerate(DOMAINS):
            indexes = np.flatnonzero(np.array(domains)==domain)
            result[domain] = statistics(scores,weights,indexes)
            if clock=="recorded":
                result[domain+"_first8"] = statistics(scores,weights,indexes[:8])
                result[domain+"_tail"] = statistics(scores,weights,indexes[8:])
                result[domain+"_home"] = statistics(scores,weights,indexes,home_indexes(j))
    bound = dict(mean_regret=float(excess.mean()),maximum_regret=float(excess.max()),
                 mean_immediate_bound=float(original.mean()),mean_delay_penalty=float(penalty.mean()),
                 max_total_bound=float((original+penalty).max()),
                 minimum_slack=float((original+penalty-excess).min()))
    return dict(groups=result, bound=bound, clock=schedule_.info)
