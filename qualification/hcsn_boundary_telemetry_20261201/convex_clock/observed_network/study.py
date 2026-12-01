"""Exact recurrent price-network drift fitting when every state is observed.

All 52 synaptic coefficients are fitted. Noise, reset, refractory time and native
price functions are fixed. Inputs are held between known communication times.
This information regime does not cover ordinary terminal-label supervision.
"""
import argparse
import hashlib
import json
import platform
import sys
from math import exp, expm1, log, pi, sqrt
from pathlib import Path
from time import perf_counter

import numpy as np
import scipy
from scipy.optimize import minimize
from threadpoolctl import threadpool_limits

N = 4
P = 1+3*N
DT = .12
SIGMA = .55
RESET = .6
REFRACTORY = .025
RIDGE = .001
SEEDS = (62003, 62017, 62039)


def digest(a):
    return hashlib.sha256(np.asarray(a, dtype='<f8').tobytes()).hexdigest()


def teacher():
    rng = np.random.default_rng(62000)
    theta = np.zeros((N,P))
    theta[:,0] = -.10
    theta[:,1:1+N] = rng.uniform(-.10,.10,(N,N)) + .55*np.eye(N)
    theta[:,1+N:1+2*N] = rng.uniform(-.12,.12,(N,N)) - .65*np.eye(N)
    theta[:,1+2*N:] = rng.uniform(-.12,.12,(N,N)) - .40*np.eye(N)
    return theta


def hit_time(rng, x, drift):
    if drift > 0 and rng.random() >= exp(-2*x*drift/(SIGMA*SIGMA)):
        return np.inf
    # Rationalized Michael--Schucany--Haas inverse-Gaussian draw. Work with
    # physical x and |mu| rather than subtracting two divergent means near mu=0.
    speed = abs(drift)
    square = (SIGMA*rng.normal())**2
    denominator = 2*x*speed+square+sqrt(square)*sqrt(square+4*x*speed)
    if denominator == 0:
        return np.inf
    candidate = 2*x*x/denominator
    if speed == 0 or rng.random() <= x/(x+speed*candidate):
        return candidate
    return x*x/(speed*speed*candidate)


def alive_endpoint(rng, time, x, drift):
    variance = SIGMA*SIGMA*time
    for attempt in range(100000):
        y = rng.normal(x+drift*time, sqrt(variance))
        if y > 0 and rng.random() < -expm1(-2*x*y/variance):
            return float(y), attempt+1
    raise ArithmeticError('Exact survivor endpoint rejection budget exceeded')


def simulate(seed, trajectories, theta, prices, base_loss):
    rng = np.random.default_rng(seed)
    keys, active_times, increments, segments = [], [], [], []
    maximum_rejections = events = 0
    feature_seconds = 0.
    start = perf_counter()
    for _ in range(trajectories):
        states = rng.uniform(.15,1.,N)
        refractory = np.zeros(N)
        for _ in range(64):
            previous = states.copy()
            before = perf_counter()
            equity, loss = prices(states)
            key = np.r_[1.,rng.uniform(-1,1,N),equity/(1+equity),loss/base_loss]
            feature_seconds += perf_counter()-before
            if not np.all(np.isfinite(key)):
                raise ArithmeticError('Nonfinite native price feature')
            index = len(keys)
            keys.append(key)
            active = np.zeros(N)
            delta = np.zeros(N)
            drifts = theta@key
            for cell in range(N):
                remaining = DT
                count = 0
                while remaining > 1e-15:
                    if refractory[cell] > 0:
                        inactive = min(remaining,refractory[cell])
                        remaining -= inactive
                        refractory[cell] -= inactive
                        if remaining <= 1e-15:
                            break
                    x = states[cell]
                    tau = hit_time(rng,x,drifts[cell])
                    if tau < remaining:
                        if tau <= 0:
                            raise ArithmeticError('Positive hitting time underflow')
                        segments.append((index,cell,x,0.,tau,1))
                        active[cell] += tau
                        delta[cell] -= x
                        remaining -= tau
                        states[cell] = RESET
                        refractory[cell] = REFRACTORY
                        count += 1
                    else:
                        y, attempts = alive_endpoint(rng,remaining,x,drifts[cell])
                        maximum_rejections = max(maximum_rejections,attempts)
                        segments.append((index,cell,x,y,remaining,0))
                        active[cell] += remaining
                        delta[cell] += y-x
                        states[cell] = y
                        remaining = 0.
                if abs(delta[cell]-(states[cell]-previous[cell]-RESET*count)) > 2e-14:
                    raise AssertionError('Reset-compensated sufficient statistic differs')
                events += count
            active_times.append(active)
            increments.append(delta)
    z,h,change = map(np.asarray,(keys,active_times,increments))
    seg = np.asarray(segments)
    return dict(z=z,h=h,change=change,segments=seg,events=events,
                elapsed_seconds=perf_counter()-start,feature_seconds=feature_seconds,
                max_endpoint_rejection_attempts=maximum_rejections,
                inactive_fraction=float(1-h.sum()/(len(z)*N*DT)),
                hashes={name:digest(value) for name,value in zip(('keys','active','increments','segments'),(z,h,change,seg))})


def full_nll(theta, data):
    seg = data['segments']
    index,cell = seg[:,0].astype(int),seg[:,1].astype(int)
    x,y,h,event = seg[:,2:].T
    drift = np.einsum('ij,ij->i',data['z'][index],theta[cell])
    variance = SIGMA*SIGMA*h
    log_density = -.5*np.log(2*pi*variance) - (y-x-drift*h)**2/(2*variance)
    hit = event == 1
    log_density[hit] += np.log(x[hit]/h[hit])
    log_density[~hit] += np.log(-np.expm1(-2*x[~hit]*y[~hit]/variance[~hit]))
    return float(-log_density.sum()/(len(data['z'])*N))


