from collections import defaultdict
from itertools import product
from math import prod
from ..direct_repeated.study import check,IDS,bit
from ..direct_needed_bits.certificate import forced


def inequalities(prior,actions,context,truth):
    unique = {}
    for (remaining,items),action in zip(context,actions,strict=True):
        if not remaining:
            continue
        winner = action[2]
        mass = [1]*3
        for _,i,w in items:
            mass[i] += w
        for j in IDS:
            if j==winner:
                continue
            goal = mass[winner]*(prior[j]+mass[j]-1)-mass[j]*prior[winner]
            threshold = -((-goal)//1) if winner<j else goal//1+1
            if threshold<=0:
                continue
            coeff = {}
            for s,i,w in items:
                if i==winner and truth[s]:
                    coeff[s] = w*mass[j]
                if i==j and not truth[s]:
                    coeff[s] = w*mass[winner]
            key = tuple(sorted(coeff.items()))
            unique[key] = max(unique.get(key,0),int(threshold))
    return sorted((list(c),g) for c,g in unique.items())


def holds(rows,subset):
    return all(sum(a for j,a in coeff if j in subset)>=g for coeff,g in rows)


def apply(prior,actions,context,truth,paid,anchor):
    available = {}
    for (remaining,items),action in zip(context,actions,strict=True):
        for seq,_,_ in items:
            if seq in paid:
                available[seq] = truth[seq]
        check(forced(prior,items,available,remaining,anchor)==action[2],"sufficient actions")
    check(set(available)==set(paid),"every purchase arrived")


def reports(tasks,actions,context):
    truth = {}
    for _,items in context:
        for seq,_,_ in items:
            if seq not in truth:
                k,t,i = actions[seq][:3]
                truth[seq] = bit(tasks[k][i][t])
    return truth


def earliest(rows,actions,truth,cap=100000):
    kinds = defaultdict(list)
    for seq,z in truth.items():
        kinds[actions[seq][2],z].append(seq)
    space = prod(len(v)+1 for v in kinds.values())
    if space>cap:
        return dict(space=space,minimum=None)
    best = len(truth)+1
    for sizes in product(*(range(len(v)+1) for v in kinds.values())):
        if sum(sizes)>=best:
            continue
        picked = {seq for v,n in zip(kinds.values(),sizes,strict=True) for seq in v[:n]}
        if holds(rows,picked):
            best = sum(sizes)
    check(best<=len(truth),"earliest search")
    return dict(space=space,minimum=best)
