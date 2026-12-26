"""Join the two exact return marginals at each earlier stop."""
from collections import Counter
from fractions import Fraction as F

from ...causal.tree import END,observe
from ...reproduce import require


def reward(a,y,fee):
    return -fee if a==0 else (1 if y==(a==5) else -1)-fee


def balance(leaves,stop,total,positive):
    """Within this prefix keep every old leaf unchanged, minimize label mismatch."""
    u = sum(p for (_,y),p in leaves.items() if y)
    require(sum(leaves.values())==total and 0<=positive<=total,"prefix mass")
    diff = abs(positive-u)
    change = u>positive
    ratio = (diff/(u if change else total-u)) if diff else F()
    require(0<=ratio<=1,"transfer")
    a,fee = stop
    paired = Counter()
    seen = F()
    for (x,y),p in leaves.items():
        switch = p*ratio if y==change else F()
        paired[x,reward(a,y,fee)] += p-switch
        paired[x,reward(a,not y,fee)] += switch
        seen += p-switch if y else switch
    require(seen==positive,"target")
    return paired,diff


def join(ctx,public,oracle,before,after,old,new):
    """Integrate label mass under the parent trajectory, with separate charges."""
    blocks = {}
    def visit(s,node,other,p,paid,path,group):
        a,children = node
        if group is None:
            b,smaller = other
            if b in END:
                group = path
                require(group not in blocks,"prefix")
                blocks[group] = (Counter(),(b,paid),p,p*F(oracle.posterior(s)))
            else:
                require(a==b and len(children)==len(smaller),"common history")
        if a in END:
            q = F(oracle.posterior(s))
            require(0<=q<=1 and group in blocks,"leaf")
            block = blocks[group][0]
            block[reward(a,True,paid),True] += p*q
            block[reward(a,False,paid),False] += p*(1-q)
            return
        due,states = observe(ctx,public,s,a)
        weights = [F(1)]
        if due is not None:
            obs = oracle.belief(s)@oracle.transitions[s["tick"]]@oracle.emissions[due-1]
            f = public["failure_probability"]
            weights = [F(float(f)),*(F(float((1-f)*e)) for e in obs)]
        den = sum(weights)
        require(den>0 and min(weights)>=0,"transition")
        for i,(t,n,w) in enumerate(zip(states,children,weights,strict=True)):
            inc = F(float(t["charges"]-s["charges"]))
            visit(t,n,smaller[i] if group is None else None,p*w/den,paid+inc,path+(i,),group)
    visit(ctx.initial(public),before,after,F(1),F(),(),None)
    merged,mismatch = Counter(),F()
    for args in blocks.values():
        pairs,gap = balance(*args)
        merged.update(pairs)
        mismatch += gap
    joint = {k:v for k,v in merged.items() if v}
    for i,r in enumerate((old,new)):
        marginal = Counter()
        for k,p in joint.items():
            marginal[k[i]] += p
        require(dict(marginal)==r["payoff"],"separate integral")
    require(sum(joint.values())==1 and min(joint.values())>0,"joint")
    return joint,mismatch


def limit(joint):
    """Sweep slopes of positive and negative contributions in O(s log s) comparisons."""
    require(joint and min(joint.values())>0 and sum(joint.values())==1,"mass")
    slope = [F(),F()]
    values = [F(),F()]
    changes = {}
    for (x,y),p in joint.items():
        if x==y:
            continue
        lo,hi = sorted((x,y))
        col = int(x>y)
        changes.setdefault(lo,[F(),F()])[col] += p
        changes.setdefault(hi,[F(),F()])[col] -= p
    last = F()
    answer = None
    for t in sorted(changes):
        for i in range(2):
            values[i] += slope[i]*(t-last)
            slope[i] += changes[t][i]
        if values[1]:
            bound = values[0]/values[1]
            answer = bound if answer is None else min(answer,bound)
        last = t
    require(slope==[0,0] and values[0]-values[1]==sum((y-x)*v for (x,y),v in joint.items()),"mean")
    return answer


def passes(bound,g):
    return bound is None or bound>=g
