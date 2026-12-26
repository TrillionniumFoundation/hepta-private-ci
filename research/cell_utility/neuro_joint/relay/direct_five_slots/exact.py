"""Exact count-matched counterfactual placement distributions."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from itertools import product
from math import comb
from prefix import root
from ..direct_repeated.study import IDS,check,bit


def scored(table,path,anchor,leader):
    delta_net = delta_hits = delta_steps = 0
    last = leader
    for k,i in enumerate(path):
        delta_hits += table[k][i]-table[k][anchor]
        delta_steps += last!=i
        last = i
    delta_steps -= int(leader!=anchor)
    delta_net = 10*delta_hits-delta_steps
    return delta_hits,delta_net


def matrix(tasks,dates):
    rows = defaultdict(list)
    for _,k,t,_,_ in dates:
        rows[k].append(tuple(bit(tasks[k][i][t]) for i in IDS))
    check(all(len(x)==4 for x in rows.values()),"four times")
    return list(rows.values())


def alternatives(anchor):
    return tuple(i for i in IDS if i!=anchor)


def quotas(path,anchor):
    return tuple(path.count(i) for i in alternatives(anchor))


def distribution(rows,anchor,leader,limit=5):
    check(4*len(rows)>=limit,"budget")
    dp = Counter({(0,0,0,0):1})
    for table in rows:
        task = Counter()
        for path in product(IDS,repeat=4):
            i,j = quotas(path,anchor)
            h,q = scored(table,path,anchor,leader)
            task[i,j,h,q] += 1
        future = Counter()
        for (i,j,h,q),count in dp.items():
            for (a,b,r,s),weight in task.items():
                if i+j+a+b<=limit:
                    future[i+a,j+b,h+r,q+s] += count*weight
        dp = future
    result = defaultdict(Counter)
    for (i,j,h,q),weight in dp.items():
        result[i,j][h,q] += weight
    n = 4*len(rows)
    for i in range(limit+1):
        for j in range(limit+1-i):
            check(sum(result[i,j].values())==comb(n,i)*comb(n-i,j),"placement mass")
    return result


def convolve(a,b):
    out = Counter()
    for (x,y),m in a.items():
        for (u,v),n in b.items():
            out[x+u,y+v] += m*n
    check(sum(out.values())==sum(a.values())*sum(b.values()),"product mass")
    return out


def describe(scores,h,q,full=False):
    total = sum(scores.values())
    result = dict(total=total,threshold=[h,q],digest=root(sorted((i,j,n) for (i,j),n in scores.items())))
    if full:
        result["histogram"] = sorted((i,j,n) for (i,j),n in scores.items())
    for side,field,threshold in ((0,"solved",h),(1,"net10",q)):
        values = Counter()
        for pair,n in scores.items():
            values[pair[side]] += n
        result[field] = dict(min=min(values),max=max(values),mean=F(sum(j*n for j,n in values.items()),total),
                             better=sum(n for j,n in values.items() if j>threshold),equal=values[threshold],
                             worse=sum(n for j,n in values.items() if j<threshold))
    return result
