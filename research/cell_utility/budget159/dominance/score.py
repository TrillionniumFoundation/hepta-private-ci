"""Reachable states only. Same event order, normalized binary64 transitions and incremental fees."""
from collections import Counter
from fractions import Fraction as F

from ..causal.tree import END,observe
from ..reproduce import require


def score(ctx,pub,oracle,tree):
    mass = Counter()
    calls = complete = cost = F(0)
    def visit(node,s,p,fee):
        nonlocal calls,complete,cost
        a,branches = node
        require(ctx.legal(pub,s)[a],"action")
        if a in END:
            require(not branches,"terminal")
            calls += p*(s["tick"]+1)
            cost += p*fee
            if a==0:
                mass[-fee] += p
            else:
                r = F(oracle.posterior(s))
                require(0<=r<=1,"posterior")
                hit = r if a==5 else 1-r
                mass[1-fee] += p*hit
                mass[-1-fee] += p*(1-hit)
                complete += p
            return
        due,children = observe(ctx,pub,s,a)
        if due is None:
            probability = [F(1)]
        else:
            q = oracle.belief(s)@oracle.transitions[s["tick"]]@oracle.emissions[due-1]
            f = pub["failure_probability"]
            weights = [F(float(f))]+[F(float((1-f)*x)) for x in q]
            total = sum(weights)
            require(min(weights)>=0 and abs(float(total)-1)<1.e-11,"transition")
            probability = [v/total for v in weights]
        for t,child,v in zip(branches,children,probability,strict=True):
            increment = F(float(child["charges"]-s["charges"]))
            require(increment>=0,"fee")
            visit(t,child,p*v,fee+increment)
    visit(tree,ctx.initial(pub),F(1),F(0))
    require(sum(mass.values())==1 and 1<=calls<=7,"normalization")
    return dict(payoff={k:v for k,v in mass.items() if v},calls=calls,completion=complete,fees=cost,
                mean=sum(k*v for k,v in mass.items()))


def evaluations(ctx,pub,law,model,trees):
    oracle = ctx.Oracle(pub,law,model["confusion"])
    cache = {}
    for tree in trees.values():
        if tree not in cache:
            cache[tree] = score(ctx,pub,oracle,tree)
    return {k:cache[tree] for k,tree in trees.items()}


def lower_shortfall(old,new):
    a,b = old["payoff"],new["payoff"]
    cdf = integral = F(0)
    left = min(min(a),min(b))
    for right in sorted(a.keys()|b.keys()):
        integral += (right-left)*cdf
        if integral<0:
            return False
        cdf += a.get(right,0)-b.get(right,0)
        left = right
    require(cdf==0 and integral==new["mean"]-old["mean"],"integrated difference")
    return True


def eligible(old,new):
    return (old["calls"]>=new["calls"] and new["mean"]>=old["mean"]
            and (old["calls"]>new["calls"] or new["mean"]>old["mean"]))


def preferred(old,new):
    return eligible(old,new) and lower_shortfall(old,new)
