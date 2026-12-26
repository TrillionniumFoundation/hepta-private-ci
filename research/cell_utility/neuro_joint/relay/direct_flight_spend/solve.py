from fractions import Fraction as F
from math import lcm
from ..direct_flight.simulator import check
from ..direct_flight_obscured.matrix import dot
from ..direct_flight_uniform.tree import make
from ..direct_flight_uniform.solve import mix
from ..direct_flight_jointfloor.game import WEIGHTS
from ..direct_flight_tailgame.solver import certify,ceiling,OFFSET
from .master import enforce
from .priced import response


def attempts(profiles,codes,shares):
    return tuple(z for q in profiles for z in mix(q[:4],False,codes,shares)[2])


def audit(profiles,choices,caps):
    codes,shares = zip(*choices,strict=True)
    costs = tuple(OFFSET-v for v in certify(profiles,codes,shares))
    counts = attempts(profiles,codes,shares)
    return costs,tuple(x-cap for x,cap in zip(counts,caps,strict=True))


def combine(options,mixture):
    weights = {}
    for bank,pi in zip(options,mixture,strict=True):
        if pi:
            for code,p in bank:
                weights[code] = weights.get(code,F(0))+pi*p
    check(sum(weights.values())==1 and min(weights.values())>0,"combined")
    return tuple(weights.items())


def solve(profiles,blind,equality):
    tables = [make(q[:4],False) for q in profiles]
    initial = tuple((int(x,16),F(y)) for x,y in zip(blind["codes"],blind["weights"],strict=True))
    caps = attempts(profiles,*zip(*initial,strict=True))
    pool = [initial]
    data = [audit(profiles,initial,caps)]
    D = lcm(ceiling(profiles),*(z.denominator for entries in (data[0][0],caps) for z in entries))
    limits = []
    turns = 0
    for step in range(256):
        high,p,law,price,pivots = enforce(data,D,equality,limits)
        turns += pivots
        oracle = response(profiles,tables,law,price)
        proposal = tuple(zip(oracle,WEIGHTS,strict=True))
        cost,error = audit(profiles,proposal,caps)
        low = dot(cost,law)+dot(error,price)
        check(low<=high,"separation")
        if low==high or step==255:
            break
        check((cost,error) not in data,"new pair")
        pool.append(proposal)
        data.append((cost,error))
    bank = combine(pool,p)
    cost,error = audit(profiles,bank,caps)
    check(min(error)==max(error)==0 if equality else max(error)<=0,"spend contract")
    check(max(cost)==high and dot(cost,law)==high and dot(error,price)==0,"full checks")
    check(equality or min(price)>=0,"nonnegative cap dual")
    return dict(lower=OFFSET-high,upper=OFFSET-low,law=law,price=price,
                oracle=[hex(v) for v in oracle],codes=[hex(b) for b,_ in bank],
                weights=[x for _,x in bank],deviations=error,caps=caps,
                constraints=limits,iterations=len(pool),pivots=turns)
