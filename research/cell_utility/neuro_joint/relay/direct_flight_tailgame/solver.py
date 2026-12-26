"""Two ensembles of deterministic trees share one policy across targets."""
from fractions import Fraction as F
from functools import lru_cache
from math import comb,lcm
from ..direct_flight.simulator import check
from ..direct_flight_obscured.matrix import dot
from ..direct_flight_uniform.integer import Matrix
from ..direct_flight_uniform.solve import replay,mix
from ..direct_flight_uniform.tree import setup,make,position
from ..direct_flight_jointfloor.game import rates,WEIGHTS,vector
from ..direct_flight_jointfloor.policy import sequence


OFFSET = 16


def pair(suffix,h):
    # The least significant two bits are fixed for every tree.
    return tuple(sequence((suffix<<2)|2|a,h) for a in (0,1))


def ceiling(profiles):
    denom = 1
    for q in profiles:
        n,_,k,_,_ = q
        _,unit = setup(q[:4],False)
        common,ref,_ = rates(q)
        denom = lcm(denom,3*unit*comb(n,k),common.denominator,ref.denominator,2*n)
    return denom


def cost(profiles,branches):
    # The LP minimizes worst shifted loss OFFSET−margin.
    return tuple(OFFSET-(2*a+b)/3 for q in profiles
                 for a,b in zip(vector(q,branches[0]),vector(q,branches[1]),strict=True))


def prices(profiles,prior):
    """Compute exact common history prices across unequal profile lengths."""
    weights = []
    offset = 0
    for q in profiles:
        n,_,k,_,_ = q
        chosen = position(n,k)
        segment = prior[offset:offset+len(chosen)]
        denom = setup(q[:4],False)[1]*comb(n,k)
        weights.append(tuple(dot(segment,col)/denom for col in zip(*chosen,strict=True)))
        offset += len(segment)
    check(offset==len(prior),"dual dimensions")
    d = lcm(*(x.denominator for entries in weights for x in entries))
    return [tuple(int(x*d) for x in row) for row in weights]


def best(profiles,tables,prior):
    coefficients = prices(profiles,prior)
    entries = {}
    for tree,weights in zip(tables,coefficients,strict=True):
        for node,(decline,purchase) in tree.items():
            a,b = entries.get(node,(0,0))
            entries[node] = a+dot(weights,decline),b+dot(weights,purchase)
    def continuation(node):
        if node not in entries:
            return 0,0
        skip,buy = entries[node]
        d,bits = continuation(node*3+1)
        x,fail = continuation(node*3+2)
        y,success = continuation(node*3+3)
        if node in (1,2,3) or buy+x+y<skip+d:
            return buy+x+y,fail|success|(1<<node)
        return skip+d,bits
    # Action at the root is fixed independently on the two branches.
    # Second offer is always bought, including after a paid failure.
    decline = continuation(1)[1]
    purchase = 1|continuation(2)[1]|continuation(3)[1]
    return decline,purchase


def compact(pairs,shares):
    dist = {}
    for i,share in enumerate(shares):
        if share:
            for policy,weight in zip(pairs[i],WEIGHTS,strict=True):
                dist[policy] = dist.get(policy,F(0))+share*weight
    check(sum(dist.values())==1,"unit draw")
    return tuple(dist),tuple(dist.values())


def certify(profiles,policies,weights):
    scores = []
    for q in profiles:
        net,ref,_ = rates(q)
        regrets,gains,_ = mix(q[:4],False,policies,weights)
        scores.extend(min(net+g,ref-r) for g,r in zip(gains,regrets,strict=True))
    return tuple(scores)


def solve(profiles,adaptive):
    h = max(q[2] for q in profiles)
    check(2<=h<=6,"supported size")
    vertices = [pair(j,h) for j in range(1<<(h-2))]
    menu = [cost(profiles,branch) for branch in vertices]
    lp = Matrix(len(menu[0]),ceiling(profiles))
    pairs = [vertices[0]]
    trees = [make(q[:4],False) for q in profiles] if adaptive else []
    for step in range(256):
        high,shares,law = lp.offer(cost(profiles,pairs[-1]))
        oracle = (best(profiles,trees,law) if adaptive else
                  vertices[min(range(len(vertices)),key=lambda i:dot(menu[i],law))])
        low = dot(cost(profiles,oracle),law)
        check(low<=high,"game interval")
        if low==high or step==255:
            break
        check(oracle not in pairs,"new response")
        pairs.append(oracle)
    policies,weights = compact(pairs,shares)
    realized = certify(profiles,policies,weights)
    check(min(realized)==OFFSET-high and dot(realized,law)==OFFSET-high,"mixture")
    check(sum(w*(b&1) for w,b in zip(weights,policies,strict=True))==WEIGHTS[1],"first draw")
    for b in policies:
        check((b&12)==12 if b&1 else b&2,"second purchase")
    return dict(lower=OFFSET-high,upper=OFFSET-low,law=law,realized=realized,
                oracle=[hex(x) for x in oracle],iterations=len(pairs),pivots=lp.turns,
                codes=[hex(x) for x in policies],weights=weights,
                vertices=len(vertices) if not adaptive else None)
