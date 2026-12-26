"""Predefined switch between two existing actions. No cohort, ticket source or latent labels here."""
from fractions import Fraction as F
from functools import lru_cache
from math import ceil,log

from ..student_teacher_peer import basis

n,check = basis.n,basis.check
BASE,ALT,NO_COLOR_BIT = 0,28,56
CUE_BASE,PAIR_BASE = F(27,25),F(251,250)
ACTIONS = ("family","pair","unstructured","raw_cue","guard","drift")
GROUPINGS = ("sorted","random","local")
PREFIX,FIT = 32,96
SLOTS = 48
ALPHA = F(1,20)
RADIUS = F(1,32)


def cue(row):
    return row[BASE]-row[NO_COLOR_BIT]


def gain(row):
    return row[ALT]-row[BASE]


def moment(radius):
    check(0<=radius<=F(8,55))
    t = CUE_BASE
    q = F(47,55)+radius
    blind = (2*t**3+3*t+1)/6
    color = (5+1/t)/6
    return q*blind+(1-q)*color


def plain_moment():
    t = PAIR_BASE
    return (3*t**(-97)+97*t**3)/100


def critical(t,m,count,groups):
    # A floating approximation just starts the search. Check both sides by exact integers.
    check(t>1 and m>=1 and count>0 and groups>0)
    cutoff = ceil((log(groups/ALPHA)+count*log(m))/log(t))
    a = m.numerator**count * groups * ALPHA.denominator
    b = m.denominator**count * ALPHA.numerator
    def enough(k):
        return k>=0 and a*t.denominator**k<=b*t.numerator**k
    while not enough(cutoff):
        cutoff += 1
    while enough(cutoff-1):
        cutoff -= 1
    return cutoff


@lru_cache
def limits(width):
    check(width in (1,16))
    events,groups = FIT*width,SLOTS//width
    return dict(unstructured=critical(PAIR_BASE,plain_moment(),events,groups),
                guard=critical(CUE_BASE,moment(0),events,groups),
                drift=critical(CUE_BASE,moment(RADIUS),events,groups))


def assign(front,mode):
    check(mode in GROUPINGS and len(front)==SLOTS)
    sequence = tuple(range(SLOTS))
    if mode=="sorted":
        sequence = tuple(sorted(sequence,key=lambda i:cue(front[i])))
    k = 1 if mode=="local" else 16
    return tuple(sequence[j:j+k] for j in range(0,SLOTS,k))


def choose(scores,width):
    bounds = limits(width)
    y,x = gain(scores),cue(scores)
    def switch(allow):
        return ALT if allow else BASE
    return dict(family=n.winner(scores),pair=switch(y>0),unstructured=switch(y>=bounds["unstructured"]),
                raw_cue=switch(66*x>83*FIT*width),guard=switch(x>=bounds["guard"]),
                drift=switch(x>=bounds["drift"]))


def fit(front,tail):
    check(len(front)==len(tail)==SLOTS)
    full = [n.reference([x,y]) for x,y in zip(front,tail,strict=True)]
    options = {}
    for mode in GROUPINGS:
        blocks = assign(front,mode)
        routes = {key:[None]*SLOTS for key in (*ACTIONS,"all_erm")}
        for block in blocks:
            scores = n.reference([tail[i] for i in block])
            for key,action in choose(scores,len(block)).items():
                for i in block:
                    routes[key][i] = action
        # Deliberately reuse both portions for the uncorrected, full-budget comparison.
        for block in assign(full,mode):
            winner = n.winner(n.reference([full[i] for i in block]))
            for i in block:
                routes["all_erm"][i] = winner
        options[mode] = dict(blocks=bytes(i for v in blocks for i in v).hex(),
                             actions={k:bytes(row).hex() for k,row in routes.items()})
    return options
