from collections import defaultdict
from fractions import Fraction as F
from prefix import root
from ..direct_queue.replay import LAGS,ZERO,calendar
from ..direct_repeated.study import check
from ..direct_lag_range.metrics import value
from ..direct_poll_curve.sweep import replay,clocks
from ..direct_tick_fold.codec import pack
from ..direct_poll_stop.learn import PRICES
from ..direct_poll_stop.policy import fits,drain,ANCHOR
from .optimize import build,solve,evaluate,LIMITS


def events(trace,plan,gains,guard,lost):
    n = len(trace.path)
    reports = defaultdict(list)
    check(plan[1]==trace.path,"same route")
    for j,i,answers in plan[2]:
        if j<n:
            reports[j].append((i,answers))
    schedule = []
    pending = [[],[],[]]
    counts = [0]*3
    paid = rounds = 0
    for j,teacher in enumerate(trace.path):
        def stop(m):
            wire = paid+drain(counts,lost)
            check(not guard or wire<=220 and rounds<=96,"envelope")
            return gains[m],wire,rounds,m
        if guard and not fits(paid,rounds,counts):
            schedule.append((("guard",j),[stop(j)],None))
            break
        for i,answers in reports[j]:
            positions = [(pending[i].index(s),z) for s,z in answers]
            frame = pack(counts[i],positions,True)
            schedule.append((("poll",j,i),[stop(j)],frame))
            for k,z in reversed(positions):
                pending[i].pop(k)
            counts[i] -= len(positions)
            paid += 1+len(frame)
            rounds += 1
        last = j+1==trace.end
        current = stop(j+1)
        schedule.append((("assign",j,teacher),[stop(j),current],None if last else b""))
        check(trace.started[j][:3]==(paid,rounds,current[1]-paid),"recorded charges")
        if last:
            break
        pending[teacher].append(j)
        counts[teacher] += 1
    return schedule


def worlds(tasks,prior,traces,loss,guard,discrete):
    dates = calendar(tasks,ZERO)
    times = clocks(dates)
    baseline = value(tasks,dates,(ANCHOR,)*len(times),ANCHOR)["net"]
    scores = {}
    profiles,support = [],[]
    if discrete:
        cases = [(1,None if lag is None else lag*1000000,loss if lag is None else
                  next(t for t in traces if t.high>=lag*1000000)) for lag in LAGS]
    else:
        cases = [(t.high-(traces[j-1].high if j else 0),t.high,t) for j,t in enumerate(traces)]
    for weight,lag,t in cases:
        if lag is None:
            bound = times[-1][0]+1
            dummy = {k:[[{"reward_info":{"reward":0}}]*4]*3 for k in tasks}
            plan = replay(dummy,times,prior,False,ANCHOR,"upper",bound,bound)
        else:
            plan = replay(tasks,times,prior,False,ANCHOR,"upper",lag)
        gains = []
        for j in range(t.end+1):
            path = t.route(j)
            if path not in scores:
                scores[path] = int(1000*(value(tasks,dates,path,ANCHOR)["net"]-baseline))
            gains.append(scores[path])
        tape = events(t,plan,gains,guard,lag is None)
        profiles.append((weight,tape))
        options = []
        for k in range(len(times)+1):
            j,wire,rounds,used,reason = t.choose("guard" if guard else "loose","fixed",k)
            options.append((gains[j],wire+rounds))
        support.append((weight,options))
    return profiles,support


def price_bounds(cases,profiles,price,threshold):
    count = len(cases[0][1])
    weight = sum(w for w,v in cases)
    mean = [0]*count
    ceiling = 0
    for (w,options),(mass,tape) in zip(cases,profiles,strict=True):
        scores = [v-price*b for v,b in options]
        peak = max(g-price*(b+r) for _,rows,__ in tape for g,b,r,j in rows)
        check(peak==max(scores) and mass==w,"announced cut contains every oracle optimum")
        ceiling += w*peak
        mean = [a+w*b for a,b in zip(mean,scores,strict=True)]
    chosen = max(range(count),key=mean.__getitem__)
    return dict(training=F(mean[threshold],weight),best_fixed=F(mean[chosen],weight),cut=chosen,
                omniscient=F(ceiling,weight))


def optimize(profiles,support,fit,budget,order=False):
    if order:
        profiles,support = profiles[::-1],support[::-1]
    start,nodes,branches = build(profiles)
    report = dict(nodes=len(nodes),branches=branches,measure=start.weight,worlds=len(profiles),prices={})
    for price in PRICES:
        m = fit["policies"][f"pooled/{budget}/{price}/fixed"]["k"]
        benchmark = price_bounds(support,profiles,price,m)
        opt = {}
        before = 0
        for loss in LIMITS:
            score = solve(start,nodes,price,loss)
            check(score>=before,"expanded worst-world budget")
            before = score
            row = evaluate(start,profiles,price,loss,score)
            if order:
                # Canonical records use forward support order.
                row = evaluate(start,profiles[::-1],price,loss,score)
            opt[str(loss)] = row
        check(benchmark["training"]<=benchmark["best_fixed"]<=opt["None"]["mean"]<=benchmark["omniscient"],
              "comparison")
        report["prices"][price] = dict(k=m,records=opt,**benchmark)
    return report
