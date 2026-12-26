"""Enumerate all balanced scopes without group labels. No text in the combinatorial study."""
from collections import Counter
from fractions import Fraction as F
from itertools import combinations
from math import comb,fsum,isclose


def partitions(pool,w):
    if w<=0 or len(pool)%w:
        raise ValueError("group size")
    if not pool:
        yield ()
        return
    a,*rest = pool
    for peers in combinations(rest,w-1):
        left = tuple(i for i in rest if i not in peers)
        for tail in partitions(left,w):
            yield ((a,*peers),)+tail


def similarity(blocks):
    profiles = [Counter(c.relation for c in b) for b in blocks]
    return {(i,j):sum(p[r]*q[r] for r in p) for i,p in enumerate(profiles)
            for j,q in enumerate(profiles) if i<j}


def analyse(n,w,edges,similar,den=320):
    if not 1<=w<=n or n%w or den<1 or any(a==b or not 0<=a<n or not 0<=b<n
            or cost<0 for a,b,cost in edges):
        raise ValueError("inconsistent")
    # Exact means under balanced assignment. No independence across queries is assumed.
    p = F(w-1,n-1) if n>1 else F()
    degrees = [len({b for a,b,_ in edges if a==i}) for i in range(n)]
    mean_any = sum(1-F(comb(n-1-z,w-1),comb(n-1,w-1)) for z in degrees)
    sub = {}
    for group in combinations(range(n),w):
        costs = [[loss for a,b,loss in edges if a==i and b in group] for i in group]
        risk = [fsum(z) for z in costs]
        overlap = sum(similar[i,j] for i,j in combinations(group,2))
        sub[group] = (sum(map(len,costs)),fsum(risk),sum(bool(z) for z in costs),
                      sum(20*len(z)<=den and x<=den*.005 for z,x in zip(costs,risk,strict=True)),
                      overlap)
    count = good = allgood = affected = visits = individual = 0
    worst,best,blind = None,None,None
    scores = []
    hist = Counter()
    def record(t):
        c,x,y,q,o = t
        return dict(changed=c,sum_kl=x,kl=x/(n*den),affected=y,passing=q,overlap=o)
    for groups in partitions(tuple(range(n)),w):
        totals = tuple(map(sum,zip(*(sub[g] for g in groups))))
        c,x,y,q,o = totals
        count += 1
        good += int(20*c<=n*den and x<=.005*n*den)
        allgood += int(q==n)
        affected += y
        individual += q
        visits += c
        hist[c] += 1
        scores.append(x)
        if best is None or x<best[1]:
            best = totals
        if worst is None or x>worst[1]:
            worst = totals
        if blind is None or o<blind[4]:
            blind = totals
    mean_loss = float(p)*fsum(z for _,_,z in edges)
    if not (F(visits,count)==p*len(edges) and F(affected,count)==mean_any and
            isclose(fsum(scores)/count,mean_loss,abs_tol=1.e-12)):
        raise ValueError("disagreement with uniform law")
    return dict(width=w,partitions=count,pair=str(p),mean_changed=str(p*len(edges)),
            mean_affected=str(mean_any),mean_kl=mean_loss/(n*den),pass_global=good,pass_all=allgood,
            pass_individual=individual,blind=record(blind),minimum=record(best),maximum=record(worst),
            count_hist={str(k):v for k,v in hist.items()},
            kl_quantiles=[sorted(scores)[int(q*(count-1))]/(n*den) for q in (.05,.5,.95)])
