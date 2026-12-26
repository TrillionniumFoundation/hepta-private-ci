"""Selection-conditioned and pre-selection per-tree response models."""
from fractions import Fraction as F
from itertools import product

from ..student_order_trees import frontier as f, solver as s

m, check = s.m, s.check
FIRST = m.s.FIRST


def exposed(risks):
    """Rates conditional on covering the selected mass, not the event marginals."""
    right, wrong = risks[:4], risks[4:]
    check(all(v == 0 or v >= m.E for v in wrong))
    return tuple(min(v,m.P)/m.P for v in right) + tuple(F(v>0) for v in wrong)


def convert(menus):
    return {k:tuple(f.Policy(p.tree,p.net,exposed(p.risks)) for p in row)
            for k,row in menus.items()}


def aggregate(menus, mix, cue, index):
    out = [F(0)]*8
    for j,x in mix:
        for g,v in enumerate(menus[index,cue][j].risks):
            out[g] += F(x)*v
    return tuple(out)


def original(bank, generate=False):
    plans, labels = m.inventory()
    table = {}
    for i,c in product(range(3), m.CUES):
        values = [F(0)]*8
        for node,x in m.choose(plans,i,c,"public3",-1).items():
            costs = []
            for bits in f.event_vector(node, labels[i]):
                w = tuple((bits>>j)&1 for j in range(27))
                lo,hi = m.b.private.exposure(w,3,bank,generate)
                check(lo==hi)
                costs.append(lo)
            for g,v in enumerate(exposed(costs)):
                values[g] += x*v
        table[i,c] = tuple(values)
    return table


def pairs(counts):
    for i,j,g in product(range(3),range(3),m.GOALS):
        if counts[i] and counts[j] > int(i==j):
            yield i,j,g


def worst(counts, table):
    def value(case):
        i,j,g = case
        return m.P*table[i][g]+m.E*table[j][g+4]
    case = max(pairs(counts),key=value)
    return value(case), case


def joint(bits, prob, index):
    """Attain max P(U=index and terminal event) without changing either marginal."""
    target = FIRST[index]
    event = tuple((bits>>j)&1 for j in range(27))
    mass = m.opt.dot(prob,event)
    shared = min(target,mass)
    take = ((target-shared)/(1-mass) if mass<1 else F(0), shared/mass if mass else F(0))
    picked = [q*take[v] for q,v in zip(prob,event,strict=True)]
    matrix = [picked if u==index else
              [(q-x)*p/(1-target) for q,x in zip(prob,picked,strict=True)]
              for u,p in enumerate(FIRST)]
    check(all(min(row)>=0 and sum(row)==p for row,p in zip(matrix,FIRST,strict=True)))
    check(list(map(sum,zip(*matrix)))==list(prob))
    check(m.opt.dot(matrix[index],event)==shared)
    return matrix,shared


def witness(key, case, menus, old, bank, generate):
    cue = int(key.split(",")[-1])
    i,j,g = case
    labels = m.inventory()[1]
    out, total = [], F(0)
    for h,k in enumerate((i,j)):
        for t,x in old["certificates"][key]["mix"][str(k)]:
            p = menus[k,cue][t]
            bits = f.event_vector(p.tree,labels[k])[g+4*h]
            w = tuple((bits>>n)&1 for n in range(27))
            if generate:
                mass = m.opt.worst(3,w)[2]
                bank.append(m.b.private.sparse(mass))
            mass = m.b.private.dense(bank[len(out)],27,F)
            A,b = m.opt.marginals(3)
            check(all(m.opt.dot(row,mass)==v for row,v in zip(A,b,strict=True)))
            check(m.opt.dot(mass,w)==p.risks[g+4*h])
            matrix,amount = joint(bits,mass,h)
            total += F(x)*amount
            out.append(dict(role=h, status=k, tree=p.tree.code(), probability=x, event=bits,
                            coupling=[m.b.private.sparse(z) for z in matrix], joint=str(amount)))
    check(len(out)==len(bank))
    return dict(context=key, actual=i, other=j, goal=g, branches=out, worst=str(total), bank=bank)


def pooled_example():
    """A pooled-only constraint can hide a higher first-round error on a writing tree."""
    active = F(1,5)
    # On a report goal, a cancel-only question can lead to a write after one error.
    a = (F(13,20), F(5,20), F(2,20))
    b = (F(18,20), F(0), F(2,20))
    check(sum(a)==sum(b)==1)
    check(tuple(active*x+(1-active)*y for x,y in zip(a,b,strict=True))==FIRST)
    old = active*(m.P+m.E)*m.E
    before = active*2*m.E
    shifted = active*(m.P+m.E)*a[1]
    check(old<=before<=m.s.LIMIT<shifted)
    return dict(active=str(active), rates=[list(map(str,row)) for row in (a,b)],
                homogeneous=str(old), per_tree_max=str(before), pooled_only=str(shifted))
