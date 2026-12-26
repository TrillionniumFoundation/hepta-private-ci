"""Online decisions see paid Bernoulli replies. No price, tape index or future label enters."""
from collections import defaultdict
from fractions import Fraction as F
from functools import lru_cache
from math import comb
from ..direct_flight.simulator import check

BASE = ("stop","always","latch")
READOUT = ("edit","bp","reset","reset_bp","fixed","cold")
METHODS = BASE+READOUT
LAWS = ("iid","persistent","common")
POINTS = ("purchases","posted_loss","all_loss")
HALF = F(1,2)
UNIT = F(1)


def initial(method):
    if method in BASE:
        return method!="stop"
    if method=="cold":
        return 0,0,F(1,2)
    return 0,0,F(3,4)


def buy(method,state):
    return state if method in BASE else 15*state[2]>11


def update(method,state,z):
    check(z in (0,1) and buy(method,state),"paid feedback only")
    if method in BASE:
        return bool(z) if method=="latch" else state
    n,s,q = state
    if method=="fixed":
        return n+1,0,q+(z-q)/4
    # Scalar squared error divided by two. Gradient q-z.
    normalized_bp = q - (q-z)/(5+n)
    edit = F(3+s+z,5+n)
    check(edit==normalized_bp,"same readout")
    answer = normalized_bp if method in ("bp","reset_bp") else edit
    if method in ("reset","reset_bp"):
        return initial(method)
    return n+1,s+z,answer


def moments(method,limit,p):
    # Process one conditional singleton opportunity on each step.
    # Absorbing declines keep their last readout, including for the
    # evaluator-only score on opportunities that were never purchased.
    active = {initial(method):UNIT}
    frozen = F(0)
    fixed_loss = F(0)
    universe = set(active)
    result = []
    def brier(state):
        if method in BASE:
            return 0
        q = state[2]
        return p*(1-q)**2+(1-p)*q**2
    for _ in range(limit):
        check(sum(active.values())+frozen==1,"state mass")
        following = defaultdict(F)
        ask = observed = F(0)
        for state,mass in active.items():
            loss = brier(state)*mass
            if not buy(method,state):
                frozen += mass
                fixed_loss += loss
                continue
            ask += mass
            observed += loss
            for bit,prob in ((0,1-p),(1,p)):
                if prob:
                    target = update(method,state,bit)
                    following[target] += mass*prob
        result.append((ask,observed,observed+fixed_loss))
        universe.update(following)
        active = following
    return result,len(universe)


@lru_cache(None)
def sequence(method,limit,law):
    p = HALF if law=="iid" else UNIT
    samples,count = moments(method,limit,p)
    lines = []
    for i in range(limit):
        if law=="common":
            profile = [HALF*z for z in samples[i]]
        else:
            profile = [sum(F(comb(i,t),1<<(i+1))*samples[t][column] for t in range(i+1))
                       for column in range(3)]
        lines.append(tuple(profile))
    return tuple(lines),count


@lru_cache(None)
def upper(k,r,y):
    # Extra information: exact remaining candidate count, shuffled
    # slots, mean y known. Gate opens independently with probability 1/2.
    if not k:
        return F(0)
    posterior = F(1<<r,(1<<r)+1)
    g = (1+posterior)/2
    skip = upper(k-1,r,y)
    take = g*y-11+g*upper(k-1,r+1,y)
    # Failure identifies iid and makes every remaining singleton
    # strictly unprofitable at the observed upper price bound.
    return (skip+max(skip,take))/2


def align(y,prob):
    # Monetary return in the displayed order and extremal permutations.
    n = len(y)
    if not n:
        return (F(0),)*5
    def dot(x,z):
        return sum(a*b for a,b in zip(x,z,strict=True))
    sx,sz = sorted(y),sorted(prob)
    return (dot(y,prob),dot(y[::-1],prob),F(sum(y),n)*sum(prob),
            dot(sx,sz[::-1]),dot(sx,sz))


def summarize(y,method,law):
    p = HALF if law=="iid" else UNIT
    lines,_ = sequence(method,len(y),law)
    asks = [line[0] for line in lines]
    attempts = sum(asks,F(0))
    purchased = sum(line[1] for line in lines)
    hypothetical = sum(line[2] for line in lines)
    check(0<=attempts<=F(len(y),2),"eligible")
    stats = [attempts,purchased,hypothetical] if method in READOUT else [attempts,None,None]
    gross = align(y,[q*p for q in asks])
    return dict(stats=stats,net=[v-11*attempts for v in gross])


def distribution(y,method):
    x = {law:summarize(y,method,law) for law in LAWS}
    a,b = x["iid"],x["persistent"]
    x["mixed"] = dict(net=[(v+w)/2 for v,w in zip(a["net"],b["net"],strict=True)],
                      stats=[(v+w)/2 if v is not None else None
                             for v,w in zip(a["stats"],b["stats"],strict=True)])
    # Persistence causes no decline on a paid success path except
    # for rules that decline every opportunity from the outset.
    check(len(set(b["net"]))==1,"mixture extrema")
    return x


def transfer(method,slots,deployments):
    # Full reachable learner states including frozen readouts.
    # A precomputed table for each profile and a fixed-width field.
    count = sequence(method,slots,"iid")[1]
    bits = (count-1).bit_length()
    size = (bits+7)//8
    hops = max(0,deployments-1)
    return [count,bits,size,hops*2*size,hops*2*(size+8) if size else 0,2*count]
