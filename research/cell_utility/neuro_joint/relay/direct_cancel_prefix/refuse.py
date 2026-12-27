"""Independent outside forecast, mechanical refusal and nested renewal."""
from functools import lru_cache
from fractions import Fraction as F
from ..direct_repeated.study import check
from ..direct_cancel_cells.model import loss,LABELS
from ..direct_cancel_dual.bound import UNIT,guarantees,truth
from ..direct_cancel_dual.solve import solve as single
from ..direct_cancel_pair.bound import payoff,counts,independent
from ..direct_cancel_pair.outcomes import reply,ARMS

RULES = ("one","joint","refuse","nested","rebid")


def branch(base,r,prior,p,table):
    """Signed net gain over the external stop forecast in each possible world."""
    worlds = tuple((i,j,r-i-j) for i in range(r+1) for j in range(r+1-i))
    values = guarantees(prior,base,r,table,worlds)
    return {v:g-p for v,g in zip(worlds,values,strict=True)}


def change(prior,base,m,p,policy,outside,reject,by_world):
    """Replace only disqualified offers, preserving the original stopping path."""
    scores = []
    value = tuple(payoff(prior,base,m,p,policy))
    for v,g in zip(counts(m),value):
        y = LABELS[truth(base,v)]
        updated = loss(prior,y)-p
        for z in (1,2):
            if not v[z]:
                continue
            a = policy[0][z-1]
            rest = tuple(n-int(i==z) for i,n in enumerate(v))
            delta = by_world[z-1][rest]
            costs = (1-a)*loss(reply(policy,z),y)
            costs += a*(loss(outside[z-1],y)-(0 if reject[z-1] else delta))
            updated -= F(v[z],m)*costs
            if reject[z-1]:
                g -= F(v[z],m)*a*delta
        check(g==updated,"replacement identity")
        scores.append(g)
    return min(scores)


@lru_cache(maxsize=8192)
def assemble(prior,base,m,p,one,joint,upper):
    if m==1:
        low = min(loss(prior,y) for y in LABELS)-p
        return {name:(low>0,low,one,(False,False)) for name in RULES},{},()
    outside = one[1][:2]
    rejected = []
    rows,rates,proposals = [],[],[]
    info = {}
    for z in (1,2):
        ref = outside[z-1]
        flag = base or z==2
        table = tuple(reply(joint,z,w) for w in range(3))
        values = branch(flag,m-1,ref,p,table)
        rows.append(values)
        net = min(values.values())
        rejected.append(net<=0)
        info[z] = net
        offer = single(ref,flag,m-1)
        rates.append(F(int(offer["lower"]>p)))
        proposals.extend(offer["policy"][1:])
        check(min(branch(flag,m-1,ref,p,offer["policy"]).values())==offer["lower"]-p,"nested cost")
    nested = tuple(rates),outside+tuple(proposals)
    outcomes = tuple(payoff(prior,base,m,p,nested))
    first = tuple(payoff(prior,base,m,p,one))
    check(outcomes==tuple(independent(prior,base,m,p,nested)),"nested values")
    check(all(x>=y for x,y in zip(outcomes,first)),"first guarantee")
    improved = min(outcomes)
    original = min(payoff(prior,base,m,p,joint))
    revised = change(prior,base,m,p,joint,outside,rejected,rows)
    start = min(first)
    check(max(start,improved,original,revised)<=upper,"adaptive upper")
    none = (False,False)
    alternatives = {"one":(start>0,start,one,none),
                    "joint":(original>0,original,joint,none),
                    "refuse":(original>0,revised,joint,tuple(rejected)),
                    "nested":(start>0,improved,nested,none),
                    "rebid":(improved>0,improved,nested,none)}
    return alternatives,info,tuple(rows)
