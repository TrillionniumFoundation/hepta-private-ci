"""First-passage renewal checkpoints, missing ages and a shared-latent split.

Only the analytic fixed-drift model and synthetic draws are used. No neural
weights, forecasts, calendar count pairs or HIA kernels are imported.
"""
from pathlib import Path
import argparse
import json
import math
from dataclasses import dataclass

from scipy.special import ndtr
from scipy.integrate import quad
import numpy as np

UPSTREAM = 'f93ae73a44f3865c4c55be3d21e2a1bcb64802d5'
BLOB = 'fc1aa7b2eca91422fe8278e88634c72c3de23dff'
SEED = 581734
ROOT2PI = math.sqrt(2*math.pi)


def check(ok, name):
    if not ok:
        raise ArithmeticError(name)


def integrate(fun, lo, hi, knots=()):
    grid = [lo]+sorted(set(a for a in knots if lo < a < hi))+[hi]
    return sum(quad(fun, a, b, epsabs=2e-12, epsrel=2e-11, limit=250)[0]
               for a,b in zip(grid, grid[1:]))


@dataclass(frozen=True)
class Model:
    mu: float = .03355
    sigma: float = .23
    reset: float = .25
    initial: float = .25
    dead: float = .25

    def q(self, x):
        return math.exp(-2*max(self.mu,0.)*x/self.sigma**2)

    def cdf(self, x, u):
        if u <= 0:
            return 0.
        z = self.sigma*math.sqrt(u)
        return float(ndtr(-(x+self.mu*u)/z)
                     +math.exp(-2*self.mu*x/self.sigma**2)*ndtr(-(x-self.mu*u)/z))

    def pdf(self, x, u):
        if u <= 0:
            return 0.
        v = self.sigma*math.sqrt(u)
        return (x/(ROOT2PI*u*v))*math.exp(-.5*((x+self.mu*u)/v)**2)

    def survival(self, x, u):
        return 1.-self.cdf(x,u)

    def start(self, count, elapsed):
        check(elapsed >= 0. and count >= 0, 'elapsed or count')
        if not count:
            return self.initial, elapsed, 0.
        return self.reset, max(elapsed-self.dead,0.), max(self.dead-elapsed,0.)

    def no_event(self, age, h, count=1):
        x,u,r = self.start(count,age)
        return self.survival(x,u+max(h-r,0.))/self.survival(x,u)

    def residual(self, age, h, count=1):
        x,u,r = self.start(count,age)
        return 0. if h<=r else self.pdf(x,u+h-r)/self.survival(x,u)

    def atom(self, age, count=1):
        x,u,r = self.start(count,age)
        return (1-self.q(x))/self.survival(x,u)

    def mode(self):
        a, v = self.reset, self.sigma**2
        return 2*a*a/(3*v+math.sqrt(9*v*v+4*self.mu**2*a*a))

    def killed_expect(self, u, fun):
        # Conditional expectation under the absorbed transition density,
        # integrated in standard-normal coordinates. The omitted normal
        # probability is at most 2 Phi(-12) before dividing by survival.
        a, sigma = self.reset, self.sigma
        scale = sigma*math.sqrt(u)
        loc = a+self.mu*u
        def density(z):
            y = loc+scale*z
            return (math.exp(-z*z/2)/ROOT2PI
                    *-math.expm1(-2*a*y/(scale*scale))*fun(y))
        return integrate(density,max(-12.,-loc/scale),12.,(0.,))/self.survival(a,u)


