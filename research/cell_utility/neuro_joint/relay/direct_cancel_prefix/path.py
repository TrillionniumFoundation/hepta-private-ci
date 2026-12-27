from fractions import Fraction as F
from random import Random
from ..direct_cancel_cells.model import loss
from ..direct_cancel_dual.solve import SCALE
from ..direct_cancel_pair.outcomes import reply
from ..direct_repeated.study import check


def draw(prior,alternative,outside,m,pos,ask):
    buy,lower,policy,reject = alternative
    if not buy:
        return (),prior,False
    rng = Random(24512837+pos)
    i = rng.randrange(m)
    z = ask(i)
    if z and m>1:
        rate = policy[0][z-1]
        check((rate*SCALE*SCALE).denominator==1,"continuation grid")
        if rng.randrange(SCALE*SCALE)<rate*SCALE*SCALE:
            if reject[z-1]:
                return ((i,z),),outside[z-1],True
            j = rng.randrange(m-1)
            j += int(j>=i)
            w = ask(j)
            return ((i,z),(j,w)),reply(policy,z,w),False
    return ((i,z),),reply(policy,z),False


def paths(prior,alternative,outside,statuses):
    buy,lower,policy,reject = alternative
    if not buy:
        yield F(1),0,prior,False
        return
    m = len(statuses)
    for i,z in enumerate(statuses):
        a = policy[0][z-1] if z and m>1 else F(0)
        if a<1:
            yield (1-a)/m,1,reply(policy,z),False
        if a:
            if reject[z-1]:
                yield a/m,1,outside[z-1],True
            else:
                for j,w in enumerate(statuses):
                    if j!=i:
                        yield a/m/(m-1),2,reply(policy,z,w),False


def conditional(joint,net,by_world,statuses):
    """Realized prefix probabilities and losses under the actual fixed world."""
    buy,_,policy,_ = joint
    m = len(statuses)
    for z,j in net.items():
        a = policy[0][z-1]
        if not buy or not a:
            continue
        n = statuses.count(z)
        mass = F(n,m)*a
        value = F(0)
        if n:
            rest = tuple(statuses.count(i)-int(i==z) for i in range(3))
            value = by_world[z-1][rest]
            check(value>=j,"conditional bound")
        yield z,j,mass,value
