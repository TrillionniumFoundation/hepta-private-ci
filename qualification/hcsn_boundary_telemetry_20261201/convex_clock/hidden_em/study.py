"""Latent two-phase first passage: positive quadrature EM and observed score.

Training receives only (known initial distance, external input, event type,
observed time). The hidden intermediate state is local to the simulator.
Every M step is a ridge solve; the E step and observed objective remain numerical.
"""
import argparse
from functools import lru_cache
import hashlib
import json
from math import exp, expm1, inf, isfinite, log, pi, sqrt
from pathlib import Path
import platform
import sys
from time import perf_counter

STARTED = perf_counter()
import numpy as np
import scipy
from scipy.integrate import quad, quad_vec
from scipy.optimize import minimize
from scipy.special import log_ndtr
from threadpoolctl import threadpool_limits

IMPORT_SECONDS = perf_counter() - STARTED
H1, H2, SIGMA1, SIGMA2 = .35, 1., .7, .6
RIDGE = .001
SEEDS = (63001, 63017, 63029)
NTRAIN, NHELD, MAX_EM = 48, 64, 80
BUDGET_SECONDS = 180.
TEACHER = np.array([-.25, .35, -.30, .20, .55, -.65])
UPPER = np.triu_indices(4)
LOG2PI = log(2*pi)


def digest(a):
    return hashlib.sha256(np.asarray(a, dtype='<f8').tobytes()).hexdigest()


def log_hit(t, u, mu, sigma):
    if t <= 0 or u <= 0:
        return -inf
    return log(u) - log(sigma) - .5*(LOG2PI+3*log(t)) - (u+mu*t)**2/(2*sigma*sigma*t)


def log_kernel(y, t, u, mu, sigma):
    if y <= 0:
        return -inf
    var = sigma*sigma*t
    # Positive reflected kernel; never subtract two Gaussian densities.
    return -.5*(LOG2PI+log(var)) - (y-u-mu*t)**2/(2*var) + log(-expm1(-2*u*y/var))


def survival_parts(u, mu, t, sigma):
    root = sigma*sqrt(t)
    a, b = (u+mu*t)/root, (-u+mu*t)/root
    q = float(log_ndtr(a))
    h = -2*u*mu/(sigma*sigma) + float(log_ndtr(b))
    gap = h-q
    if gap >= 0:
        raise ArithmeticError('Survival log-difference lost its positive sign')
    return q+log(-expm1(gap)), h


def hit_time(rng, x, mu, sigma):
    if mu > 0 and rng.random() >= exp(-2*x*mu/(sigma*sigma)):
        return inf
    # Rationalized inverse-Gaussian draw, including the exact zero-drift limit.
    speed = abs(mu)
    square = (sigma*rng.normal())**2
    denominator = 2*x*speed+square+sqrt(square)*sqrt(square+4*x*speed)
    if denominator == 0:
        return inf
    candidate = 2*x*x/denominator
    if speed == 0 or rng.random() <= x/(x+speed*candidate):
        return candidate
    return x*x/(speed*speed*candidate)


def alive_endpoint(rng, x, mu, sigma, time):
    var = sigma*sigma*time
    for attempt in range(100000):
        y = rng.normal(x+mu*time, sqrt(var))
        if y > 0 and rng.random() < -expm1(-2*x*y/var):
            return float(y), attempt+1
    raise ArithmeticError('Exact survivor endpoint rejection budget exceeded')


def native_features(y, s, prices, base_loss):
    a, loss = prices(y)
    z = np.array([1., s, float(a)/(1+float(a)), float(loss)/base_loss])
    if not np.isfinite(z).all():
        raise ArithmeticError('Nonfinite native-price key')
    return z