def checkpoint_oracles():
    max_mass = max_forecast = max_restart = max_short = max_atom = 0.
    tests = count_tests = 0
    for mu in (-.03355,0.,.03355):
        m = Model(mu=mu, initial=.31)
        for u in (.01,.1,.5,1.5,3.):
            age = u+m.dead
            max_mass = max(max_mass,abs(m.killed_expect(u,lambda y:1.)-1))
            max_atom = max(max_atom,abs(m.killed_expect(u,lambda y:1-m.q(y))-m.atom(age)))
            for h in (.02,.2,1.):
                a = m.killed_expect(u,lambda y:m.cdf(y,h))
                max_forecast = max(max_forecast,abs(a-(1-m.no_event(age,h))))
                tests += 1
        for n in (0,1,4):
            for age in (0.,.07,.24,.25,.26,.55,1.25,2.8):
                for left,right in ((.03,.04),(.08,.19),(.25,.25),(.4,.9)):
                    whole = m.no_event(age,left+right,n)
                    parts = m.no_event(age,left,n)*m.no_event(age+left,right,n)
                    max_restart = max(max_restart,abs(parts-whole))
                    count_tests += 1
                    if left<=m.dead:
                        # Any event precludes a second event in this window.
                        mass = integrate(lambda h:m.residual(age,h,n),0.,left,(m.start(n,age)[2],))
                        max_short = max(max_short, abs(mass+m.no_event(age,left,n)-1.))
    check(max(max_mass,max_forecast,max_restart,max_short,max_atom)<2e-10, 'checkpoint oracle')
    return dict(drift_signs=3, initial_distance=.31, killed_density_forecasts=tests,
                silent_restart_checks=count_tests, killed_mass_max_error=max_mass,
                defective_atom_max_error=max_atom, killed_forecast_max_error=max_forecast,
                silent_split_max_error=max_restart, single_jump_mass_max_error=max_short)


def histories(m,t,h):
    # At time t, N(t)=1 and the age lies in [lo,hi). Each bin is witnessed
    # by counts at t-hi, t-lo, and t. Age has no atoms in these cases.
    def weight(A):
        return m.pdf(m.initial,t-A)*m.survival(m.reset,A-m.dead)
    def window(l,r):
        def mean(fun):
            return integrate(lambda A:weight(A)*fun(A),l,r,(m.dead,m.dead-h))
        mass = mean(lambda a:1.)
        return dict(age=[l,r], first_event_window=[t-r,t-l], mass=mass,
                    mean_age=mean(lambda A:A)/mass, ready_probability=mean(lambda A:float(A>=m.dead))/mass,
                    event_probability=mean(lambda A:1-m.no_event(A,h))/mass,
                    never_again=mean(m.atom)/mass)
    cases = {key:window(a,b) for key,a,b in [
        ('count_only',0.,t), ('refractory',0.,.05), ('newly_active',.25,.27),
        ('middle_active',.74,.76), ('old_active',2.70,2.72)]}
    ref = m.cdf(m.initial,t)-m.cdf(m.initial+m.reset,t-m.dead)
    check(abs(cases['count_only']['mass']-ref)<1e-10, 'count-one normalization')
    e,a,b,c = (cases[k] for k in ('refractory','newly_active','middle_active','old_active'))
    check(min(row['mass'] for row in cases.values())>0. and
          abs(e['event_probability'])<1e-14 and
          min(a['ready_probability'],b['ready_probability'],c['ready_probability'])>1-1e-12,
          'history windows')
    alpha = (c['mean_age']-b['mean_age'])/(c['mean_age']-a['mean_age'])
    # Produce a genuine coarse observation with this posterior. Independent
    # thinning probabilities are fixed by window masses, not future outcomes.
    mass = min(a['mass']/alpha,c['mass']/(1-alpha))
    select = [mass*alpha/a['mass'],mass*(1-alpha)/c['mass']]
    mix = lambda key: alpha*a[key]+(1-alpha)*c[key]
    gap = b['event_probability']-mix('event_probability')
    check(abs(mix('mean_age')-b['mean_age'])<1e-13 and
          0<alpha<1 and min(select)>0 and max(select)<1+1e-12 and gap>.04,
          'mean age alias')
    return dict(time=t, horizon=h, bins=cases,
                refractory_vs_middle=b['event_probability']-e['event_probability'],
                active_vs_active=b['event_probability']-a['event_probability'],
                same_mean=dict(first_window='newly_active', second_window='old_active',
                    posterior_weight_first=alpha, independent_retention_probabilities=select,
                    observation_mass=mass, ready_probability=mix('ready_probability'),
                    mean_age=mix('mean_age'), event_probability=mix('event_probability'),
                    compare_window='middle_active', absolute_gap=gap,
                    worst_error_lower_bound=abs(gap)/2))


