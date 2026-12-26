"""Optimization proposes a subset and multipliers. Integer replay certifies both."""
import numpy as np
from scipy.optimize import Bounds,LinearConstraint,milp,linprog
from prefix import root
from ..direct_repeated.study import check
from .form import holds


SCALE = 10**8
LIMIT = 2048


def reduced(rows,paid,excluded):
    remain = []
    for coeff,goal in rows:
        need = goal-sum(a for j,a in coeff if j in paid)
        if need>0:
            remain.append(([(j,a) for j,a in coeff if j not in paid and j not in excluded],need))
    return remain


def arrays(rows):
    fields = sorted({j for coeff,g in rows for j,_ in coeff})
    position = {j:i for i,j in enumerate(fields)}
    A = np.zeros((len(rows),len(fields)))
    for i,(coeff,_) in enumerate(rows):
        for j,a in coeff:
            A[i,position[j]] = a
    return fields,A,np.array([g for _,g in rows],dtype=float)


def propose(rows):
    if not rows:
        return []
    fields,A,b = arrays(rows)
    c = np.ones(len(fields))
    result = milp(c,integrality=c,bounds=Bounds(0.,1.),constraints=LinearConstraint(A,b,np.inf),
                  options={"node_limit":LIMIT,"mip_rel_gap":0.})
    if result.x is not None:
        candidate = [j for j,x in zip(fields,result.x,strict=True) if x>0.5]
        if holds(rows,set(candidate)):
            return candidate
    return fields


def dual_bound(rows,weights):
    check(all(type(i) is int and 0<=i<len(rows) and type(y) is int and y>=0
              for i,y in weights),"rational weights")
    by_column = {}
    total = 0
    for i,y in weights:
        coeff,goal = rows[i]
        total += goal*y
        for j,a in coeff:
            by_column[j] = by_column.get(j,0)+a*y
    total -= sum(max(0,q-SCALE) for q in by_column.values())
    return max(0,-((-total)//SCALE))


def proof(rows,upper):
    count = 0
    def visit(paid,excluded):
        nonlocal count
        if count>=LIMIT:
            return ("open",)
        count += 1
        sub = reduced(rows,paid,excluded)
        if any(sum(a for j,a in coeff)<g for coeff,g in sub):
            return ("impossible",)
        if not sub or len(paid)>=upper:
            return ("leaf",[])
        fields,A,b = arrays(sub)
        lp = linprog(np.ones(len(fields)),A_ub=-A,b_ub=-b,bounds=(0,1),method="highs")
        if not lp.success:
            return ("open",)
        weights = [(i,int(round(-q*SCALE))) for i,q in enumerate(lp.ineqlin.marginals) if q<0]
        if len(paid)+dual_bound(sub,weights)>=upper:
            return ("leaf",weights)
        idx = min(range(len(fields)),key=lambda i:abs(float(lp.x[i])-.5))
        var = fields[idx]
        return ("branch",var,visit(paid,excluded|{var}),visit(paid|{var},excluded))
    return visit(set(),set())


def verify(rows,selected,tree):
    check(holds(rows,set(selected)) and len(selected)==len(set(selected)),"primal")
    upper = len(selected)
    stats = dict(nodes=0,open=0,split=0,infeasible=0)
    def visit(t,paid,excluded):
        tag,*fields = t
        if tag=="open":
            stats["open"] += 1
            return len(paid)
        stats["nodes"] += 1
        check(stats["nodes"]<=LIMIT,"proof budget")
        sub = reduced(rows,paid,excluded)
        if tag=="impossible":
            check(any(sum(a for _,a in coeff)<g for coeff,g in sub),"infeasible")
            stats["infeasible"] += 1
            return upper
        if tag=="leaf":
            [weights] = fields
            return len(paid)+dual_bound(sub,weights)
        check(tag=="branch","case")
        var,left,right = fields
        check(any(any(j==var for j,_ in coeff) for coeff,g in sub),"split")
        stats["split"] += 1
        return min(visit(left,paid,excluded|{var}),visit(right,paid|{var},excluded))
    lower = visit(tree,set(),set())
    check(lower<=upper,"bounds")
    return dict(lower=lower,upper=upper,proof=root(tree),purchase=root(selected),**stats)


def solve(rows):
    selected = propose(rows)
    tree = proof(rows,len(selected))
    return set(selected),verify(rows,selected,tree)