def sufficient(data):
    z,h,delta = (data[k] for k in ('z','h','change'))
    count = len(z)*N
    gram = np.einsum('ni,nj,nc->cij',z,z,h)/(SIGMA*SIGMA*count)
    rhs = np.einsum('ni,nc->ci',z,delta)/(SIGMA*SIGMA*count)
    return gram+RIDGE*np.eye(P)[None,:,:],rhs


def quadratic(theta, gram, rhs):
    gradient = np.einsum('cij,cj->ci',gram,theta)-rhs
    value = .5*np.einsum('ci,cij,cj',theta,gram,theta)-np.sum(theta*rhs)
    return float(value),gradient


def run(seed, prices, base_loss):
    truth = teacher()
    train = simulate(seed,24,truth,prices,base_loss)
    held = simulate(seed+100000,12,truth,prices,base_loss)
    before = perf_counter()
    gram,rhs = sufficient(train)
    stats_seconds = perf_counter()-before
    before = perf_counter()
    fitted = np.linalg.solve(gram,rhs[...,None])[...,0]
    solve_seconds = perf_counter()-before
    value,gradient = quadratic(fitted,gram,rhs)
    start = np.zeros((N,P))
    before = perf_counter()
    numerical = minimize(lambda flat:(quadratic(flat.reshape(N,P),gram,rhs)[0],
                                      quadratic(flat.reshape(N,P),gram,rhs)[1].ravel()),
                         start.ravel(),method='L-BFGS-B',jac=True,
                         options=dict(ftol=1e-15,gtol=1e-10,maxiter=2000,maxls=40))
    numerical_seconds = perf_counter()-before
    other = numerical.x.reshape(N,P)
    numerical_value,numerical_gradient = quadratic(other,gram,rhs)
    # Independently use all event/survivor factors, including their prefactors.
    rng = np.random.default_rng(seed+200000)
    discrepancy = 0.
    for probe in (start,truth,fitted,other,truth+rng.normal(0,.2,truth.shape)):
        exact = full_nll(probe,train)+RIDGE*.5*np.sum(probe*probe)
        base = full_nll(start,train)
        discrepancy = max(discrepancy,abs(exact-base-quadratic(probe,gram,rhs)[0]))
    prediction_difference = float(np.max(abs(held['z']@(other-fitted).T)))
    quality = dict(direct_gradient_max=float(abs(gradient).max()),
                   numerical_gradient_max=float(abs(numerical_gradient).max()),
                   objective_difference=abs(value-numerical_value),
                   held_drift_difference=prediction_difference,
                   full_likelihood_difference_error=discrepancy)
    passed = (quality['direct_gradient_max']<1e-10 and quality['numerical_gradient_max']<1e-7
              and quality['objective_difference']<1e-9 and prediction_difference<1e-4
              and discrepancy<1e-11)
    return dict(seed=seed,quality_pass=bool(passed),quality=quality,
                model_parameters=P*N,train_intervals=len(train['z']),held_intervals=len(held['z']),
                train_events=train['events'],held_events=held['events'],
                train_segments=len(train['segments']),held_segments=len(held['segments']),
                teacher=truth.tolist(),fitted=fitted.tolist(),gram=gram.tolist(),rhs=rhs.tolist(),
                gram_min_eigenvalue=float(np.linalg.eigvalsh(gram).min()),
                train_hashes=train['hashes'],held_hashes=held['hashes'],
                train_inactive_fraction=train['inactive_fraction'],held_inactive_fraction=held['inactive_fraction'],
                max_endpoint_rejection_attempts=max(train['max_endpoint_rejection_attempts'],held['max_endpoint_rejection_attempts']),
                train_nll={name:full_nll(model,train) for name,model in [('teacher',truth),('direct',fitted),('zero',start)]},
                held_nll={name:full_nll(model,held) for name,model in [('teacher',truth),('direct',fitted),('zero',start)]},
                held_drift_rmse=float(np.sqrt(np.mean((held['z']@(fitted-truth).T)**2))),
                coefficient_rmse=float(np.sqrt(np.mean((fitted-truth)**2))),
                numerical_solver=dict(success=bool(numerical.success),message=str(numerical.message),
                                      iterations=int(numerical.nit),evaluations=int(numerical.nfev)),
                timing=dict(training_trace_generation=train['elapsed_seconds'],held_trace_generation=held['elapsed_seconds'],
                            native_training_feature_seconds=train['feature_seconds'],
                            sufficient_statistics=stats_seconds,direct_solve=solve_seconds,
                            numerical_solve=numerical_seconds))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,default=Path(__file__).with_name('results.json'))
    args = parser.parse_args()
    native = Path(__file__).resolve().parents[3]/'hcsn_stopped_voltage_20261201'/'deep-native-direct'
    sys.path.insert(0,str(native))
    from native_graph import prices, BASE_LOSS
    with threadpool_limits(limits=1):
        rows = []
        for seed in SEEDS:
            result = run(seed,prices,BASE_LOSS)
            rows.append(result)
            print(json.dumps({k:result[k] for k in ('seed','quality_pass','quality','train_events','held_nll','timing')}),flush=True)
    report = dict(scope='all recurrent drift couplings, with fully observed states and exact events; frozen physics and sample-held prices',
                  environment=dict(python=platform.python_version(),numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform()),
                  source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  native_source_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (native/'native_graph.py',native/'native_contract.py')},
                  constants=dict(cells=N,features=P,communication_interval=DT,sigma=SIGMA,reset=RESET,refractory=REFRACTORY,ridge=RIDGE),runs=rows)
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
