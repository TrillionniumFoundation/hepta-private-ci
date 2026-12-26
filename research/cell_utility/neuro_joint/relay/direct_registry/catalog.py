"""Finite action catalogs. Python integer masses keep both optimization and ties exact."""
from collections import Counter,defaultdict
from math import comb,lcm

from stream_owner import require
from ..direct_observe.measure import inspect_episode


METRICS = ("episodes","rows","represented","correct")


def bit(i):
    return 1<<(i-1) if i else 0


def masks(registry):
    return {name:bit(i) for i,name in enumerate(registry,1)}


def actions(registry,mask):
    return {k:k for k,b in masks(registry).items() if b&mask}


def prepare(episodes,bits,hints=None):
    """Construct only episode masks, target counts and visible predictions."""
    if hints is not None:
        require(len(episodes)==len(hints),"alignment")
    records = []
    for i,(key,ep) in enumerate(episodes):
        labels,unknown = inspect_episode(ep,bits)
        require(not unknown,"unsupported full profile")
        mask = 0
        for m in ep["messages"]:
            if m["role"]=="assistant":
                for call in m.get("tool_calls") or ():
                    mask |= bits[call["name"]]
        predictions = []
        if hints is not None:
            denied,values = hints[i]
            require(denied is None,"missing full episode")
            for pos,y in labels.items():
                p = values[pos]
                if p is not None:
                    require(type(p) is int and 0<=p<=len(bits),"output")
                    predictions.append((bit(p),int(bool(p)==y)))
        records.append((key,mask,len(labels),predictions))
    return records


def masses(records):
    sizes = Counter()
    for key,_,n,_ in records:
        sizes[key] += n
    positive = [n for n in sizes.values() if n]
    require(positive,"no targets")
    unit = lcm(*positive)
    denominator = unit*len(positive)
    values = defaultdict(lambda:[0]*4)
    for key,mask,n,predictions in records:
        values[mask][0] += 1
        if n:
            scale = unit//sizes[key]
            values[mask][1] += n*scale
            for extra,correct in predictions:
                row = values[mask|extra]
                row[2] += scale
                row[3] += scale*correct
    return dict(values),(len(records),denominator,denominator,denominator)


def zeta(hist,k):
    require(1<=k<=15,"catalog")
    size = 1<<k
    rows = [[0]*size for _ in METRICS]
    for mask,v in hist.items():
        require(0<=mask<size,"subset")
        for r,t in zip(rows,v,strict=True):
            require(type(t) is int and t>=0,"integer masses")
            r[mask] = t
    for row in rows:
        for i in range(k):
            step = 1<<i
            for start in range(0,size,step*2):
                for source in range(start,start+step):
                    row[source+step] += row[source]
    return rows


def uniform(hist,b,k):
    # Count supersets of each required set, not observed events in the zeta table.
    total = [0]*4
    for mask,values in hist.items():
        n = mask.bit_count()
        if n<=b:
            freq = comb(k-n,b-n)
            for j,mass in enumerate(values):
                total[j] += mass*freq
    return total


def groups(k):
    bags = [[] for _ in range(k+1)]
    for m in range(1<<k):
        bags[m.bit_count()].append(m)
    return bags


def choose(hist,table,k):
    frequency = [sum(v[0] for m,v in hist.items() if (1<<i)&m) for i in range(k)]
    order = sorted(range(k),key=lambda i:-frequency[i])
    choices = {}
    for b,bag in enumerate(groups(k)):
        if not b:
            continue
        best = max(bag,key=table[1].__getitem__)
        choices[b] = dict(chosen=best,frequent=sum(1<<i for i in order[:b]),official=(1<<b)-1)
        require(all(v.bit_count()==b for v in choices[b].values()),"approval budget")
    return choices


def ratio(vector,denom):
    out = dict(zip(METRICS,(x/y for x,y in zip(vector,denom,strict=True)),strict=True))
    out["charged"] = (denom[3]-vector[3])/denom[3]
    require(0<=out["correct"]<=out["represented"]<=out["rows"]<=1 and 0<=out["episodes"]<=1,
            "mass order")
    return out


def at(table,denom,mask):
    return ratio([row[mask] for row in table],denom)


def results(hist,table,denom,choices,k):
    output = {}
    for b,bag in enumerate(groups(k)):
        if not b:
            continue
        total = uniform(hist,b,k)
        mult = len(bag)
        require(mult==comb(k,b) and total==[sum(row[s] for s in bag) for row in table],
                "cardinality mean")
        scores = {name:at(table,denom,mask) for name,mask in choices[b].items()}
        scores["uniform"] = ratio(total,[v*mult for v in denom])
        chosen = choices[b]["chosen"]
        frequent = choices[b]["frequent"]
        ranks = {}
        wins = True
        for i in (1,3):
            mass = table[i]
            x = mass[chosen]
            high = max(mass[s] for s in bag)
            ranks[METRICS[i]] = dict(higher=sum(mass[s]>x for s in bag),equal=sum(mass[s]==x for s in bag),
                                      max=high/denom[i],gap=(high-x)/denom[i])
            wins = wins and x>mass[frequent] and mult*x>total[i]
        output[b] = dict(count=mult,policies=scores,distribution=ranks,strict=bool(wins))
    return output