def simulate(seed, n, prices, base_loss):
    rng = np.random.default_rng(seed)
    rows = []
    maximum_rejections = 0
    before = perf_counter()
    for _ in range(n):
        u, s = rng.uniform(.3,.9), rng.uniform(-1,1)
        mu1 = TEACHER[:2] @ np.array([1.,s])
        t1 = hit_time(rng,u,mu1,SIGMA1)
        if t1 <= H1:
            rows.append((u,s,0.,t1))
            continue
        y, attempts = alive_endpoint(rng,u,mu1,SIGMA1,H1)
        maximum_rejections = max(maximum_rejections,attempts)
        mu2 = TEACHER[2:] @ native_features(y,s,prices,base_loss)
        t2 = hit_time(rng,y,mu2,SIGMA2)
        rows.append((u,s,1. if t2 <= H2 else 2., min(t2,H2)))
    observations = np.asarray(rows)
    assert observations.shape == (n,4) and np.isfinite(observations).all()
    assert np.all(observations[:,3] > 0)
    # No y, final endpoint, hidden RNG draw, or latent-feature array is returned.
    return observations, dict(seconds=perf_counter()-before,
                             max_survivor_rejections=maximum_rejections,
                             data_sha256=digest(observations),
                             observed_kind_counts=np.bincount(observations[:,2].astype(int),minlength=3).tolist())


class Evaluator:
    def __init__(self, observations, prices, base_loss, strict=False):
        self.data = np.array(observations,copy=True)
        assert self.data.ndim == 2 and self.data.shape[1] == 4
        self.prices, self.base_loss, self.strict = prices, base_loss, strict
        self.calls = self.quad_calls = self.integrand_evaluations = self.refinements = 0
        self.max_normalized_quad_error = 0.
        self.price_seconds = 0.
        self.last_theta = self.last_result = None

        @lru_cache(maxsize=100000)
        def cached(y):
            start = perf_counter()
            a, loss = prices(y)
            value = (float(a)/(1+float(a)),float(loss)/base_loss)
            self.price_seconds += perf_counter()-start
            if not all(isfinite(v) for v in value):
                raise ArithmeticError('Nonfinite quadrature native-price feature')
            return value
        self.cached_prices = cached

    def integral(self, row, theta):
        u,s,kind,t = row
        mu1 = theta[:2] @ np.array([1.,s])
        beta = theta[2:]
        var2 = SIGMA2*SIGMA2

        def integrand(y):
            lk = log_kernel(y,H1,u,mu1,SIGMA1)
            if lk < -800:
                return np.zeros(16)
            a, loss = self.cached_prices(float(y))
            z = np.array([1.,s,a,loss])
            mu2 = beta @ z
            if kind == 1:
                weight = exp(lk+log_hit(t,y,mu2,SIGMA2))
                numerator = -y*weight/var2
            else:
                ls, lh = survival_parts(y,mu2,H2,SIGMA2)
                weight = exp(lk+ls)
                # E[Delta|y,censor] S / sigma^2, using OLD beta.
                # d_mu S = 2*y/sigma^2 * exp(lh); no nested endpoint integral.
                numerator = (mu2*H2*weight + 2*y*exp(lk+lh))/var2
            out = np.empty(16)
            out[0],out[1] = weight,y*weight
            out[2:6] = z*numerator
            out[6:] = (t/var2)*weight*np.outer(z,z)[UPPER]
            return out

        tight = self.strict
        while True:
            value,error,info = quad_vec(integrand,0.,np.inf,epsabs=1e-13 if tight else 1e-11,
                                        epsrel=5e-11 if tight else 2e-9,norm='max',
                                        limit=256 if tight else 128,full_output=True)
            self.quad_calls += 1
            self.integrand_evaluations += int(info.neval)
            if not info.success or value[0] <= 0 or not np.isfinite(value).all():
                raise ArithmeticError('Positive quadrature failed: '+str(info.message))
            normalized_error = float(error/value[0])
            if normalized_error <= 1e-7 or tight:
                break
            tight = True
            self.refinements += 1
        if normalized_error > 1e-7:
            raise ArithmeticError('Posterior quadrature error budget exceeded')
        self.max_normalized_quad_error = max(self.max_normalized_quad_error,normalized_error)
        moments = value/value[0]
        gram = np.zeros((4,4))
        gram[UPPER] = moments[6:]
        gram[(UPPER[1],UPPER[0])] = moments[6:]
        return log(value[0]),moments[1],gram,moments[2:6]

    def evaluate(self, theta):
        theta = np.asarray(theta)
        if self.last_theta is not None and np.array_equal(theta,self.last_theta):
            return self.last_result
        self.calls += 1
        gram = np.zeros((6,6))
        rhs = np.zeros(6)
        nll = 0.
        for row in self.data:
            u,s,kind,t = row
            z1 = np.array([1.,s])
            if kind == 0:
                lp = log_hit(t,u,theta[:2]@z1,SIGMA1)
                gram[:2,:2] += t*np.outer(z1,z1)/(SIGMA1*SIGMA1)
                rhs[:2] -= u*z1/(SIGMA1*SIGMA1)
            else:
                lp,ey,g2,b2 = self.integral(row,theta)
                gram[:2,:2] += H1*np.outer(z1,z1)/(SIGMA1*SIGMA1)
                rhs[:2] += z1*(ey-u)/(SIGMA1*SIGMA1)
                gram[2:,2:] += g2
                rhs[2:] += b2
            nll -= lp
        n = len(self.data)
        nll /= n
        gram = gram/n + RIDGE*np.eye(6)
        rhs /= n
        result = dict(nll=float(nll),objective=float(nll+.5*RIDGE*(theta@theta)),
                      gram=gram,rhs=rhs,gradient=gram@theta-rhs)
        if not isfinite(result['objective']) or not np.isfinite(result['gradient']).all():
            raise ArithmeticError('Nonfinite observed objective/score')
        self.last_theta,self.last_result = theta.copy(),result
        return result

    def diagnostics(self):
        cache = self.cached_prices.cache_info()
        return dict(objective_calls=self.calls,quad_calls=self.quad_calls,
                    integrand_evaluations=self.integrand_evaluations,quad_refinements=self.refinements,
                    max_normalized_quad_error=self.max_normalized_quad_error,
                    native_price_seconds=self.price_seconds,price_cache_hits=cache.hits,
                    price_cache_misses=cache.misses)


