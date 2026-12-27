"""All labelled trees, structural choices and outcome-informed upper bounds."""
from collections import Counter
from fractions import Fraction as F
from itertools import product
from ..direct_repeated.study import check
from ..direct_cancel_value.replay import q


LIMITS = tuple(product(range(2,8),(2,3,7)))
STAR = (0,)*7
TREE = tuple((i-1)//2 for i in range(1,8))


def decode(word):
    n = len(word)+2
    degree = [1]*n
    for i in word:
        degree[i] += 1
    adj = [[] for i in degree]
    for u in word:
        v = degree.index(1)
        adj[u].append(v)
        adj[v].append(u)
        degree[u] -= 1
        degree[v] -= 1
    u,v = (i for i,d in enumerate(degree) if d)
    adj[u].append(v)
    adj[v].append(u)
    order = [0]
    parent = [-1]*n
    for i in order:
        for j in adj[i]:
            if j!=parent[i]:
                order.append(j)
                parent[j] = i
    return tuple(parent[1:]),order


def shape(p,order=None):
    n = len(p)+1
    children = range(1,n)
    if order is None:
        order = [0]
        for i in order:
            order.extend(j for j in children if p[j-1]==i)
        check(len(order)==n,"invalid tree")
    masks = [0]+[1<<(j-1) for j in children]
    degree = [0]+[1]*(n-1)
    heights = [0]*n
    for j in reversed(order[1:]):
        i = p[j-1]
        degree[i] += 1
        masks[i] |= masks[j]
        heights[i] = max(heights[i],heights[j]+1)
    cuts = masks[1:]
    slots = [d*(n-d) for d in map(int.bit_count,cuts)]
    return (max(slots),sum(slots),heights[0],max(degree),p),cuts,degree


def describe(p):
    key,cuts,degree = shape(p)
    peaks = [max(d*92-42*(i==j or i==parent) for i,d in enumerate(degree))
             for j,parent in enumerate(p,1)]
    return dict(parents=list(p),cuts=cuts,degree=degree,healthy_peak=max(degree)*92,
                failure_peaks=peaks,slots=key[0],sum_slots=key[1],depth=key[2])


def census(ranked=None,n=8,limits=LIMITS):
    # Store winners within exact (degree,depth) buckets. Each capped
    # optimum is one of these winners under the same total order.
    ranks = ranked if ranked is not None else [[0]*(1<<(n-1))]
    counts = Counter()
    optima = [{} for _ in ranks]
    union = set()
    for word in product(range(n),repeat=n-2):
        p,order = decode(word)
        key,cuts,_ = shape(p,order)
        bucket = key[3],key[2]
        counts[bucket] += 1
        union.update(cuts)
        for winners,rank in zip(optima,ranks,strict=True):
            value = -min(map(rank.__getitem__,cuts)),key
            if bucket not in winners or winners[bucket]>value:
                winners[bucket] = value
    check(len(union)==(1<<(n-1))-1,"coverage")
    result = {}
    for d,h in limits:
        active = [k for k in counts if k[0]<=d and k[1]<=h]
        winners = [min(w[k] for k in active)[1][-1] for w in optima] if active else []
        result[f"{d}/{h}"] = dict(count=sum(counts[k] for k in active),winners=winners)
    return result


def structural():
    rows = {}
    for k,v in census().items():
        d,h = map(int,k.split("/"))
        m = (7+d-1)//d
        desc = describe(v["winners"][0]) if v["count"] else None
        check(bool(desc)==(d>2 or h>=4),"feasible")
        if desc:
            check(desc["slots"]==m*(8-m),"centroid bound")
        rows[k] = dict(count=v["count"],chosen=desc)
    check(rows["7/7"]["count"]==8**6 and rows["7/2"]["chosen"]["parents"]==list(STAR),"enumeration")
    return rows


def rank(values):
    lookup = {v:i for i,v in enumerate(sorted(set(values)))}
    return [lookup[v] for v in values]


def metric(parent,values):
    desc = describe(parent)
    gains = [values[i] for i in desc["cuts"]]
    return dict(parents=list(parent),worst=q(min(gains)),mean=q(sum(gains,F(0))/len(gains)),
                worst_links=[i for i,g in enumerate(gains,1) if g==min(gains)],
                gains=list(map(q,gains)))


def optimize(choices,panels):
    sets = {k:v[0] for k,v in panels.items()}
    common = ("fixed/all/all","reverse/all/all","fixed/all/unseen","reverse/all/unseen")
    sets["common"] = [min(sets[k][i]/panels[k][1] for k in common) for i in range(128)]
    records = census([rank(values) for values in sets.values()])
    out = {}
    for index,(tag,values) in enumerate(sets.items()):
        frontier = {}
        for k,info in choices.items():
            check(info["count"]==records[k]["count"],"search")
            if not info["count"]:
                continue
            best = records[k]["winners"][index]
            live = tuple(info["chosen"]["parents"])
            a = min(values[i] for i in shape(best)[1])
            b = min(values[i] for i in shape(live)[1])
            check(a>=b,"oracle")
            frontier[k] = dict(best=metric(best,values),live=metric(live,values),gap=q(a-b))
        out[tag] = dict(tree=metric(TREE,values),star=metric(STAR,values),timely=q(values[0]),
                        masks=list(map(q,values)),frontier=frontier)
    return out