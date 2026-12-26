"""Two information sets under the same unknown single-switch law."""
from fractions import Fraction as F
from math import lcm
from ..direct_flight.simulator import check


def alternatives(k):
    # False denotes independent, True persistent within a deployment.
    return tuple(sorted({(b,)*i+(not b,)*(k-i)
                         for b in (False,True) for i in range(k+1)}))


def scale(k):
    return 2*4**k


def advance(mass):
    # From a just-processed eligible candidate to the next eligible one.
    out = []
    carry = 0
    for value in mass:
        out.append(carry)
        check((carry+value)%2==0,"exact gate weights")
        carry = (carry+value)//2
    return tuple(out)


def concealed(y,laws):
    k = len(y)
    table = {}
    def extend(i,pos,weights):
        if i==k:
            return
        skip,ask = [],[]
        children = [[] for _ in range(3)]
        for bits,mass in zip(laws,weights,strict=True):
            skip.append(sum(w*(v-11) for w,v,z in zip(mass,y,bits,strict=True) if z))
            ask.append(sum(w*(22-v)//2 for w,v,z in zip(mass,y,bits,strict=True) if not z))
            children[0].append(advance(mass))
            children[1].append(advance([v*(not z)//2 for v,z in zip(mass,bits,strict=True)]))
            children[2].append(advance([v*(1+z)//2 for v,z in zip(mass,bits,strict=True)]))
        table[pos] = skip,ask
        for j,w in enumerate(children):
            extend(i+1,3*pos+j+1,w)
    initial = [scale(k)>>(j+1) for j in range(k)]
    extend(0,0,[initial]*len(laws))
    return table


def revealed(y,laws):
    k = len(y)
    table = {}
    def extend(i,pos,mass):
        if i==k:
            return
        skip,ask = [],[]
        children = [[] for _ in range(3)]
        for bits,w in zip(laws,mass,strict=True):
            z = bits[i]
            skip.append(w//2*z*(y[i]-11))
            ask.append(w//4*(not z)*(22-y[i]))
            # If this candidate gate closes there is no paid observation.
            # The belief on that path also applies to a voluntary decline.
            children[0].append(w//2)
            children[1].append(w//4*(not z))
            children[2].append(w//4*(1+z))
        table[pos] = skip,ask
        for j,w in enumerate(children):
            extend(i+1,3*pos+j+1,w)
    extend(0,0,[scale(k)]*len(laws))
    return table


def best(table,prior,k,clock):
    """Return the entire regret vector of one optimal response."""
    unit = lcm(*(F(x).denominator for x in prior))
    coefficients = tuple(int(x*unit) for x in prior)
    zero = (0,)*len(prior)
    def dp(i):
        if i not in table:
            return zero,0
        stay,take = table[i]
        (a,u),(b,v),(c,w) = [dp(3*i+j) for j in (1,2,3)]
        before = tuple(x+(1+clock)*q for x,q in zip(stay,a,strict=True))
        after = tuple(x+clock*q+r+s for x,q,r,s in zip(take,a,b,c,strict=True))
        delta = sum(p*(x-y) for p,x,y in zip(coefficients,after,before,strict=True))
        if delta<0:
            return after,(1<<i)|v|w|(u if clock else 0)
        return before,u
    charge,bits = dp(0)
    return tuple(F(v,scale(k)) for v in charge),bits
