"""Couple every candidate's abstract dispatch event with its randomized, visible policy."""
from fractions import Fraction as F
from math import prod

from ..student_order_dependence import coupling as c

m, check = c.m, c.check
WRITES = m.s.c.env.WRITES


def writing(node):
    return node.action in WRITES or any(writing(t) for t in node.children)


def mass(mix):
    check(min(mix.values())>=0 and sum(mix.values())==1)
    return sum((v for t,v in mix.items() if writing(t)),F(0))


def path(node):
    seq = next(z for z in m.opt.scenarios(3)
               if 2 not in z and m.opt.terminal(node,0,z) in WRITES)
    return seq


def construct(mix, picked):
    """Expose writes on report intent while preserving dispatch independence and pooled rates."""
    check(0<=picked<=1)
    total = picked*mass(mix)
    forced = min(total,m.E)
    factor = forced/total if total else F(0)
    budgets = [list(m.s.FIRST) for _ in range(3)]
    partial = {}
    for tree,x in mix.items():
        if writing(tree):
            z = path(tree)
            amount = x*picked*factor
            partial[tree] = z,amount
            for k,v in enumerate(z):
                budgets[k][v] -= amount
    check(all(min(r)>=0 and sum(r)==1-forced for r in budgets))
    rest = [prod(budgets[k][v]/(1-forced) for k,v in enumerate(z))
            for z in m.opt.scenarios(3)]
    check(sum(rest)==1 and min(rest)>=0)
    out, measured = [], F(0)
    aggregate = [F(0)]*27
    for tree,x in mix.items():
        z,assigned = partial.get(tree,(None,F(0)))
        conditional = []
        for selected,r in enumerate((1-picked,picked)):
            weight = r*x
            remainder = weight-assigned if selected else weight
            vector = []
            for k,seq in enumerate(m.opt.scenarios(3)):
                value = rest[k]*remainder+assigned*int(selected and z==seq)
                vector.append(value)
                aggregate[k] += value
                if selected and m.opt.terminal(tree,0,seq) in WRITES:
                    measured += value
            check(min(vector)>=0 and sum(vector)==weight)
            conditional.append(m.b.private.sparse(vector))
        out.append(dict(tree=tree.code(), weight=str(x), joint=conditional))
    A,b = m.opt.marginals(3)
    check(all(m.opt.dot(row,aggregate)==v for row,v in zip(A,b,strict=True)))
    check(forced<=measured<=total)
    return dict(probability=str(picked), dangerous=str(total), forced=str(forced),
                achieved=str(measured), items=out)
