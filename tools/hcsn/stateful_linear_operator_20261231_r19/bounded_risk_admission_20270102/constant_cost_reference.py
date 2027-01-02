"""Independent high-precision density quadrature for fixed-policy costs."""
from fractions import Fraction
from functools import lru_cache
import mpmath as mp


def precision_cache(size):
    def decorate(function):
        @lru_cache(maxsize=size)
        def cached(digits,*args):
            return function(*args)
        def wrapped(*args):
            return cached(mp.mp.dps,*args)
        wrapped.cache_info=cached.cache_info
        wrapped.cache_clear=cached.cache_clear
        return wrapped
    return decorate


def number(v):
    f = Fraction(v)
    return mp.mpf(f.numerator)/f.denominator


def density(b, d, x, t):
    if t <= 0:
        return mp.mpf(0)
    return x*mp.exp(-(x-b*t)**2/(4*d*t))/mp.sqrt(4*mp.pi*d*t**3)


def breaks(b, d, x, duration, lower=0):
    lower, duration = mp.mpf(lower), mp.mpf(duration)
    points = [lower, duration]
    for part in (mp.mpf(1)/32, mp.mpf(1)/8, mp.mpf(1)/2):
        if lower < duration*part < duration:
            points.append(duration*part)
    mode = x*x/(3*d+mp.sqrt(9*d*d+b*b*x*x))
    if lower < mode < duration:
        points.append(mode)
    return sorted(set(points))


@precision_cache(1024)
def passage_quadrature(beta, diffusion, distance, duration):
    b,d,x,t = map(number, (beta,diffusion,distance,duration))
    if t <= 0:
        return mp.mpf(0),mp.mpf(0),mp.mpf(0)
    pair = mp.quad(lambda s:(1+1j*s)*density(b,d,x,s), breaks(b,d,x,t))
    f, moment = mp.re(pair),mp.im(pair)
    return f,moment,t*f-moment


@precision_cache(256)
def clock_quadrature(beta,diffusion,reset,wait,kind,coordinate,duration,action):
    b,d,a,r,x,t,u = map(Fraction,(beta,diffusion,reset,wait,coordinate,duration,action))
    if kind == 'refractory':
        t,x = max(Fraction(0),t-r+x),a
    if t == 0:
        return dict(mean=mp.mpf(0),second_moment=mp.mpf(0),active_time=mp.mpf(0),probabilities=[mp.mpf(1)])
    ratio = t/r
    count = -(-ratio.numerator//ratio.denominator)
    tails,occupancy = [mp.mpf(1)],mp.mpf(0)
    for k in range(1,count+1):
        y,upper,lower = x+(k-1)*a,t-(k-1)*r,max(Fraction(0),t-k*r)
        f,_,_ = passage_quadrature(b-u,d,y,upper)
        tails.append(f)
        lower_cdf = passage_quadrature(b-u,d,y,lower)[0] if lower else mp.mpf(0)
        bm,dm,ym,um,lm = map(number,(b-u,d,y,upper,lower))
        occupancy += number(r)*lower_cdf + mp.quad(
            lambda s:(um-s)*density(bm,dm,ym,s),breaks(bm,dm,ym,um,lm))
    tails.append(mp.mpf(0))
    return dict(mean=mp.fsum(tails[1:]),
                second_moment=mp.fsum((2*k-1)*tails[k] for k in range(1,count+1)),
                active_time=number(t)-occupancy,
                probabilities=[tails[k]-tails[k+1] for k in range(count+1)])


def evaluate(problem,actions,fees):
    rows=[clock_quadrature(c['beta'],c['diffusion'],c['reset'],c['refractory'],
                          c['kind'],c['coordinate'],problem['duration'],u)
          for c,u in zip(problem['cells'],actions)]
    count=mp.fsum(number(float(h))*row['mean'] for h,row in zip(fees['hit_costs'],rows))
    for i,j,kappa in fees['pair_costs']:
        count += number(float(kappa))*(fees['prior_counts'][i]*rows[j]['mean']
                                +fees['prior_counts'][j]*rows[i]['mean']
                                +rows[i]['mean']*rows[j]['mean'])
    energy=mp.fsum(number(float(fees['temperature']))*number(u)**2/(4*number(c['diffusion']))*row['active_time']
                   for c,u,row in zip(problem['cells'],actions,rows))
    used,budget=problem['resource_initial'],problem['resource_budget']
    if used > budget:
        risk=mp.mpf(1)
    else:
        cap=budget-used+1
        dist={0:mp.mpf(1)}
        for weight,row in zip(problem['resource_weights'],rows):
            updated={}
            for total,mass in dist.items():
                for k,p in enumerate(row['probabilities']):
                    slot=min(cap,total+weight*k)
                    updated[slot]=updated.get(slot,mp.mpf(0))+mass*p
            dist=updated
        risk=dist.get(cap,mp.mpf(0))
    return dict(risk=risk,original_count_cost=count,original_active_energy=energy,
                original_total_cost=count+energy,cells=rows)
