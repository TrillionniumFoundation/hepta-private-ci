"""Compile only reachable E6 branches. This module has no transition or posterior model."""
from collections import Counter
from fractions import Fraction as F
import math
from ..reproduce import require

END = (0,4,5)


def observe(ctx, public, state, a):
    if a in END:
        return None,()
    due = ctx.due_request(public,state,a)
    options = (None,) if due is None else (
        dict(observation_tick=due,failure=True),
        dict(observation_tick=due,observation=0),
        dict(observation_tick=due,observation=1))
    return due,tuple(ctx.successor(public,state,a,r) for r in options)


def choose(ctx, actor, public, state):
    scores = actor.predict(public,state)["q"]
    allowed = ctx.legal(public,state)
    require(len(scores)==len(allowed)==6 and all(math.isfinite(x) for x in scores),"scores")
    return max((k for k in range(6) if allowed[k]),key=scores.__getitem__)


def expand(ctx, actor, public):
    cache = {}
    def visit(state):
        key = ctx.canonical(state)
        if key not in cache:
            a = choose(ctx,actor,public,state)
            _,children = observe(ctx,public,state,a)
            cache[key] = a,tuple(visit(child) for child in children)
        return cache[key]
    tree = visit(ctx.initial(public))
    return tree,len(cache)


def cut(node):
    a,children = node
    require(a in range(6) and len(children) in ((0,) if a in END else (1,3)),"arity")
    smaller = tuple(cut(child) for child in children)
    if smaller and smaller[0][0] in END and all(t==smaller[0] for t in smaller):
        return smaller[0]
    return a,smaller


def reschedule(public, node, stats, tick=0):
    a,children = node
    if a in END:
        return node
    if tick<5 and a in (1,2) and len(children)==1 and public["read_delay"][tick:tick+2]==[2,1]:
        b,downstream = children[0]
        if a+b==3 and len(downstream)==3:
            old = tick if a==2 else tick+1
            new = tick if a!=2 else tick+1
            stats["pairs"] += 1
            if public["read_price"][old]>public["read_price"][new]:
                stats["earlier" if new<old else "later"] += 1
                suffix = tuple(reschedule(public,t,stats,tick+2) for t in downstream)
                return b,((a,suffix),)
    return a,tuple(reschedule(public,t,stats,tick+1) for t in children)


def proof(ctx,public,tree):
    """Map all structural response strings to completion times, action, calls and actual paid fee."""
    table = {}
    def walk(node,state,history,fee):
        a,children = node
        require(a in range(6) and ctx.legal(public,state)[a],"illegal action")
        due,states = observe(ctx,public,state,a)
        require(len(children)==len(states),"response arity")
        if a in END:
            require(history not in table,"ambiguous history")
            table[history] = a,1+state["tick"],fee
        for k,(child,s) in enumerate(zip(children,states,strict=True)):
            paid = F(float(s["charges"]-state["charges"]))
            require(paid>=0,"rebate")
            walk(child,s,history+((due,k),) if due is not None else history,fee+paid)
    walk(tree,ctx.initial(public),(),F(0))
    return table


def dominates(old,new):
    return (old.keys()==new.keys() and bool(old) and
            all(other[:2]==old[key][:2] and 0<=other[2]<=old[key][2] for key,other in new.items()))


def compile_e6(ctx,actor,public):
    raw,rows = expand(ctx,actor,public)
    base = cut(raw)
    stats = Counter(encoder_rows=rows)
    plan = reschedule(public,base,stats)
    if plan!=base:
        first = proof(ctx,public,base)
        try:
            second = proof(ctx,public,plan)
        except (ValueError,IndexError):
            second = {}
        if not dominates(first,second):
            stats["fallback"] += 1
            plan = base
        else:
            stats["changed_worlds"] += 1
            stats["certified_leaves"] += len(first)
            stats["strictly_cheaper"] += sum(first[h][2]>second[h][2] for h in first)
    return raw,base,plan,stats


def execute(ctx,actor,public,word,tree=None):
    """Run one local response stream. Raw E6 and table perform the same upstream state updates."""
    state = ctx.initial(public)
    outcomes = iter(word)
    while True:
        if tree is None:
            a = choose(ctx,actor,public,state)
        else:
            a = tree[0]
        if a in END:
            require(ctx.legal(public,state)[a],"terminal")
            return a,state["tick"]+1
        due = ctx.due_request(public,state,a)
        k = next(outcomes) if due is not None else 0
        event = None if due is None else (dict(observation_tick=due,observation=k-1) if k else
                                           dict(observation_tick=due,failure=True))
        state = ctx.successor(public,state,a,event)
        if tree is not None:
            tree = tree[1][k]
