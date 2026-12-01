"""Exact continuously absorbed two-stage Gaussian likelihood and convexity checks.

Quadrature integrates the positive killed transition kernel, not endpoint-only
survival. Stage times and positive noise scales are fixed and known. Parameters
are the initial positive margin and the two deterministic drift coefficients.
"""
import argparse
import json
from math import exp, expm1, log, log1p, pi, sqrt
from pathlib import Path

import numpy as np
from scipy.integrate import quad, quad_vec
from scipy.special import log_ndtr


def killed(time, x, y, drift, sigma):
    if min(x, y) <= 0:
        return 0.
    variance = sigma * sigma * time
    return (exp(-(y-x-drift*time)**2/(2*variance)) / sqrt(2*pi*variance)
            * (-expm1(-2*x*y/variance)))


def kernel_score(time, x, y, drift, sigma):
    variance = sigma * sigma * time
    s = 2*x*y/variance
    wall = s/expm1(s) if s < 50 else s*exp(-s)/(-expm1(-s))
    return np.array([(y-x-drift*time)/variance+wall/x,
                     (y-x-drift*time)/(sigma*sigma)])


def first_density(time, x, drift, sigma):
    if x <= 0 or time <= 0:
        return 0.
    return x * exp(-(x+drift*time)**2/(2*sigma*sigma*time)) / (sigma*sqrt(2*pi)*time**1.5)


def survival(time, x, drift, sigma):
    if x <= 0:
        return 0.
    if time == 0:
        return 1.
    width = sigma * sqrt(time)
    a = log_ndtr((x+drift*time)/width)
    b = -2*drift*x/(sigma*sigma) + log_ndtr((-x+drift*time)/width)
    return exp(a) * (-expm1(min(0., b-a)))


def two_stage(theta, endpoint, times=(.35, .8), sigmas=(.8, 1.1), scaled_event=True):
    """Return likelihood, analytic parameter gradient and quadrature error."""
    start, first, second = np.asarray(theta, dtype=float)
    t1, t2 = times
    s1, s2 = sigmas
    if start <= 0 or min(t1, t2, s1, s2) <= 0:
        raise ValueError('Require positive initial margin, times and known noise.')
    if endpoint not in ('event', 'censor'):
        raise ValueError('Use an exact event time or right censoring.')

    def integrand(y):
        k = killed(t1, start, y, first, s1)
        if k == 0 or y == 0:
            return np.zeros(4)
        score = kernel_score(t1, start, y, first, s1)
        if endpoint == 'event':
            read = first_density(t2, y, second, s2)
            derivative = -(y+second*t2)/(s2*s2) * read
        else:
            read = survival(t2, y, second, s2)
            logmass = -2*second*y/(s2*s2)+log_ndtr((-y+second*t2)/(s2*sqrt(t2)))
            derivative = 2*y/(s2*s2)*exp(logmass)
        return k*np.array([read, score[0]*read, score[1]*read, derivative])

    if endpoint == 'event' and scaled_event:
        # Resolves the near-wall layer when the last interval tends to zero.
        scale = s2*sqrt(t2)
        result, error = quad_vec(lambda z:scale*integrand(scale*z), 0, np.inf,
                                 epsabs=2e-12, epsrel=2e-11)
    else:
        result, error = quad_vec(integrand, 0, np.inf, epsabs=2e-12, epsrel=2e-11)
    return float(result[0]), result[1:], float(error)


def nll_gradient(theta, endpoint):
    likelihood, gradient, _ = two_stage(theta, endpoint)
    return -log(likelihood), -gradient/likelihood


def constant_limit():
    rows=[]
    for margin in (.2, .8, 1.7):
        for drift in (-1.2, 0., .8):
            total, sigma = 1.15, .8
            for endpoint in ('event', 'censor'):
                value, grad, error = two_stage([margin, drift, drift], endpoint, sigmas=(sigma, sigma))
                if endpoint == 'event':
                    exact = first_density(total, margin, drift, sigma)
                    dx = exact*(1/margin-(margin+drift*total)/(sigma*sigma*total))
                    dm = -exact*(margin+drift*total)/(sigma*sigma)
                else:
                    exact = survival(total, margin, drift, sigma)
                    h = 1e-5
                    dx = (survival(total, margin+h, drift, sigma)-survival(total, margin-h, drift, sigma))/(2*h)
                    dm = (survival(total, margin, drift+h, sigma)-survival(total, margin, drift-h, sigma))/(2*h)
                difference = max(abs(value-exact), abs(grad[0]-dx), abs(grad[1]+grad[2]-dm))
                if difference > 2e-8:
                    raise AssertionError('Constant-coefficient semigroup limit failed.')
                rows.append(dict(margin=margin, drift=drift, endpoint=endpoint, likelihood=value,
                                 exact=exact, maximum_value_and_gradient_error=float(difference),
                                 quadrature_error_estimate=error))
    return rows


