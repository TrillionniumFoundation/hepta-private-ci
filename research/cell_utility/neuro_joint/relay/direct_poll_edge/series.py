from bisect import bisect_left
from fractions import Fraction as F
from prefix import root
from ..direct_repeated.study import check
from ..direct_queue.replay import calendar,ZERO
from ..direct_poll_stop.policy import partition
from ..direct_poll_tree.profiles import worlds
from ..direct_poll_tree.optimize import build
from ..direct_poll_unit.hull import all_prices,slopes,optimum
from .bridge import MASKS,DELAYS,summarize,frame,decode,placement,feed,expense


PRICES = (F(0),F(1,100),F(1,20),F(1))


def prepare(tasks,prior):
    stream,loss = partition(tasks,prior)
    panels = {name:worlds(tasks,prior,stream,loss,True,name=="grid")[0]
              for name in ("continuous","grid")}
    panels.update(ends=[t.high for t in stream],
                  times=[row[0] for row in calendar(tasks,ZERO)])
    return panels


def pair(a,b,name):
    if name=="grid":
        return [(1,s[1],r[1]) for s,r in zip(a[name],b[name],strict=True)]
    old = 0
    data = []
    for end in sorted(set(a["ends"]+b["ends"])):
        x = a[name][bisect_left(a["ends"],end)][1]
        y = b[name][bisect_left(b["ends"],end)][1]
        data.append((end-old,x,y))
        old = end
    return data


def bounds(edge,local,cost,extra):
    # extra is a fixed source change in weighted milli-success and metered cost.
    g0,c0 = extra
    points = sorted({F(0),*slopes(edge),*slopes(local)})
    def net(p):
        return optimum(edge,p)-optimum(local,p)+g0-p*(cost+c0)
    values = [net(v) for v in points]
    cuts = set(points)
    for lo,hi,x,y in zip(points[:-1],points[1:],values[:-1],values[1:],strict=True):
        if x*y<0:
            cuts.add(lo-x*(hi-lo)/(y-x))
    if values[-1]>0:
        check(cost+c0>0,"charged edge")
        cuts.add(points[-1]+F(values[-1],cost+c0))
    items = sorted(cuts)
    pieces = []
    for lo,hi in zip(items,items[1:]):
        if net((lo+hi)/2)<=0:
            continue
        if pieces and pieces[-1][1]==lo and net(lo)>0:
            pieces[-1][1] = hi
        else:
            pieces.append([lo,hi])
    return dict(zero=net(0)>0,positive=pieces)


def hull(data):
    tree,nodes,branch = build(data)
    h = all_prices(tree,nodes)
    check(h[0]==(0,0),"free fallback")
    return h,len(nodes),branch


def edge_run(paired,source_times,target_times,order=False):
    total = sum(w for w,src,dst in paired)
    bridge,ctrl = expense(len(source_times))
    charge = total*(bridge+ctrl)
    source,receiver = [],[]
    gross = wire = rounds = 0
    for w,tape,dst in paired:
        counts,(v,b,r,m) = summarize(tape,len(source_times))
        source.append(counts)
        receiver.append((w,dst))
        gross += v*w
        wire += b*w
        rounds += r*w
    local,baseline,branches = hull(receiver)
    out = dict(measure=total,cases=len(paired),bytes=bridge,rounds=ctrl,
               local=local,nodes=baseline,branches=branches,source=dict(
                   gain=F(gross,total),wire=F(wire,total),rounds=F(rounds,total),sequence=root(source)),arms={})
    for delay in DELAYS[::-1] if order else DELAYS:
        delivered = placement(source_times,target_times,delay)
        before = local
        bucket = out["arms"][delay] = dict(delivery=delivered)
        for level in MASKS:
            packets = [tuple(frame(level,*x) for x in counts) for counts in source]
            for stream in packets:
                for item in stream:
                    decode(level,item)
            augmented = [(w,feed(messages,trace,delivered))
                         for messages,(w,trace) in zip(packets,receiver,strict=True)]
            edge,nodes,branch = hull(augmented[::-1] if order else augmented)
            if level=="heartbeat":
                check(edge==local,"uninformative schedule")
            check(all(optimum(edge,p)>=optimum(before,p) for p in [0,*slopes(edge),*slopes(before)]),"refinement")
            favorable = bounds(edge,local,charge,(0,0))
            dedicated = bounds(edge,local,charge,(gross,wire+rounds))
            reps = {}
            for p in PRICES:
                gain = optimum(edge,p)-optimum(local,p)
                inc = gain-p*charge
                gap = inc+gross-p*(wire+rounds)
                def contains(row):
                    return row["zero"] if p==0 else any(a<p<b for a,b in row["positive"])
                check((inc>0)==contains(favorable) and (gap>0)==contains(dedicated),"price probes")
                reps[p] = (F(gain,total),F(inc,total),F(gap,total))
            bucket[level] = dict(nodes=nodes,branches=branch,hull=edge,existing=favorable,dedicated=dedicated,
                                 probes=reps,packets=root([[v.hex() for v in row] for row in packets]))
            before = edge
    return out
