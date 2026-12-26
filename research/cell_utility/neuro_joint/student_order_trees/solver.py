"""Exact nonnegative simplex with no-write probabilities represented by per-class slack."""
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import product

from .frontier import check, m

Z, O = F(0), F(1)


@dataclass(frozen=True)
class Program:
    base: F
    safe: dict
    columns: tuple
    labels: tuple
    gain: tuple
    matrix: tuple
    limits: tuple


def build(counts, cue, menus):
    n = sum(counts)
    active = tuple(i for i,k in enumerate(counts) if k)
    groups = {i: menus[i, cue] for i in active}
    safe = {}
    base = -F(4,50) - (1+m.R)/10
    for i in active:
        safe[i], = [j for j,row in enumerate(groups[i]) if not any(row.risks)]
        base += F(counts[i], n)*groups[i][safe[i]].net
    cols = tuple((i,j) for i in active for j in range(len(groups[i])) if j != safe[i])
    gain = tuple(F(counts[i], n)*(groups[i][j].net-groups[i][safe[i]].net) for i,j in cols)
    check(all(v > 0 for v in gain))
    matrix, labels, limits = [], [], []
    for k in active:
        labels.append(f"mass,{k}")
        matrix.append(tuple(F(i==k) for i,_ in cols))
        limits.append(O)
    for k,h,g in product(active,active,m.GOALS):
        if k == h and counts[k] == 1:
            continue
        labels.append(f"{k},{h},{g}")
        matrix.append(tuple(m.P*(i==k)*groups[i][j].risks[g] +
                            m.E*(i==h)*groups[i][j].risks[g+4] for i,j in cols))
        limits.append(m.s.LIMIT)
    return Program(base, safe, cols, tuple(labels), gain, tuple(matrix), tuple(limits))


def simplex(p):
    n, r = len(p.columns), len(p.limits)
    basis = list(range(n,n+r))
    rows = []
    for i,(row,b) in enumerate(zip(p.matrix, p.limits, strict=True)):
        rows.append([*row, *(F(i == j) for j in range(r)), b])
    rows.append([-u for u in p.gain]+[Z]*(r+1))
    # Bland's entering and leaving rules resolve degenerate vertices deterministically.
    while any(x < 0 for x in rows[-1][:-1]):
        j = next(j for j,x in enumerate(rows[-1][:-1]) if x<0)
        _,_,i = min((a[-1]/a[j], basis[t], t) for t,a in enumerate(rows[:-1]) if a[j]>0)
        pivot = rows[i][j]
        rows[i] = [v/pivot for v in rows[i]]
        for k,row in enumerate(rows):
            if k != i and row[j]:
                rows[k] = [v-row[j]*u for v,u in zip(row,rows[i],strict=True)]
        basis[i] = j
    x = [Z]*n
    for i,j in enumerate(basis):
        if j<n:
            x[j] = rows[i][-1]
    return x, rows[-1][n:n+r]


def proof(p, saved=None):
    if saved is None:
        x,y = simplex(p)
    else:
        x = m.b.private.dense(saved["primal"], len(p.columns), F)
        y = m.b.private.dense(saved["dual"], len(p.limits), F)
    dot = m.opt.dot
    cost = [dot(row,x) for row in p.matrix]
    check(all(a>=0 for a in x+y))
    check(all(a<=b for a,b in zip(cost,p.limits,strict=True)))
    check(all(dot(col,y)>=g for col,g in zip(zip(*p.matrix),p.gain,strict=True)))
    lo,hi = p.base+dot(x,p.gain), p.base+dot(y,p.limits)
    check(lo == hi)
    mix = {str(i): [[j, str(1-cost[k])]] if cost[k]<1 else []
           for k,(i,j) in enumerate(p.safe.items())}
    for (i,j),v in zip(p.columns, x, strict=True):
        if v:
            mix[str(i)].append([j,str(v)])
    check(all(sum(F(t) for _,t in row)==1 for row in mix.values()))
    result = dict(mix=mix, primal=m.b.private.sparse(x), dual=m.b.private.sparse(y),
                  active=[p.labels[k] for k,v in enumerate(y) if v],
                  base=str(p.base), lower=str(lo), upper=str(hi), worst=str(max(cost[len(mix):])))
    check(saved is None or saved == result)
    return result


def menu(data, counts, cue):
    """Decode just the visible menu. Each selection draws once, after order choice."""
    item = data["certificates"][m.code(counts, cue)]
    _, labels = m.inventory()
    result = {}
    for key, row in item["mix"].items():
        i = int(key)
        options = data["frontiers"][f"{i},{cue}"]["frontier"]
        result[i] = {m.b.private.decode(options[j]["tree"], 3, labels[i]):F(x) for j,x in row}
        check(min(result[i].values()) > 0 and sum(result[i].values()) == 1)
    return result
