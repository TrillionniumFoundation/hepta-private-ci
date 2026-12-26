"""Same budget, same integer descent check, optional observed secant directions."""
from collections import Counter
from math import inf,nextafter,sqrt
from time import perf_counter_ns

import numpy as np
from scipy.linalg import cho_factor

from ..direct_line.dyadic import U,bounds,summand,upward
from ..direct_line.fit import gaps
from ..direct_line.solver import accumulate,decide,initial,quadratic
from ..direct_line.wire import vector,wire_plan
from ..direct_pcg.certificate import D,M,raised
from ..direct_roots.metric import METHODS as CONTROLS,direction,factor,lower,matrix
from ..direct_roots.search import FIELDS
from ..direct_shards.wire import N
from ..model import check
from .audit import diagnostics
from .observe import METHODS,Recorded,decode,metric


TIMES = ("factor","gradient","curvature","proposal","validation","certificate","search","audit")


def solve(rows,integer,source,anchor,d,center,name):
    tick = perf_counter_ns()
    link = Recorded(source.plan)
    link.costs.update(source.costs)
    local = anchor.copy()
    history = []
    control = name in CONTROLS
    if control:
        chol,missing,base = factor(rows[0][0],d,*CONTROLS[name])
    else:
        decoded = decode(source.setup)
        base,missing = matrix(rows[0][0],d,N,.5)
    clocks = Counter(factor=perf_counter_ns()-tick)
    best = current = None
    steps = []
    for seq in range(1,link.plan["rounds"]+1):
        start = perf_counter_ns()
        c,r,g,residuals = accumulate(integer,local,link,8,seq)
        first = perf_counter_ns()
        if not control:
            packets = link.current(seq)
            mat = metric(base,decoded,local[0],packets,seq,name)
            chol = cho_factor(mat,overwrite_a=False)
            # Retain the audit inputs only locally. The current iterate is replaced, never mutated.
            history.append((local[0],packets))
        projected = perf_counter_ns()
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
        clocks.update(gradient=first-start,curvature=projected-first,proposal=second-projected,
                      validation=third-second,certificate=perf_counter_ns()-third)
    receipt = link.receipt(len(steps))
    end = perf_counter_ns()
    details = gaps(rows,local[0],center)
    check(details["gap"]<=objective+1e-9 and details["distance"]<=distance+1e-9 and
          abs(details["loss"]-current/U)<1e-9,"audit")
    minimum,observation = (lower(base,d),[]) if control else diagnostics(rows,decoded,base,d,history,name)
    metrics = dict(**details,accepted=sum(int(s[1]) for s in steps),objective=objective,
                   coefficients=distance,minimum=minimum,missing=missing)
    clocks.update(search=end-tick,audit=perf_counter_ns()-end)
    timing = [clocks[k] for k in TIMES]
    return local[0],receipt,steps,[metrics[k] for k in FIELDS],timing,observation


def rotation(rows,integer,cap,index,center,models,prefix,trace,previous,prior,expected,observed):
    plan = wire_plan(8,8,True,cap)
    check(plan==previous["plan"] and plan["rounds"]>0,"old plan")
    tick = perf_counter_ns()
    source = Recorded(plan)
    anchor,d = initial(rows,source,8,True)
    setup = perf_counter_ns()-tick
    models[prefix+"_anchor"] = anchor[0]
    check(anchor[0].tobytes()==prior[prefix+"_anchor"].tobytes(),"old anchor")
    variants,timing = {},{"setup":setup}
    common = {k:previous[k] for k in ("costs","spent")}
    for i in range(len(METHODS)):
        name = METHODS[(i+index)%len(METHODS)]
        beta,receipt,steps,details,clock,extra = solve(rows,integer,source,anchor,d,center,name)
        check(receipt==common,"communication")
        tag = prefix+"_"+name
        trace[tag] = steps
        models[tag] = beta
        variants[name] = details
        timing[name] = clock
        if name in CONTROLS:
            check(beta.tobytes()==prior[tag].tobytes() and previous["variants"][name]==details
                  and expected[tag]==steps,"repeated control")
        else:
            observed[tag] = extra
    return dict(plan=plan,**common,variants=variants),timing
