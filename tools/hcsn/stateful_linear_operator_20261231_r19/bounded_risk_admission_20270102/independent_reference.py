"""Independent high-precision laws and exact active-set optimization."""

from fractions import Fraction
from itertools import product
from mpmath import mp


def high(value, ctx):
    f = Fraction(value)
    return ctx.mpf(f.numerator)/f.denominator


def first_passage(beta, diffusion, distance, duration, digits=200):
    c = mp.clone()
    c.dps = digits
    b, d, x, t = [high(v, c) for v in (beta, diffusion, distance, duration)]
    if t <= 0:
        return c.mpf(0)
    scale = c.sqrt(4*d*t)
    return (c.erfc((x-b*t)/scale)+c.exp(b*x/d)*c.erfc((x+b*t)/scale))/2


def resource_risk(problem, upper_actions, digits=200):
    c = mp.clone()
    c.dps = digits
    laws = []
    for cell, action in zip(problem['cells'], upper_actions):
        beta = Fraction(cell['beta'])-Fraction(action)
        d, reset, wait = [Fraction(cell[k]) for k in ('diffusion','reset','refractory')]
        available = Fraction(problem['duration'])
        if cell['kind'] == 'refractory':
            available -= wait-Fraction(cell['coordinate'])
            distance = reset
        else:
            distance = Fraction(cell['coordinate'])
        tails, count = [c.mpf(1)], 0
        while available-count*wait > 0:
            if count >= 64:
                raise ValueError('reference count support exceeded')
            tails.append(first_passage(beta,d,distance+count*reset,available-count*wait,digits))
            count += 1
        tails.append(c.mpf(0))
        laws.append([a-b for a,b in zip(tails[:-1],tails[1:])])
    initial, budget, weights = [problem[k] for k in
        ('resource_initial','resource_budget','resource_weights')]
    if len(laws) <= 4:
        rows = product(*(range(len(law)) for law in laws))
        answer = c.fsum(c.fprod(law[n] for law,n in zip(laws,counts)) for counts in rows
                       if initial+sum(w*n for w,n in zip(weights,counts)) > budget)
        method = 'complete_joint_enumeration'
    else:
        distribution = {initial:c.mpf(1)}
        for weight,law in zip(weights,laws):
            updated = {}
            for total,mass in distribution.items():
                for count,p in enumerate(law):
                    destination = total+weight*count
                    updated[destination] = updated.get(destination,c.mpf(0))+mass*p
            distribution = updated
        answer = c.fsum(p for total,p in distribution.items() if total>budget)
        method = 'unsaturated_full_resource_polynomial'
    return answer,laws,method


def projection(case):
    m, low, high_bound, metric, gradient = [[Fraction(v) for v in case[k]]
        for k in ('nominal','lower','upper','metric','gradient')]
    bound = Fraction(case['bound'])
    feasible = []
    box = [min(u,max(l,a)) for a,l,u in zip(m,low,high_bound)]
    def record(v):
        if all(l<=a<=u for a,l,u in zip(v,low,high_bound)) and sum(
                g*a for g,a in zip(gradient,v)) <= bound:
            feasible.append((sum(h*(a-base)**2/2 for h,a,base in zip(metric,v,m)),tuple(v)))
    record(box)
    for pattern in product((-1,0,1),repeat=len(m)):
        free = [i for i,k in enumerate(pattern) if k==0]
        point = [low[i] if k==-1 else high_bound[i] for i,k in enumerate(pattern)]
        if not free:
            record(point)
            continue
        offset = sum(gradient[i]*(m[i] if i in free else point[i]) for i in range(len(m)))
        denominator = sum(gradient[i]**2/metric[i] for i in free)
        if denominator:
            multiplier = (offset-bound)/denominator
            for i in free:
                point[i] = m[i]-multiplier*gradient[i]/metric[i]
            record(point)
    return min(feasible) if feasible else None
