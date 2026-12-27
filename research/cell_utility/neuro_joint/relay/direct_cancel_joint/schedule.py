"""Layered lower-bound schedules and an exact finite LP verifier."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from itertools import combinations,product
from math import lcm,prod
import numpy as np
from scipy.optimize import linprog
from ..direct_repeated.study import check
from ..direct_cancel_match.couple import occupancy


def split(rows,forced):
    by = defaultdict(list)
    for i,row in rows.items():
        for key in row:
            if key not in forced:
                by[key].append(i)
    remaining = set(rows)
    for i in rows:
        if i not in remaining:
            continue
        stack = [i]
        remaining.remove(i)
        group = []
        while stack:
            v = stack.pop()
            group.append(v)
            for key in rows[v]:
                for u in by.pop(key,()):
                    if u in remaining:
                        remaining.remove(u)
                        stack.append(u)
        yield tuple(sorted(group))


def price(outcome,forced):
    return len(set(outcome)-forced)


def validate(rows,forced,table):
    check(sum(table.values())==1 and min(table.values())>0,"weights")
    for out in table:
        check(len(out)==len(rows),"targets")
    for i,row in enumerate(rows):
        counts = Counter()
        for out,w in table.items():
            counts[out[i]] += w
        check(counts=={x:F(1,len(row)) for x in row},"marginal")
    return sum(prob*price(out,forced) for out,prob in table.items())


def lower(rows,forced):
    masses = defaultdict(F)
    for row in rows:
        for x in row:
            if x not in forced:
                masses[x] = max(masses[x],F(1,len(row)))
    return sum(masses.values(),F(0))


def layers(rows,forced,budget=30000):
    width = lcm(*map(len,rows))
    if width>12 or len(rows)>120:
        return {},0
    freq = Counter(x for row in rows for x in row if x not in forced)
    shared = [[x for x in row if freq[x]>1] for row in rows]
    order = sorted(range(len(rows)),key=lambda i:(len(rows[i]),-len(shared[i]),i))
    slots = frozenset(range(width))
    choices = [[None]*width for _ in rows]
    windows = {}
    steps = 0

    def visit(p):
        if p==len(rows):
            return True
        i = order[p]
        count = width//len(rows[i])
        common = sorted(shared[i],key=lambda x:(x not in windows,-freq[x]))
        private = [x for x in rows[i] if x not in common]

        def fill(j,unused):
            nonlocal steps
            if j==len(common):
                for h,t in enumerate(sorted(unused)):
                    choices[i][t] = private[h//count]
                return visit(p+1)
            x = common[j]
            create = x not in windows
            available = sorted(unused&windows.get(x,slots))
            options = combinations(available,count)
            if p==0:
                options = (available[:count],)
            for pick in options:
                if steps>=budget:
                    return False
                steps += 1
                for t in pick:
                    choices[i][t] = x
                mask = frozenset(pick)
                if create:
                    windows[x] = mask
                if fill(j+1,unused-mask):
                    return True
                if create:
                    del windows[x]
            return False
        return fill(0,slots)
    if not visit(0):
        return {},steps
    table = {out:F(n,width) for out,n in Counter(zip(*choices)).items()}
    check(validate(rows,forced,table)==lower(rows,forced),"tight")
    return table,steps


def verifier(rows,forced,table,dual):
    value = validate(rows,forced,table)
    check(len(rows)==len(dual) and all(set(d)==set(r) for d,r in zip(dual,rows)),"dual length")
    dual_value = sum(sum(w.values())/len(row) for w,row in zip(dual,rows))
    check(dual_value==value,"gap")
    for v in product(*rows):
        check(sum(row[x] for row,x in zip(dual,v))<=price(v,forced),"dual")
    return value


def lp(rows,forced,limit=20000):
    if prod(map(len,rows))>limit:
        return {},()
    paths = list(product(*rows))
    cols = [(i,x) for i,row in enumerate(rows) for x in row]
    a = np.asarray([[int(v[i]==x) for v in paths] for i,x in cols],dtype=float)
    b = [1/len(rows[i]) for i,x in cols]
    costs = [price(v,forced) for v in paths]
    sol = linprog(costs,A_eq=a,b_eq=b,method="highs-ds",options={"presolve":True})
    if not sol.success:
        return {},()
    def recover(value):
        return F(float(value)).limit_denominator(1000000)
    table = {v:recover(w) for v,w in zip(paths,sol.x) if recover(w)}
    dual = [{} for row in rows]
    for (i,x),w in zip(cols,sol.eqlin.marginals):
        dual[i][x] = recover(w)
    try:
        verifier(rows,forced,table,dual)
    except ValueError:
        return {},()
    return table,dual


def draw(rows,table,rng):
    if not table:
        return tuple(row[rng.randrange(len(row))] for row in rows)
    normal = lcm(*(w.denominator for w in table.values()))
    u = rng.randrange(normal)
    for out,w in table.items():
        u -= int(w*normal)
        if u<0:
            return out
    raise ValueError("sample")


def allocate(rows,rng):
    check(all(1<=len(row)<=4 and len(set(row))==len(row) for row in rows.values()),"input")
    forced = {row[0] for row in rows.values() if len(row)==1}
    stats = Counter(forced=len(forced),expected_calls=F(len(forced)),lower=F(len(forced)),
                    simple=F(len(forced)),buyers=len(rows))
    selected,laws = {},[]
    for ids in split(rows,forced):
        part = [rows[i] for i in ids]
        bound = lower(part,forced)
        stats["simple"] += bound
        stats["components"] += 1
        if len(ids)>1:
            stats["linked_buyers"] += len(ids)
        table,n = layers(part,forced)
        stats["steps"] += n
        if table:
            stats["layered"] += 1
            cost = bound
        else:
            table,dual = lp(part,forced)
            if table:
                stats["lp"] += 1
                cost = bound = verifier(part,forced,table,dual)
            else:
                stats["unresolved"] += 1
                occ,_ = occupancy({i:rows[i] for i in ids})
                cost = sum((p for x,p in occ.items() if x not in forced),F(0))
        stats["expected_calls"] += cost
        stats["lower"] += bound
        selected.update(zip(ids,draw(part,table,rng),strict=True))
        laws.append((ids,table))
    return selected,laws,stats