def conservation():
    rows=[]
    for theta in ([.8,-.3,.5], [.3,.6,-.7], [1.4,-.8,-.2]):
        t1,t2=.35,.8
        event1,error1=quad(lambda t:first_density(t,theta[0],theta[1],.8),0,t1,
                            epsabs=1e-10,epsrel=1e-10)
        event2,error2=quad(lambda t:two_stage(theta,'event',times=(t1,t))[0],0,t2,
                            epsabs=1e-9,epsrel=1e-9)
        live,_,error3=two_stage(theta,'censor')
        defect=abs(event1+event2+live-1)
        if defect>1e-7:
            raise AssertionError('Continuous event density plus survivor mass is not one.')
        rows.append(dict(parameters=theta, first_stage_event_mass=event1,
                         second_stage_event_mass=event2, final_survival=live,
                         mass_defect=defect, outer_quadrature_error_estimates=[error1,error2,error3]))
    return rows


def convexity_and_derivatives():
    rng=np.random.default_rng(202612013)
    points=np.column_stack((rng.uniform(.2,1.5,32),rng.uniform(-1.2,1.2,(32,2))))
    rows=[]
    for endpoint in ('event','censor'):
        minimum, hessian_error, gradient_error, jensen = np.inf,0.,0.,-np.inf
        independent_integral_error=0.
        for theta in points:
            value,gradient=nll_gradient(theta,endpoint)
            h=1e-5
            eye=np.eye(3)*h
            fd=np.array([(nll_gradient(theta+v,endpoint)[0]-nll_gradient(theta-v,endpoint)[0])/(2*h)
                         for v in eye])
            gradient_error=max(gradient_error,float(np.max(abs(fd-gradient))))
            matrices=[]
            for step in (2e-5,1e-5):
                probes=np.eye(3)*step
                raw=np.column_stack([(nll_gradient(theta+v,endpoint)[1]-nll_gradient(theta-v,endpoint)[1])/(2*step)
                                     for v in probes])
                matrix=(raw+raw.T)/2
                matrices.append(matrix)
                minimum=min(minimum,float(np.linalg.eigvalsh(matrix)[0]))
            hessian_error=max(hessian_error,float(np.max(abs(matrices[0]-matrices[1]))))
            if endpoint=='event':
                independent_integral_error=max(independent_integral_error,
                    abs(exp(-value)-two_stage(theta,endpoint,scaled_event=False)[0]))
        for left,right in zip(points[:16],points[16:]):
            violation=nll_gradient((left+right)/2,endpoint)[0]-.5*(nll_gradient(left,endpoint)[0]+nll_gradient(right,endpoint)[0])
            jensen=max(jensen,violation)
        if minimum < -1e-7 or jensen > 1e-9 or gradient_error > 2e-7:
            raise AssertionError('Analytic gradient or likelihood convexity check failed.')
        rows.append(dict(endpoint=endpoint,points=32,minimum_hessian_eigenvalue=minimum,
                         two_steps_max_hessian_difference=hessian_error,
                         analytic_vs_centered_gradient_error=gradient_error,
                         midpoint_pairs=16,maximum_midpoint_convexity_violation=jensen,
                         scaled_vs_direct_integral_error=independent_integral_error))
    return rows


def counterexamples():
    values=[]
    for u,w in ((1.,1.),(1.1,.9),(.9,1.1)):
        time=100.
        lp=np.logaddexp(log_ndtr((-u-w*time)/sqrt(time)),
                       -2*u*w+log_ndtr((-u+w*time)/sqrt(time)))
        values.append(float(-lp))
    # F_infinite=e^(-2uw); the relative omitted tail at T=100 is at most
    # Phi(-8.89) < phi(8.89)/8.89 for all three displayed points.
    tail=exp(-8.89**2/2)/(sqrt(2*pi)*8.89)
    return dict(binary_hit_only=dict(horizon=100.,center=[1.,1.],
                endpoints=[[1.1,.9],[.9,1.1]],negative_log_hit=values,
                midpoint_convexity_violation=values[0]-.5*(values[1]+values[2]),
                exact_nll_minus_2uw_upper_bound=-log1p(-tail)),
                nonlinear_drift=dict(initial_margin=.8,time=1.,drift='-theta**2',
                exact_nll_second_derivative_at_zero=-1.6),
                unknown_volatility=dict(initial_margin=1.,time=1.,sigma=2.,
                exact_nll_second_derivative=-.0625))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=Path(__file__).with_name('checks.json'))
    args=parser.parse_args()
    result=dict(model='continuous absorption; two deterministic drift stages; known noise',
                stage_times=[.35,.8],stage_noise=[.8,1.1],
                seed=202612013,constant_limit=constant_limit(),
                mass_conservation=conservation(),convexity=convexity_and_derivatives(),
                counterexamples=counterexamples())
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(output=str(args.output),
                          maximum_mass_defect=max(r['mass_defect'] for r in result['mass_conservation']),
                          convexity=result['convexity']),indent=2))
