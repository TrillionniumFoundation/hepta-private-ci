"""Identify the event-channel mixture after an input step in round 46's three-state family."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.linalg import expm
from scipy.stats import beta


def generator(p, rate, recover, kappa):
    a, b = rate * p, rate * (1.0 - p)
    direct, near = kappa * a * p, (1.0 - kappa) * a
    return np.array([[-a, a-direct, direct],
                     [b, -(b+near), near],
                     [recover, 0.0, -recover]]), np.array([direct, near, 0.0])


def stationary(p, rate, recover):
    mass = np.array([1.0, p, rate * p**2 / recover])
    return mass / mass.sum()


def absorbing(p, rate, recover, kappa):
    q, intensity = generator(p, rate, recover, kappa)
    q[:2, 2] = 0.0
    transition = np.zeros((4, 4))
    transition[:3, :3] = q
    transition[:3, 3] = intensity
    return transition, intensity


def hit_bins(mu, p, rate, recover, kappa, window):
    """Unconditional early, late and no-event probabilities, each for the same trial."""
    aug, intensity = absorbing(p, rate, recover, kappa)
    h = float(np.max(np.abs(aug[:3, :3] @ aug[:3, :3] @ intensity)))
    full = float(mu @ expm(aug * window)[:3, 3])
    half = float(mu @ expm(aug * window * 0.5)[:3, 3])
    return np.array([half, full-half, 1.0-full]), h


def stationary_ratio(y0, y1, p0, p1):
    return (p0*p0*y1/(p1*y0) - p0) / (p1-p0)


def rate_from_bins(bins, dt, corrected):
    early, late = bins[:2]
    return (3*early-late if corrected else early+late)/dt


def uniformization(mu, aug, t):
    nu = np.max(-np.diag(aug))
    p = np.eye(4) + aug / nu
    state = np.r_[mu, 0.]
    coefficient = np.exp(-nu*t)
    probability = coefficient * state[-1]
    for i in range(1, 95):
        state = state @ p
        coefficient *= nu*t/i
        probability += coefficient*state[-1]
    return probability


def invariant_checks():
    ratios, semigroup_error, frac, interior_cases = [], [], [], 0
    for p0 in (.15, .35, .70):
        for p1 in (.08, .42, .90):
            for kappa in (0., .1, .5, .9, 1.):
                for rate, recover in ((.85, 1.), (4., .6), (17., 25.)):
                    mu = stationary(p0, rate, recover)
                    y = [float(mu @ generator(p, rate, recover, kappa)[1]) for p in (p0, p1)]
                    ratios.append(abs(stationary_ratio(*y, p0, p1)-kappa))
                    for refractory_mass in (.05,.50,.92):
                        a = (1-refractory_mass)/(1+p0)
                        m = np.array([a,a*p0,refractory_mass])
                        v = [float(m @ generator(p,rate,recover,kappa)[1]) for p in (p0,p1)]
                        ratios.append(abs(stationary_ratio(*v,p0,p1)-kappa))
                    for p,true in zip((p0,p1),y):
                        for t in (.02/max(rate,recover), .15/max(rate,recover), .65/max(rate,recover)):
                            bins, bound = hit_bins(mu,p,rate,recover,kappa,t)
                            aug,_ = absorbing(p,rate,recover,kappa)
                            semigroup_error.append(abs(uniformization(mu,aug,t) - sum(bins[:2])))
                            measured = rate_from_bins(bins,t,True)
                            bias = abs(measured-true)
                            assert bias <= bound*t*t/12 + 3e-12
                            if bound:
                                frac.append(bias/(bound*t*t/12))
                            interior_cases += 1
    assert max(ratios)<4e-14 and max(semigroup_error)<1e-13
    return dict(exact_inversions=len(ratios),max_exact_kappa_error=max(ratios),
                finite_window_cases=interior_cases,max_uniformization_abs_error=max(semigroup_error),
                max_observed_fraction_of_bias_bound=max(frac))


def exact_interval(successes, total, per_interval_error):
    alpha = per_interval_error/2
    low = 0. if successes == 0 else beta.ppf(alpha, successes, total-successes+1)
    high = 1. if successes == total else beta.ppf(1-alpha, successes+1, total-successes)
    return np.array([low, high])


def finite_sample():
    p0,p1,kappa,rate,recover = .35,.8,.6,4.1,2.3
    mu=stationary(p0,rate,recover)
    y=np.array([mu @ generator(p,rate,recover,kappa)[1] for p in (p0,p1)])
    rng=np.random.default_rng(20261130)
    rows=[]
    for t in (.32,.16,.08,.04,.02):
        pairs=[hit_bins(mu,p,rate,recover,kappa,t) for p in (p0,p1)]
        raw, corrected = [[rate_from_bins(b,t,flag) for b,_ in pairs] for flag in (False,True)]
        n=200000
        samples=[rng.multinomial(n,b,size=4096) for b,_ in pairs]
        estimates=[]
        for flag in (False,True):
            rates=[rate_from_bins(a.T/n,t,flag) for a in samples]
            rep=stationary_ratio(*rates,p0,p1)
            estimates.append(dict(mean=float(rep.mean()), rmse=float(np.sqrt(np.mean((rep-kappa)**2)))))
        # One prespecified independent 2-group draw and simultaneous exact-binomial intervals.
        # Transport rates and the intervention family are known; the mixture being estimated is not.
        first=rng.multinomial(n,pairs[0][0])
        second=rng.multinomial(n,pairs[1][0])
        rate_intervals=[]
        for counts,p in zip((first,second),(p0,p1)):
            ci_e=exact_interval(counts[0],n,.05/4)
            ci_l=exact_interval(counts[1],n,.05/4)
            # Bound sup ||K^2 k|| for every unknown kappa using the Markov generator row norm.
            bias_bound=4.0*max(rate,recover)**2*(rate*p)*t*t/12
            rate_intervals.append([max(0.,(3*ci_e[0]-ci_l[1])/t-bias_bound),
                                  (3*ci_e[1]-ci_l[0])/t+bias_bound])
        l0,u0=rate_intervals[0]; l1,u1=rate_intervals[1]
        ci=[max(0.,float(stationary_ratio(u0,l1,p0,p1))),
            min(1.,float(stationary_ratio(l0,u1,p0,p1))) if l0>0 else 1.]
        rows.append(dict(window=t,true_rates=y.tolist(),
                         uncorrected_population=float(stationary_ratio(*raw,p0,p1)),
                         corrected_population=float(stationary_ratio(*corrected,p0,p1)),
                         uncorrected_sampling=estimates[0],corrected_sampling=estimates[1],
                         two_arm_cell_counts=[first.tolist(),second.tolist()],
                         known_rate_bound_95_interval=ci))
    return dict(input_levels=[p0,p1],kappa=kappa,lambda_rate=rate,recovery_rate=recover,
                n_per_arm=n,replicated_trials=4096,seed=20261130,results=rows)


def confounding_witness():
    states=[np.array([.4,.2,.4]),np.array([.2,.3,.5])]
    kappas=[.25,.5]
    a=np.array([[mu @ generator(p,3.,2.,k)[1] for p in np.linspace(.01,.99,99)]
                 for mu,k in zip(states,kappas)])
    gap=float(np.max(abs(a[0]-a[1])))
    assert gap<2e-15
    apparent=[]
    for mu,k in zip(states,kappas):
        y=[mu@generator(p,3.,2.,k)[1] for p in (.4,.8)]
        apparent.append(float(stationary_ratio(*y,.4,.8)))
    return dict(states=[m.tolist() for m in states],true_kappas=kappas,
                max_gap_at_99_drives=gap,apparent_kappas=apparent)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    result=dict(exact=invariant_checks(),finite_sample=finite_sample(),confounding=confounding_witness())
    with args.output.open("x") as out:
        json.dump(result,out,indent=2,sort_keys=True,allow_nan=False)
        out.write("\n")