def record(iteration, theta, result, seconds):
    return dict(iteration=iteration,weights=theta.tolist(),nll=result['nll'],
                objective=result['objective'],score_max=float(abs(result['gradient']).max()),
                elapsed_seconds=seconds)


def em(observations,prices,base_loss):
    before = perf_counter()
    evaluator = Evaluator(observations,prices,base_loss)
    theta = np.zeros(6)
    state = evaluator.evaluate(theta)
    trace = [record(0,theta,state,perf_counter()-before)]
    status = 'iteration_limit'
    for iteration in range(1,MAX_EM+1):
        if abs(state['gradient']).max() <= 1e-6:
            status = 'score_converged'
            break
        if perf_counter()-before > BUDGET_SECONDS:
            status = 'time_budget'
            break
        old,old_state = theta,state
        solve_start = perf_counter()
        theta = np.linalg.solve(old_state['gram'],old_state['rhs'])
        solve_seconds = perf_counter()-solve_start
        residual = float(abs(old_state['gram']@theta-old_state['rhs']).max())
        change = theta-old
        q_improvement = float(.5*change@old_state['gram']@change)
        state = evaluator.evaluate(theta)
        observed_drop = old_state['objective']-state['objective']
        margin = observed_drop-q_improvement
        entry = record(iteration,theta,state,perf_counter()-before)
        entry.update(m_step_linear_residual=residual,m_step_seconds=solve_seconds,
                     observed_drop=observed_drop,guaranteed_q_improvement=q_improvement,
                     descent_bound_margin=margin)
        trace.append(entry)
        if observed_drop < -5e-8 or margin < -5e-8:
            status = 'numerical_monotonicity_failure'
            break
    if abs(state['gradient']).max() <= 1e-6:
        status = 'score_converged'
    return theta,dict(status=status,seconds=perf_counter()-before,trace=trace,
                      final_score_max=float(abs(state['gradient']).max()),
                      final_objective=state['objective'],diagnostics=evaluator.diagnostics())


