"""A mathematical acceptance gate, independent local status, and a separate shadow audit."""
from math import inf,nextafter,sqrt
from time import perf_counter_ns

import numpy as np

from ..direct_line.dyadic import U,bounds,point,product,ridge,summand,upward
from ..direct_line.fit import gaps
from ..direct_line.solver import accumulate,initial,quadratic
from ..direct_line.wire import vector
from ..direct_pcg.certificate import D,M,raised
from ..direct_roots.metric import METHODS,direction,factor
from ..model import check
from .bound import V,bound,decoded,error
from .wire import OFFER,REPLY,SEEN,STATUS,Paired,masks,plan


FIELDS = ("accepted","gap","distance","objective","coefficients","max_slack","max_correction",
          "extra_rejects","same_prefix")
TIMES = ("proposals","gate","delivery","shadow","diagnostics")


def judge(link,seq,x,p,step,root_moments):
    check(set(link.counts)==set(range(8)) and
          all((seq,i) in link.quadratics for i in range(1,8)),"missing statistic")
    candidate = point(x,p,step)
    alpha,norm2 = error(x,p,step,candidate)
    terms = [root_moments]+[decoded(*link.quadratics[seq,i]) for i in range(1,8)]
    charges = [bound(v,link.counts[i],alpha,norm2) for i,v in enumerate(terms)]
    ceiling = sum(v for v,_ in charges)+(ridge(candidate,candidate)-ridge(x,x))*D*D
    return candidate,ceiling,charges


def deliver(link,seq,x,seen,directions,step,take,expected):
    active = seq<=link.plan["observed"]["rounds"]
    payload = STATUS.pack(step,take)
    statuses = 0
    for i in range(8):
        packet = link.transfer(OFFER,i,payload,seq) if i else payload
        alpha,decision = STATUS.unpack(packet)
        check(decision in (0,1),"decision")
        candidate = point(x[i],directions[i],alpha)
        check(expected.tobytes()==candidate.tobytes(),"candidate")
        if decision:
            x[i] = candidate
        if active:
            observed = point(seen[i],directions[i],alpha)
            check(candidate.tobytes()==observed.tobytes(),"matched candidate")
            if decision:
                seen[i] = observed
            check(seen[i].tobytes()==x[i].tobytes(),"matched state")
            if i:
                ack = link.observed.transfer(REPLY,i,SEEN.pack(decision),seq)
                check(SEEN.unpack(ack)==(decision,),"acknowledgment")
                statuses += 1
    check(statuses==(7 if active else 0),"local status")
    return link.receipt(seq)


def audit(integer,candidate,charges,losses,before,ceiling):
    # Rounded candidate is evaluated afresh on each private row set in this offline audit.
    penalty = ridge(candidate,candidate)-ridge(before,before)
    change = previous = penalty
    for i,rows in enumerate(integer):
        after = rows.residual(candidate)
        exact = product(after,after)-losses[i]
        check(exact*D*D<=charges[i][0],"owner coverage")
        change += exact
        if i:
            v = upward(exact)
            n,d = v.as_integer_ratio()
            check(U%d==0,"lattice")
            previous += n*(U//d)
        else:
            previous += exact
    check(change*D*D<=ceiling and change<=previous,"global coverage")
    return change,previous


def trial(integer,rows,anchor,d,source,center,name,old,old_beta):
    limits = source.plan
    t0 = perf_counter_ns()
    link = source.fork()
    x,seen = anchor.copy(),anchor.copy()
    chol,_,_ = factor(rows[0][0],d,*METHODS[name])
    best = prior_loss = None
    maximum = correction = accepted = extra = 0
    prefix = True
    arrays,fields,traces,clocks = {},{},[],[]
    checkpoints = {v["rounds"] for v in (limits["prior"],limits["offer"],limits["observed"])}
    for seq in range(1,limits["offer"]["rounds"]+1):
        begin = perf_counter_ns() if seq>1 else t0
        c,r,exact_g,residuals = accumulate(integer,x,link,8,seq)
        raw = vector(direction(np.array([v/M for v in c]),d,chol),8)
        directions,losses,loss,exact,step = quadratic(integer,x,link,residuals,raw,8,seq)
        root_image = integer[0].residual(directions[0],False)
        local = (product(residuals[0],root_image),0,product(root_image,root_image),losses[0])
        computed = perf_counter_ns()
        before = x[0]
        candidate,upper,charges = judge(link,seq,before,directions[0],step,local)
        take = upper<0
        lower,gradient_upper = bounds(c,r,loss,0)
        best = (lower if best is None else min(best,lower))+4*(upper if take else 0)
        check(best>=0,"propagated bound")
        objective = raised(best,4*V)
        radius = nextafter(sqrt(raised(best,16*V)),inf) if best else 0.
        decided = perf_counter_ns()
        bill = deliver(link,seq,x,seen,directions,step,take,candidate)
        sent = perf_counter_ns()
        actual,previous = audit(integer,candidate,charges,losses,before,upper)
        shadow = perf_counter_ns()
        check(prior_loss is None or prior_loss==exact,"continuity")
        check(summand(exact_g)<=gradient_upper and (not take or actual<0),"descent")
        prior_loss = exact+(actual if take else 0)
        accepted += int(take)
        extra += int(not take and previous<0)
        width = upper-actual*D*D
        maximum = max(maximum,width)
        correction = max(correction,sum(v for _,v in charges))
        if seq<=len(old) and prefix:
            prior_step = old[seq-1]
            check(point(before,directions[0],prior_step[0]).tobytes()==candidate.tobytes(),"old point")
            check(prior_step[:5]==[float(step),previous<0,exact/U,actual/U,upward(previous)],
                  "old candidate and decision")
            prefix = take==prior_step[1]
            if prefix and seq==len(old):
                check(x[0].tobytes()==old_beta.tobytes(),"matched model")
        traces.append([float(step),take,actual/U,upper/V,previous/U,prior_loss/U,bill])
        if seq in checkpoints:
            details = gaps(rows,x[0],center)
            check(details["distance"]<=radius+1e-9 and details["gap"]<=objective+1e-9 and
                  abs(details["loss"]-prior_loss/U)<1e-9,"final certificate")
            arrays[str(seq)] = x[0].copy()
            fields[str(seq)] = [accepted,details["gap"],details["distance"],objective,radius,
                                raised(maximum,V),raised(correction,V),extra,prefix]
            if seq<=limits["observed"]["rounds"]:
                check(masks(take,seq)==(1,127),"status masks")
        clocks.append([computed-begin,decided-computed,sent-decided,shadow-sent,perf_counter_ns()-shadow])
    return arrays,fields,traces,clocks


def rotation(rows,integer,cap,index,center,key,base,previous,models,trace):
    limits = plan(cap)
    check(limits["prior"]["rounds"]>0,"prior coverage")
    start = perf_counter_ns()
    meter = Paired(limits,len(rows[0][1]))
    anchor,d = initial(rows,meter,8,True)
    check(meter.counts==meter.observed.counts and anchor[0].tobytes()==base[key+"_anchor"].tobytes(),
          "matched setup")
    clocks = {"setup":perf_counter_ns()-start}
    methods = {}
    for i in range(len(METHODS)):
        name = tuple(METHODS)[(index+i)%len(METHODS)]
        tag = key+"_"+name
        arrays,record,trace[tag],clocks[name] = trial(integer,rows,anchor,d,meter,center,name,
                                                       previous[tag],base[tag])
        models.update({tag+"_"+k:v for k,v in arrays.items()})
        methods[name] = record
    return dict(plan=limits,methods=methods),clocks
