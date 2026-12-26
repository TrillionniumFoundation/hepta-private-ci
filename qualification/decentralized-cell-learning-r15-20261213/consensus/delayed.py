"""Conditional delayed progress and first passage. All inputs are abstract declarations."""
from fractions import Fraction as F
from math import comb, lcm

P, Q = F(1, 5), F(13, 20)


def check(p, q, delay):
    if not (type(p) is F and type(q) is F and 0 < p < q < 1
            and type(delay) is int and delay >= 1):
        raise ValueError('require rational 0 < p < q < 1, integer delay >= 1')


def vertices(p, q):
    return max(F(0), p+q-1), p


def outcomes(p, q, t):
    return ((0,0,1-p-q+t),(1,0,p-t),(0,1,q-t),(1,1,t))


def cycle(p, q, delay, t):
    for x,y,mass in outcomes(p,q,t):
        m = (delay-1)*y
        for k in range(m+1):
            yield x+k, y, mass*comb(m,k)*p**k*(1-p)**(m-k)


def scale(p, q, delay, cap):
    """Maximum chance of hitting before reaching cap at a renewal is 1-u[d]/u[cap]."""
    check(p, q, delay)
    if type(cap) is not int or cap < 2:
        raise ValueError('need a positive starting distance below cap')
    kernels = [list(cycle(p,q,delay,t)) for t in vertices(p,q)]
    u = [F(0),F(1)]
    policy = []
    for d in range(1, cap):
        def next_value(kernel):
            more = sum(w for x,y,w in kernel if x==0 and y==1)
            rest = sum(w*u[d-x+y] for x,y,w in kernel if x<d and x>=y)
            return (u[d]-rest)/more
        a,b = map(next_value,kernels)
        u.append(max(a,b))
        policy.append('H' if b>a else 'L' if b<a else '=')
        if u[-1] <= u[-2]:
            raise ArithmeticError('invalid scale')
    return u,''.join(policy)


def mgf(p, q, delay, z):
    """Worst moment of total adverse credit minus the eventual delivery in a cycle."""
    b = (1+p*(z-1))**(delay-1)/z
    return max(sum(w*z**x*(b if y else 1) for x,y,w in outcomes(p,q,t))
               for t in vertices(p,q))


def root(p, q, delay, bits=35):
    """Enclose the second root of the maximum cycle moment with dyadic rationals."""
    check(p,q,delay)
    if p*(1+(delay-1)*q) >= q:
        return None
    low, high = F(1), F(2)
    while mgf(p,q,delay,high) <= 1:
        high *= 2
    for _ in range(bits):
        mid = (low+high)/2
        if mgf(p,q,delay,mid) <= 1:
            low = mid
        else:
            high = mid
    if not 1 < low < high:
        raise ArithmeticError('increase root precision')
    return low,high


def risk_bounds(u, z, d):
    """Enclose lifetime probability by charging the certified residual at exact exit."""
    if type(d) is not int or d < 1 or d >= len(u)-1 or z <= 1:
        raise ValueError('distance or root')
    escape = u[d]/u[-1]
    return 1-escape, 1-escape+escape*z**(2-len(u))


def round_out(a, b, places=15):
    if not 0 <= a <= b:
        raise ValueError('outward rounding requires nonnegative ordered endpoints')
    unit = 10**places
    def render(integer):
        return f'{integer//unit}.{integer%unit:0{places}d}'
    return [render(int(a*unit)), render(-(-b.numerator*unit//b.denominator))]


def finite(p, q, delay, horizon, gap=1, mode='prefix', minimum=0, ratio=F(1),
           deficit=0, stock=0, unit=2):
    """Slot-level Bellman, with exact common denominator. Busy phases count DOWN."""
    from functools import lru_cache
    check(p,q,delay)
    if mode not in ('prefix','growth','quality','joint','endpoint'):
        raise ValueError('mode')
    tail = mode in ('prefix','endpoint','joint')
    quality = mode in ('quality','joint')
    den = lcm(p.denominator,q.denominator)
    cases = [[(x,y,int(w*den)) for x,y,w in outcomes(p,q,t) if w] for t in vertices(p,q)]
    busy = [(0,0,int((1-p)*den)), (1,0,int(p*den))]
    @lru_cache(None)
    def solve(n, r, i, j):
        if n == 0:
            return int(j<minimum or (quality and unit*i+stock > ratio*(unit*j-deficit)))
        def event(x,y):
            count = r or delay*y
            delivered = int(count==1)
            if tail and i+x >= gap+j+(delivered if mode=='endpoint' else 0):
                return den**(n-1)
            return solve(n-1,max(0,count-1),i+x,j+delivered)
        plans = [busy] if r else cases
        return max(sum(w*event(x,y) for x,y,w in row) for row in plans)
    return F(solve(horizon,0,0,0),den**horizon)


def growth(p, q, delay, n, m):
    """Worst chance of fewer than m completed units after n slots."""
    check(p,q,delay)
    if m <= 0:
        return F(0)
    trials = n-(delay-1)*m
    if trials < m:
        return F(1)
    return sum(comb(trials,k)*q**k*(1-q)**(trials-k) for k in range(m))


def tail_certificate(p, q, delay, u, policy):
    """Exact sum of scale increments. Returns None unless the tail is certified."""
    if p+q > 1 or p*(1+q*(delay-1)) >= q:
        return None
    order = max(1, delay-2)
    a = (1-p)**(delay-1)
    def prob(k):
        return comb(delay-1,k)*p**k*(1-p)**(delay-1-k)
    coeff = [(int(j==1)*p/q+sum(prob(k) for k in range(j+1,delay)))/a
             for j in range(1,order+1)]
    if sum(coeff) >= 1:
        raise ArithmeticError('unstable tail')
    inc = [v-w for v,w in zip(u[1:],u)]
    for m in range(max(2,delay),len(inc)):
        if policy[m-1]=='H' or any(inc[m-j+1]>inc[m-j] for j in range(1,order+1)):
            continue
        if inc[m] != sum(c*inc[m-j] for j,c in enumerate(coeff,1)):
            raise ArithmeticError('recurrence violated at certificate')
        residual = sum(c*sum(inc[m+1-j:m+1]) for j,c in enumerate(coeff,1))/(1-sum(coeff))
        return m, coeff, u[m+1]+residual
    return None