class BudgetExceeded(Exception):
    pass


def direct(observations,prices,base_loss):
    before = perf_counter()
    evaluator = Evaluator(observations,prices,base_loss)
    initial = np.zeros(6)
    state = evaluator.evaluate(initial)
    trace = [record(0,initial,state,perf_counter()-before)]
    accepted = initial.copy()

    def objective(theta):
        if perf_counter()-before > BUDGET_SECONDS:
            raise BudgetExceeded()
        r = evaluator.evaluate(theta)
        return r['objective'],r['gradient']

    def callback(theta):
        nonlocal accepted
        accepted = theta.copy()
        r = evaluator.evaluate(theta)
        trace.append(record(len(trace),theta,r,perf_counter()-before))

    try:
        fitted = minimize(objective,initial,method='L-BFGS-B',jac=True,callback=callback,
                          options=dict(ftol=1e-12,gtol=1e-6,maxiter=200,maxfun=400,maxls=30))
        theta = fitted.x
        solver = dict(success=bool(fitted.success),message=str(fitted.message),
                      iterations=int(fitted.nit),evaluations=int(fitted.nfev))
        status = 'solver_stopped'
    except BudgetExceeded:
        theta = accepted
        solver = dict(success=False,message='180 second budget exceeded',iterations=len(trace)-1)
        status = 'time_budget'
    r = evaluator.evaluate(theta)
    if abs(r['gradient']).max() <= 1e-6:
        status = 'score_converged'
    return theta,dict(status=status,seconds=perf_counter()-before,trace=trace,solver=solver,
                      final_score_max=float(abs(r['gradient']).max()),
                      final_objective=r['objective'],diagnostics=evaluator.diagnostics())


def preflight(prices,base_loss):
    before = perf_counter()
    theta = TEACHER*.6
    mass_errors=[]
    for u,s in ((.35,-.4),(.7,.6)):
        mu = theta[:2]@np.array([1.,s])
        first = quad(lambda t:exp(log_hit(t,u,mu,SIGMA1)),0,H1,epsabs=1e-11,epsrel=1e-10)[0]
        alive = quad(lambda y:exp(log_kernel(y,H1,u,mu,SIGMA1)),0,inf,epsabs=1e-11,epsrel=1e-10)[0]
        mass_errors.append(abs(first+alive-1))
    for u in (.15,.65,1.1):
        mu = theta[2:]@native_features(u,.2,prices,base_loss)
        hit = quad(lambda t:exp(log_hit(t,u,mu,SIGMA2)),0,H2,epsabs=1e-11,epsrel=1e-10)[0]
        mass_errors.append(abs(hit+exp(survival_parts(u,mu,H2,SIGMA2)[0])-1))
    observations=np.array([[.6,.2,0.,.17],[.5,-.3,1.,.35],[.4,.6,2.,H2]])
    evaluator=Evaluator(observations,prices,base_loss)
    result=evaluator.evaluate(theta)
    finite=[]
    for j in range(6):
        step=np.zeros(6);step[j]=2e-5
        finite.append((evaluator.evaluate(theta+step)['objective']-evaluator.evaluate(theta-step)['objective'])/4e-5)
    fd_error=float(abs(np.array(finite)-result['gradient']).max())
    tighter=Evaluator(observations,prices,base_loss,strict=True).evaluate(theta)
    precision_error=abs(tighter['objective']-result['objective'])
    mstep=np.linalg.solve(result['gram'],result['rhs'])
    after=evaluator.evaluate(mstep)
    delta=mstep-theta
    descent_margin=result['objective']-after['objective']-.5*delta@result['gram']@delta
    assert max(mass_errors)<1e-8 and fd_error<2e-7 and precision_error<1e-8 and descent_margin>=-5e-8
    return dict(seconds=perf_counter()-before,mass_error=max(mass_errors),score_finite_difference_error=fd_error,
                strict_quadrature_objective_error=precision_error,em_descent_bound_margin=float(descent_margin),
                diagnostics=evaluator.diagnostics())


