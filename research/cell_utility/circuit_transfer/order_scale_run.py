"""Reproduce the scale checks in ORDER_SCALE_PLAN.md with bounded memory."""
from collections import Counter
import json
import random
import order_scale as graph


def panel(worlds,exact):
    hist = {}
    def add(name,number):
        hist.setdefault(name,Counter())[number] += 1

    for w in worlds:
        graph.check(w)
        r = graph.backward(w)
        t = graph.tournament(r)
        ensure = graph.ensure
        ensure(all((a&b)==a for a,b in zip(w,t)))
        complete = graph.extension(t)
        if complete is not None:
            ensure(graph.legal(complete,w))
        add("cycle",int(complete is None))
        add("true",graph.edges(w))
        add("before",graph.edges(t)-graph.edges(w))
        greedy = graph.extension(r)
        ensure(graph.legal(greedy,w))
        more = len(graph.targets(greedy,r))
        add("greedy",more)
        add("prefix",graph.fixed(w))
        count,extra = graph.active(w,"short")
        add("short",count)
        add("extra",extra)
        if exact:
            optimal = graph.offline(w)
            selected,order = graph.schedule(w)
            ensure(len(selected)==optimal<=min(more,count))
            a = list(t)
            for i,j in selected:
                ensure(a[i]&(1<<j) and not (w[i]&(1<<j)))
                a[i] ^= 1<<j
            ensure(graph.legal(order,a))
            add("minimum",optimal)
            add("short_miss",int(count>optimal))
            for policy in ("first","popular"):
                v,e = graph.active(w,policy)
                ensure(v>=optimal and e>=0)
                add(policy,v)
                add(policy+"_extra",e)
    result = {}
    for k,h in hist.items():
        result[k] = dict(total=sum(i*j for i,j in h.items()),max=max(h))
        if exact:
            result[k]["hist"] = {str(i):v for i,v in sorted(h.items())}
    result["count"] = sum(hist["cycle"].values())
    return result


def families():
    data = {}
    for n in range(3,17):
        w = tuple(1<<(i-2) if i%3==2 else 0 for i in range(n))
        nested = graph.nested(n)
        vals = [graph.offline(t) for t in (w,nested)]
        graph.ensure(vals==[n//3,(n-1)**2//4])
        data[str(n)] = vals
    return data


def report():
    rng = random.Random(11203)
    exact = {str(n):panel(graph.all_orders(n),True) for n in (4,5,6)}
    sampled = {}
    for n in (8,12,16,24,32):
        for p in (5,20,50):
            sampled[f"{n}/{p}"] = panel((graph.draw(n,p/100,rng) for _ in range(256)),False)
    return dict(exact=exact,sampled=sampled,families=families())


def wire(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"))+"\n"


if __name__=="__main__":
    print(wire(report()),end="")
