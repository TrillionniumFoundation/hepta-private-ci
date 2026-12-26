from fractions import Fraction as F
from itertools import accumulate
from ..direct_repeated.study import IDS,ranking,check


def bounds(prior,items,known):
    # A unit of mass at the training rate, then one or two for every receipt.
    mass,base,available = [1]*3,list(prior),[0]*3
    for seq,i,w in items:
        mass[i] += w
        if seq in known:
            base[i] += w*known[seq]
        else:
            available[i] += w
    lo = tuple(base[i]/mass[i] for i in IDS)
    hi = tuple((base[i]+available[i])/mass[i] for i in IDS)
    return lo,hi


def beats(i,u,j,v):
    return u>v or u==v and i<j


def forced(prior,items,known,remaining,anchor):
    if not remaining:
        return anchor
    lo,hi = bounds(prior,items,known)
    i = ranking(lo)[0]
    if all(j==i or beats(i,lo[i],j,hi[j]) for j in IDS):
        return i
    return None


def smallest(prior,items,truth,remaining,anchor):
    if not remaining:
        return 0
    winner = forced(prior,items,truth,remaining,anchor)
    mass = [1]*3
    helpful = [[] for _ in IDS]
    for seq,i,w in items:
        mass[i] += w
        if truth[seq]==int(i==winner):
            helpful[i].append(w)
    weight = [list(accumulate(sorted(h,reverse=True),initial=0)) for h in helpful]
    cheapest = len(items)+1
    for p,addition in enumerate(weight[winner]):
        u = (prior[winner]+addition)/mass[winner]
        cost = p
        for j in IDS:
            if j==winner:
                continue
            for q,removed in enumerate(weight[j]):
                v = (prior[j]+mass[j]-1-removed)/mass[j]
                if beats(winner,u,j,v):
                    cost += q
                    break
            else:
                cost = len(items)+1
                break
        cheapest = min(cheapest,cost)
    check(cheapest<=len(items),"complete disclosure")
    return cheapest


def pivotal(prior,items,truth,remaining,anchor):
    if not remaining:
        return set()
    lo,hi = bounds(prior,items,truth)
    check(lo==hi,"truth")
    current = ranking(lo)[0]
    mass = [1]*3
    for _,i,w in items:
        mass[i] += w
    changes = set()
    for seq,i,w in items:
        altered = list(lo)
        altered[i] += F((1-2*truth[seq])*w,mass[i])
        if ranking(altered)[0]!=current:
            changes.add(seq)
    return changes