def run(seed,prices,base_loss):
    train,train_info=simulate(seed,NTRAIN,prices,base_loss)
    held,held_info=simulate(seed+100000,NHELD,prices,base_loss)
    # Alternate method order across seeds; each evaluator/cache starts empty.
    fits={};weights={}
    order=('em','direct') if SEEDS.index(seed)%2==0 else ('direct','em')
    for method in order:
        weights[method],fits[method]=(em if method=='em' else direct)(train,prices,base_loss)
        print(json.dumps(dict(seed=seed,method=method,status=fits[method]['status'],
                              seconds=fits[method]['seconds'],score=fits[method]['final_score_max'])),flush=True)
    held_start=perf_counter()
    held_eval=Evaluator(held,prices,base_loss)
    held_nll={name:held_eval.evaluate(value)['nll'] for name,value in [('zero',np.zeros(6)),('teacher',TEACHER),*weights.items()]}
    objective_gap=abs(fits['em']['final_objective']-fits['direct']['final_objective'])
    held_gap=abs(held_nll['em']-held_nll['direct'])
    em_monotone=all(e.get('observed_drop',0)>=-5e-8 and e.get('descent_bound_margin',0)>=-5e-8 for e in fits['em']['trace'])
    passed=(all(f['final_score_max']<=1e-5 for f in fits.values()) and objective_gap<=1e-6 and held_gap<=1e-5 and em_monotone)
    return dict(seed=seed,quality_pass=bool(passed),objective_gap=objective_gap,held_nll_gap=held_gap,
                em_monotone=em_monotone,held_nll=held_nll,held_evaluation_seconds=perf_counter()-held_start,
                run_order=order,train_observations=train.tolist(),held_observations=held.tolist(),
                observation_columns=['u','s','kind_0_first_event_1_second_event_2_censor','time'],
                train_metadata=train_info,held_metadata=held_info,fits=fits,
                weights={k:v.tolist() for k,v in weights.items()},teacher=TEACHER.tolist(),
                direct_over_em_seconds=fits['direct']['seconds']/fits['em']['seconds'])


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=Path(__file__).with_name('results.json'))
    parser.add_argument('--preflight-only',action='store_true')
    args=parser.parse_args()
    native=Path(__file__).resolve().parents[3]/'hcsn_stopped_voltage_20261201'/'deep-native-direct'
    sys.path.insert(0,str(native))
    from native_graph import prices,BASE_LOSS
    with threadpool_limits(limits=1):
        checked=preflight(prices,BASE_LOSS)
        print(json.dumps(dict(preflight=checked)),flush=True)
        report=dict(schema='hcsn-hidden-two-phase-em-v1',source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    native_source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (native/'native_graph.py',native/'native_contract.py')},
                    environment=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform()),
                    constants=dict(h1=H1,h2=H2,sigma1=SIGMA1,sigma2=SIGMA2,ridge=RIDGE,ntrain=NTRAIN,nheld=NHELD,max_em=MAX_EM,
                                   method_seconds_budget=BUDGET_SECONDS,seeds=SEEDS),
                    observed_training_only=True,latent_y_not_returned_by_simulator=True,import_seconds=IMPORT_SECONDS,preflight=checked,runs=[])
        if not args.preflight_only:
            for seed in SEEDS:
                row=run(seed,prices,BASE_LOSS)
                report['runs'].append(row)
                report['elapsed_seconds']=perf_counter()-STARTED
                args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
                print(json.dumps({k:row[k] for k in ('seed','quality_pass','objective_gap','held_nll_gap','em_monotone','held_nll')}),flush=True)
        report['elapsed_seconds']=perf_counter()-STARTED
        args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
