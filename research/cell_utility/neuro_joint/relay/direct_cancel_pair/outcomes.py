"""Hold one pre-query decision per price. No second call after a departure."""
from collections import Counter
from fractions import Fraction as F
from random import Random
from ..direct_repeated.study import check
from ..direct_cancel_cells.model import LABELS,loss
from ..direct_cancel_dual.solve import solve as single,SCALE
from ..direct_cancel_dual.bound import UNIT
from .solve import solve,ZERO
from .bound import truth,counts,payoff


ARMS = ("one","two","adaptive")


def proposals(prior,base,m,p):
    if m>=2:
        return solve(prior,base,m,p)
    rec = single(prior,base,m)
    row = dict(policy=(ZERO,rec["policy"][1:]+(UNIT[0],)*4),weights=rec["weights"],
               lower=rec["lower"]-p,upper=rec["upper"]-p,attempts=())
    return {name:row for name in ARMS}


def reply(policy,z,w=None):
    if z==0 or w==0:
        return UNIT[0]
    return policy[1][z-1 if w is None else 2*z+w-1]


def play(prior,m,offer,position,ask):
    if offer["lower"]<=0:
        return (),prior
    rng = Random(24512837+position)
    i = rng.randrange(m)
    z = ask(i)
    policy = offer["policy"]
    if m>1 and z!=0:
        rate = policy[0][z-1]
        space = SCALE*SCALE
        check((rate*space).denominator==1,"continuation grid")
        if rng.randrange(space)<rate*space:
            j = rng.randrange(m-1)
            j += int(j>=i)
            w = ask(j)
            return ((i,z),(j,w)),reply(policy,z,w)
    return ((i,z),),reply(policy,z)


def integrate(prior,offer,statuses):
    """All non-null private draws with their exact probability masses."""
    m = len(statuses)
    if offer["lower"]<=0:
        yield F(1),0,prior
        return
    policy = offer["policy"]
    for i,z in enumerate(statuses):
        rate = policy[0][z-1] if m>1 and z!=0 else F(0)
        if rate<1:
            yield (1-rate)/m,1,reply(policy,z)
        if rate:
            for j,w in enumerate(statuses):
                if j!=i:
                    yield rate/m/(m-1),2,reply(policy,z,w)


def synthetic_value(prior,base,offer,world,p):
    label = LABELS[truth(base,tuple(world.count(z) for z in range(3)))]
    costs = [w*(loss(q,label)+p*calls) for w,calls,q in integrate(prior,offer,world)]
    return loss(prior,label)-sum(costs)