def latent_split(m,u,h):
    p = m.killed_expect(u,lambda y:m.cdf(y,h))
    shared = m.killed_expect(u,lambda y:m.cdf(y,h)**2)
    oracle = 1-m.no_event(u+m.dead,h)
    check(abs(oracle-p)<2e-11 and p*p < shared < p, 'split oracle')
    # An exact killed-law draw by conditioning a Brownian endpoint on
    # non-crossing using the Brownian-bridge survival probability. Independent
    # first-passage draws afterward use the finite mass and a Wald variate.
    n = 250000
    rng = np.random.default_rng(SEED)
    def sample():
        y = m.reset+m.mu*u+m.sigma*math.sqrt(u)*rng.standard_normal(2*n)
        y = y[y>0]
        good = -np.expm1(-2*m.reset*y/(m.sigma**2*u))
        out = y[rng.random(len(y))<good]
        check(len(out)>=n, 'insufficient survivors')
        return out[:n], len(out)
    def fires(x):
        check(m.mu>0,'positive drift oracle')
        eligible = rng.random(n) < np.exp(-2*m.mu*x/m.sigma**2)
        waiting = rng.wald(x/m.mu,(x/m.sigma)**2)
        return eligible & (waiting<=h)
    x, na = sample()
    y, nb = sample()
    first = fires(x)
    sibling = fires(x)
    redraw = fires(y)
    mc = {}
    for name,mask,expected in [('single',first,p),('inherited',first&sibling,shared),
                               ('independent_redraw',first&redraw,p*p)]:
        observed = float(mask.mean())
        se = math.sqrt(expected*(1-expected)/n)
        z = (observed-expected)/se
        check(abs(z)<6., 'synthetic independent check')
        mc[name] = dict(events=int(mask.sum()), probability=observed, target=expected,
                        standard_error=se, z=z)
    return dict(active_age=u, age_since_hit=u+m.dead, horizon=h,
                single=p, inherited_distance_independent_future_noise=shared,
                independent_redraw=p*p, identical_future_noise_and_distance=p,
                joint_gap=shared-p*p, ratio=shared/(p*p),
                sibling_given_first=shared/p,
                visible_distance_cases=[dict(distance=x,event_probability=m.cdf(x,h))
                                        for x in [.04,.25,.45]],
                restart_at_reset_wrong=m.cdf(m.reset,h),
                monte_carlo=dict(seed=SEED,pairs=n,candidates_per_pool=2*n,accepted=[na,nb],results=mc))


def tv_distance(m,a,b):
    # Separate the infinity atom. Split the continuous part near both
    # support edges, both shifted modes and the tail for stable integration.
    knots=[.1,.5,1.,2.,4.,8.,16.,32.]
    for age in [a,b]:
        _,u,r=m.start(1,age)
        knots.extend((r,r+m.mode()-u))
    # h = (1-z)^(-2) - 1 maps infinite algebraic tails to z in [0,1).
    def diff(z):
        h=(1-z)**(-2)-1
        return abs(m.residual(a,h)-m.residual(b,h))*2/(1-z)**3
    integral = integrate(diff,0.,1.,tuple(1-1/math.sqrt(1+t) for t in knots if t>0))
    return .5*(integral+abs(m.atom(a)-m.atom(b)))


def compression():
    out = {}
    for mu in (-.03355,0.,.03355):
        m = Model(mu=mu)
        active_max = 3.
        bits = 10
        step = (m.dead+active_max)/(1<<bits)
        peak = m.pdf(m.reset,m.mode())
        L = peak/m.survival(m.reset,active_max)
        ages = [0.,.05,.1,.15,.2499,.25,.2501,.27,.5,.75,1.,1.25,1.5,2.,2.4,2.99,3.25]
        worst = 0.
        for a in ages:
            j = min(int(a/step),(1<<bits)-1)
            b = (j+.5)*step
            tv = tv_distance(m,a,b)
            check(tv <= L*abs(a-b)+2e-10, 'variation bound')
            worst = max(worst,tv)
        out[str(mu)] = dict(active_max=active_max, bits=bits, age_step=step,
                            peak_time=m.mode(), peak_density=peak,
                            finite_age_L=L, all_age_L_if_positive=peak/(1-m.q(m.reset)) if mu>0 else None,
                            path_tv_upper_bound=L*step/2, tested_ages=ages,
                            numerical_max_residual_tv=worst)
    return out


def main(path):
    m = Model()
    report = dict(source_commit=UPSTREAM,source_blob=BLOB,model=vars(m),
                  checks=checkpoint_oracles(), histories=histories(m,3.,.2),
                  split=latent_split(m,.5,.2),compression=compression())
    with path.open('x') as f:
        json.dump(report,f,indent=2,allow_nan=False)
        f.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,required=True)
    main(p.parse_args().out)
