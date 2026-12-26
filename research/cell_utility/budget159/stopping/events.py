"""Exact cuts in nonnegative binary64 parameter space, conditional on a proved fixed Q winner."""
from dataclasses import dataclass
from fractions import Fraction as F
from struct import pack,unpack
from math import isfinite
import numpy as np
from ..causal.tree import END,observe
from ..reproduce import require


def word(x):
    require(isfinite(x) and x>=0,"parameter")
    return unpack(">Q",pack(">d",x+0.))[0]


def scalar(k):
    require(0<=k<0x7ff0000000000000,"word")
    return unpack(">d",pack(">Q",k))[0]


def distance(b,t):
    return sum((F(float(z)-t)-F(float(z)))**2 for z in b)


def first(begin,end,predicate):
    require(begin<end and not predicate(begin) and predicate(end),"bracket")
    n = 0
    while end-begin>1:
        mid = (end+begin)//2
        if predicate(mid):
            end = mid
        else:
            begin = mid
        n += 1
    require(n<=63 and predicate(end) and not predicate(end-1),"minimal word")
    return end,n


def limit(b,radius):
    require(len(b)==3 and 0<radius<1 and max(abs(x) for x in b)<16,"radius contract")
    k,n = first(0,word(1.),lambda i:distance(b,scalar(i))>radius**2)
    return k-1,n


def winner_gap(b,u,w,indices):
    # |b| < 16, |t| <= 1, |u| < 2**15. Each arithmetic operation has absolute
    # binary64 RN error <= 2**-37. Two scores, two operations each.
    require(max(abs(x) for x in b)<16 and max(abs(x) for x in u)<2**15,"arithmetic range")
    exact = [F(float(x))+F(float(y)) for x,y in zip(u,b,strict=True)]
    gap = min((exact[w]-exact[j] for j in indices if j!=w),default=None)
    if gap is not None:
        require(gap>F(4,2**37),"ambiguous continuation ordering")
    return gap


@dataclass(frozen=True)
class Node:
    action: int
    terminal: int
    stop: int
    children: tuple


def tree(root,k):
    if k>=root.stop:
        return root.terminal,()
    return root.action,tuple(tree(q,k) for q in root.children)


def capture(ctx,actor,pub,top,digest,stats):
    net = actor.network
    bias = net["b2"][:3]
    cuts = set()
    def walk(s):
        mass,bank,public = actor.represent(pub,s)
        h = np.tanh(net["w1"]@np.r_[public,mass,bank]+net["b1"])
        raw = net["w2"]@h
        out = raw+net["b2"]
        pred = actor.predict(pub,s)
        prob = actor.sigmoid(out[3])
        z = np.asarray([0.,*out[:3],1-2*prob,2*prob-1])
        require(z.tobytes()==np.asarray(pred["q"],dtype="<f8").tobytes() and
                pack("<d",out[3])==pack("<d",pred["logit"]) and np.isfinite(z).all(),"parent")
        allowed = ctx.legal(pub,s)
        digest.update(raw.astype("<f8").tobytes()+z.tobytes()+bytes(int(v) for v in allowed))
        stats["states"] += 1
        a = max((j for j in range(6) if allowed[j]),key=z.__getitem__)
        if a in END:
            return Node(a,a,0,())
        stats["continuations"] += 1
        cont = [j for j in range(1,4) if allowed[j]]
        ends = [j for j in END if allowed[j]]
        gap = winner_gap(bias,raw[:3],a-1,[j-1 for j in cont])
        if gap is not None:
            stats["separated"] += 1
            stats["min_gap"] = min(stats.get("min_gap",float("inf")),float(gap))
        threshold = top+1
        end = -1
        if ends:
            end = max(ends,key=z.__getitem__)
            def stops(k):
                score = float(raw[a-1])+(float(bias[a-1])-scalar(k))
                return score<z[end] or (end<a and score==z[end])
            if stops(top):
                threshold,n = first(0,top,stops)
                stats["events"] += 1
                stats["midpoints"] += n
                cuts.add(threshold)
        # Direct vector check at each endpoint of the one or two ranges of this state.
        for k in {0,top,threshold,threshold-1}:
            if k>top:
                continue
            test = z.copy()
            test[1:4] = raw[:3]+np.subtract(bias,scalar(k))
            actual = max((*cont,*ends),key=lambda j:(test[j],-j))
            require(actual==(a if k<threshold else end),"event replay")
            stats["endpoint_checks"] += 1
        _,next_states = observe(ctx,pub,s,a)
        return Node(a,end,threshold,tuple(walk(c) for c in next_states))
    root = walk(ctx.initial(pub))
    return root,cuts
