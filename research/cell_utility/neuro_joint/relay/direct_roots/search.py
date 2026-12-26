"""Repropose on each new gradient using the unchanged 8-bit wire path."""
from collections import Counter
from math import inf,nextafter,sqrt
from time import perf_counter_ns

import numpy as np

from ..direct_line.dyadic import U,bounds,summand,upward
from ..direct_line.fit import gaps
from ..direct_line.solver import accumulate,decide,initial,quadratic
from ..direct_line.wire import Ledger,vector,wire_plan
from ..direct_pcg.certificate import D,M,raised
from ..model import check
from .metric import METHODS,direction,factor,lower


FIELDS = ("accepted","loss","gap","distance","objective","coefficients","minimum","missing")
TIMES = ("factor","gradient","proposal","validation","certificate","search","audit")


def solve(rows,integer,source,anchor,d,center,name):
    tick = perf_counter_ns()
    link = Ledger(source.plan)
    link.costs.update(source.costs)
    local = anchor.copy()
    chol,missing,metric = factor(rows[0][0],d,*METHODS[name])
    clocks = Counter(factor=perf_counter_ns()-tick)
    best = current = None
    steps = []
    for seq in range(1,link.plan["rounds"]+1):
        start = perf_counter_ns()
        c,r,g,residuals = accumulate(integer,local,link,8,seq)
        first = perf_counter_ns()
        raw = vector(direction(np.array([x/M for x in c]),d,chol),8)
        vectors,losses,loss,exact,alpha = quadratic(integer,local,link,residuals,raw,8,seq)
        second = perf_counter_ns()
        take,actual,upper = decide(integer,local,link,vectors,losses,alpha,seq)
        third = perf_counter_ns()
        if current is not None:
            check(current==exact,"continuity")
        current = exact+(actual if take else 0)
        prior,grad_upper = bounds(c,r,loss,0)
        check(summand(g)<=grad_upper and current<=exact,"certificate")
        best = (prior if best is None else min(best,prior))+4*(upper if take else 0)*D*D
        check(best>=0,"propagated gap")
        objective = raised(best,4*M*M)
        distance = nextafter(sqrt(raised(best,16*M*M)),inf) if best else 0.
        steps.append([float(alpha),take,exact/U,actual/U,upward(upper),current/U,
                      sqrt(summand(g)/(M*M)),raised(grad_upper,4*M*M),objective,distance])
        clocks.update(gradient=first-start,proposal=second-first,validation=third-second,
                      certificate=perf_counter_ns()-third)
    receipt = link.receipt(len(steps))
    end = perf_counter_ns()
    details = gaps(rows,local[0],center)
    check(details["gap"]<=objective+1e-9 and details["distance"]<=distance+1e-9 and
          abs(details["loss"]-current/U)<1e-9,"audit")
    metrics = dict(**details,accepted=sum(int(s[1]) for s in steps),objective=objective,
                   coefficients=distance,minimum=lower(metric,d),missing=missing)
    clocks.update(search=end-tick,audit=perf_counter_ns()-end)
    return (local[0],receipt,steps,[metrics[k] for k in FIELDS],[clocks[k] for k in TIMES])


def rotation(rows,integer,cap,index,center,models,prefix,trace,previous=None):
    plan = wire_plan(8,8,True,cap)
    if not plan["rounds"]:
        return dict(plan=plan,failed=True),{}
    tick = perf_counter_ns()
    source = Ledger(plan)
    anchor,d = initial(rows,source,8,True)
    setup = perf_counter_ns()-tick
    models[prefix+"_anchor"] = anchor[0]
    variants,timing = {},{"setup":setup}
    common = None
    for i in range(len(METHODS)):
        name = tuple(METHODS)[(i+index)%len(METHODS)]
        beta,receipt,steps,details,clock = solve(rows,integer,source,anchor,d,center,name)
        if common is None:
            common = receipt
        check(receipt==common,"matched communication")
        tag = prefix+"_"+name
        trace[tag] = steps
        models[tag] = beta
        variants[name] = details
        timing[name] = clock
        if previous is not None and name=="diagonal":
            old_anchor,old_beta,old = previous
            check(old_anchor.tobytes()==anchor[0].tobytes() and
                  old_beta.tobytes()==beta.tobytes() and old["plan"]==plan and
                  old["spent"]==receipt["spent"] and old["costs"]==receipt["costs"] and
                  old["steps"]==steps,"root zero")
    return dict(plan=plan,**common,failed=False,variants=variants),timing
