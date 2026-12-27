"""Utility accounting in integer opportunity units and exact task weights."""
from fractions import Fraction as F
from math import lcm
import numpy as np

from .actions import GAPS, require

COLUMNS = ("saving", "volume", "op_hits", "handoff_hits", "false_alerts",
           "op_recall", "handoff_recall", "wins", "losses", "worst", "best")
EXTRA = ("pending_rate", "hard_advantage", "hard_ok", "recover_upper",
         "gross_upper_is_strict", "recover_ok", "recover_task_upper")
Z = F(0)


def compact(p, stage):
    """Bit k blocks exact use of gap k in this stage."""
    masks = GAPS[:3] if stage == 3 else GAPS[3:]
    return sum(1<<i for i,u in enumerate(masks) if u & p)


def deadlines(cold, pending, dictionary, challenge, by_task, task_wait):
    # c=0. Waiting at all requests and using just the dictionary are strict controls.
    # For d>0, first check that the delay coefficients beat both controls.
    if pending >= 1 or pending >= dictionary or cold <= challenge:
        return None, True, False, None
    gross = (cold-challenge)/pending if pending else None
    if min(by_task) < 0:
        return gross, True, False, Z
    per_task = [F(int(v),int(w)) for v,w in zip(by_task,task_wait,strict=True) if w]
    bound = min(per_task) if per_task else None
    return gross, True, bound is None or bound>0, bound


def cell(table, stage):
    raw = table[:, :3] if stage == 3 else table[:, 3:]
    cases = raw.sum(axis=1)
    reference = cases[:, :, 0]
    n = reference.sum(axis=1)
    require(np.all(n > 0) and np.all(n % 468 == 0))
    size = lcm(*map(int,n))
    weights = [size//int(x) for x in n]
    denom = size*len(n)
    def avg(num):
        return F(sum(int(a)*b for a,b in zip(num,weights,strict=True)), denom)

    def price(alerts):
        wins = (alerts[:, 2:]*4).sum(axis=1)-alerts[:, :2].sum(axis=1)
        costs = avg(wins)
        volume = avg(alerts.sum(axis=1))
        hits = [int(v) for v in alerts.sum(axis=0)]
        recalls = tuple(F(hits[i],int(reference[:, i].sum())) if reference[:, i].any()
                        else None for i in (2,3))
        values = [F(int(v),int(s)) for v,s in zip(wins,n,strict=True)]
        return (costs,volume,hits[2],hits[3],hits[0]+hits[1],*recalls,
                int((wins>0).sum()),int((wins<0).sum()),min(values),max(values)), wins

    cold, task_pay = price(cases[:, :, 2])
    now, _ = price(cases[:, :, 1])
    always, _ = price(reference)
    dictionary = avg(cases[:, :, 4].sum(axis=1))
    require(0 <= dictionary <= 1)
    challenge = max(Z,now[0],always[0])
    results = []
    for mask in range(1<<raw.shape[1]):
        active = [i for i in range(raw.shape[1]) if not (mask>>i & 1)]
        alerts = raw[:, :, :, 6][:, active, :].sum(axis=1)
        require(alerts.shape == reference.shape and np.all(alerts <= cases[:, :, 2]))
        pending = np.stack([raw[:, j, :, 4 if mask>>j&1 else 5]
                            for j in range(raw.shape[1])]).sum(axis=(0,2))
        share = avg(pending)
        require(0 <= share <= dictionary)
        fast, _ = price(alerts)
        upper, strict, yes, task_upper = deadlines(cold[0], share, dictionary, max(challenge,fast[0]),
                                                    task_pay,pending)
        margin = fast[0]-challenge
        results.append((*fast,share,margin,margin>0 and fast[8]==0,upper,strict,yes,task_upper))
    require(results[-1][0]==results[-1][1]==0 and results[-1][11]==dictionary)
    return dict(tasks=len(n),opportunities=int(n.sum())//468,
                target=[int(x) for x in reference.sum(axis=0)],
                mismatches=int(cases[:,:,3].sum()), mismatch_rate=avg(cases[:,:,3].sum(axis=1)),
                cold=cold, confirmed=now, always=always, dictionary=dictionary, choices=results)
