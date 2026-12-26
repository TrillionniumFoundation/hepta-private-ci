"""Canonical terminal function and earliest necessary readings on a fixed six-slot clock."""
from fractions import Fraction as F
from itertools import product
from ..causal.tree import END,observe
from ..reproduce import require


def reduce(node,tick=0):
    a,branches = node
    if a in END:
        require(not branches,"leaf")
        return node
    require(a in (1,2,3) and tick<6 and len(branches) in (1,3),"internal")
    children = tuple(reduce(c,tick+1) for c in branches)
    return children[0] if all(q==children[0] for q in children) else (tick+1,children)


def plan(pub,node,tick=0,broken=False):
    due,sub = node
    if not sub:
        require(due in END,"answer")
        return node
    ready = tick+int(broken)
    starts = [s for s in range(ready,due) if s+pub["read_delay"][s]==due]
    require(starts,"unreachable deadline")
    start = min(starts,key=lambda s:(pub["read_price"][s],s))
    branches = tuple(plan(pub,c,due,i==0) for i,c in enumerate(sub))
    for t in range(due-1,tick-1,-1):
        a = 2 if t==start else (3 if t==tick and broken else 1)
        subtree = a,branches
        branches = (subtree,)
    return subtree


def fee(pub,a,t):
    due = F(pub["latency_price"])*F(pub["duration"][t])
    if a==2:
        due += F(pub["read_price"][t])
    if a==3:
        due += F(pub["repair_price"])
    return due


def profiles(ctx,pub,tree):
    """Leaves partition all assignments. Retain both exact component and paid binary costs."""
    leaves = []
    def visit(node,s,path,cost,paid,reads):
        a,branches = node
        t = s["tick"]
        require(ctx.legal(pub,s)[a],"legality")
        if a in END:
            require(not branches,"extra children")
            leaves.append((path,(a,t+1,cost,paid,reads)))
            return
        due,nexts = observe(ctx,pub,s,a)
        require(due is None or due==t+1,"observation clock")
        cost += fee(pub,a,t)
        for i,(child,ns) in enumerate(zip(branches,nexts,strict=True)):
            key = path if due is None else (*path,(t,i))
            newpaid = paid+F(float(ns["charges"]-s["charges"]))
            visit(child,ns,key,cost,newpaid,reads+int(a==2))
    visit(tree,ctx.initial(pub),(),F(),F(),0)
    require(sum(3**(6-len(path)) for path,_ in leaves)==729,"coverage")
    return leaves


def materialize(leaves):
    result = [None]*729
    for path,v in leaves:
        start = sum(3**i*z for i,z in path)
        variables = [3**i for i in range(6) if i not in dict(path)]
        for choice in product(range(3),repeat=len(variables)):
            k = start+sum(a*b for a,b in zip(variables,choice,strict=True))
            require(result[k] is None,"duplicate")
            result[k] = v
    require(None not in result,"missing")
    return result


def compare(before,after):
    # Evaluate every assignment by common refinement of the two path partitions.
    total = strict_calls = strict_reads = strict_cost = add = equal_price = 0
    for left,x in before:
        d = dict(left)
        for right,y in after:
            if any(j in d and d[j]!=v for j,v in right):
                continue
            w = 3**(6-len(d.keys()|dict(right).keys()))
            total += w
            require(x[0]==y[0] and x[1]>=y[1] and x[2]>=y[2] and x[4]>=y[4],"path optimum")
            strict_calls += w*(x[1]>y[1])
            strict_reads += w*(x[4]>y[4])
            strict_cost += w*(x[2]>y[2])
            add += w*(x[3]<y[3])
            equal_price += w*(x[3]==y[3])
    require(total==729,"partition")
    return dict(total=total,earlier=strict_calls,fewer=strict_reads,cheaper=strict_cost,
                paid_more=add,paid_less=total-add-equal_price)
