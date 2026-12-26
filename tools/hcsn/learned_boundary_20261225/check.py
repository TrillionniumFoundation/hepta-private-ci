"""Independent scalar, history, identification and descent checks."""
import argparse
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import sys
from time import perf_counter
import mpmath as mp
import numpy as np
import scipy
from scipy.special import ndtr, expit
from boundary import (Observation, LearnedBoundaryWrite, probability_terms,
                      invert_log_survival, FIXED_SOURCE_SHA256)
from first_passage import kernel

mp.mp.dps = 90
PHI = lambda z: mp.exp(-z*z/2) / mp.sqrt(2*mp.pi)
CDF = lambda z: mp.erfc(-z/mp.sqrt(2)) / 2


def reference(x, nu, sigma, window):
    x, nu, sigma, window = map(mp.mpf, (x, nu, sigma, window))
    def p(distance, drift):
        z = distance / sigma / mp.sqrt(window)
        u = drift / sigma * mp.sqrt(window)
        return CDF(-z-u) + mp.exp(-2*z*u) * CDF(u-z)
    return p(x, nu), mp.diff(lambda xx: p(xx, nu), x), mp.diff(lambda nn: p(x, nn), nu)


def fixture(seed=2026122540, n=48, steps=4, dim=4, boundary_dim=3):
    rng = np.random.default_rng(seed)
    x = rng.uniform(-.35, .35, (n, steps, dim))
    a = np.concatenate((np.ones((n, steps, 1)),
                        rng.uniform(-.5, .5, (n, steps, boundary_dim-1))), axis=-1)
    sigma = rng.uniform(.8, 1.2, (n, steps))
    window = rng.choice([.5, 1., 2.], (n, steps))
    symbols = (2*rng.integers(0, 2, (n, steps+1))-1).astype(float)
    w = np.array([.6, -.5, .4, .3])[:dim]
    eta = np.array([-.1, .8, -.6])[:boundary_dim]
    distance = .15 + np.logaddexp(0, a@eta)
    probability = probability_terms(distance, x@w, sigma, window)["hit"]
    labels = symbols[:, 0].copy()
    for j in range(steps):
        labels = np.where(rng.random(n) < probability[:, j], symbols[:, j+1], labels)
    return Observation(x, a, sigma, window, symbols, labels)


def finite_difference(model, theta):
    step = 5e-5
    grad = []
    for j in range(len(theta)):
        e = np.zeros_like(theta)
        e[j] = step
        grad.append((-model.objective(theta+2*e)+8*model.objective(theta+e)
                     -8*model.objective(theta-e)+model.objective(theta-2*e))/(12*step))
    return np.asarray(grad)


def enumeration(model, theta):
    w, eta, distance, nu, chain = model.state(theta)
    z = distance/model.sigma/np.sqrt(model.window)
    u = nu/model.sigma*np.sqrt(model.window)
    reflected = np.exp(-2*z*u)*ndtr(u-z)
    p = ndtr(-z-u) + reflected
    q = 1-p
    px = -2*np.exp(-.5*(z+u)**2)/np.sqrt(2*np.pi)/model.sigma/np.sqrt(model.window) \
         - 2*nu/model.sigma**2*reflected
    pn = -2*distance/model.sigma**2*reflected
    evidence = np.zeros(model.n)
    derivative = np.zeros((model.n, len(theta)))
    count = 0
    for row in range(model.n):
        for bits in itertools.product((0, 1), repeat=model.steps):
            last = model.symbols[row, 0]
            for j, bit in enumerate(bits):
                if bit:
                    last = model.symbols[row, j+1]
            if last != model.y[row]:
                continue
            count += 1
            terms = [p[row, j] if bit else q[row, j] for j, bit in enumerate(bits)]
            evidence[row] += np.prod(terms)
            for j, bit in enumerate(bits):
                dp = np.concatenate((pn[row, j]*model.X[row, j],
                                     px[row, j]*chain[row, j]*model.A[row, j]))
                derivative[row] += (1 if bit else -1)*dp*np.prod(terms[:j]+terms[j+1:])
    gradient = -(derivative/evidence[:, None]).mean(0)
    gradient[:model.dim] += model.lam_w*w
    gradient[model.dim:] += model.lam_eta*eta
    return evidence, gradient, count


def identification_checks():
    rows = []
    for window in [.5, 1., 2.]:
        v = probability_terms(1., 0., 1., window)
        rows.append([float(v["d_hit_distance"]), float(v["d_hit_drift"])])
    repeated = np.array([rows[1], rows[1]])
    varied = np.array([rows[0], rows[2]])
    repeated_s = np.linalg.svd(repeated, compute_uv=False)
    varied_s = np.linalg.svd(varied, compute_uv=False)
    assert repeated_s[-1] < 1e-14 and varied_s[-1] > .01
    ratios = [r[1]/r[0] for r in rows]
    assert np.all(np.diff(ratios) > 0)
    scaled = [float(probability_terms(.7*c, .3*c, 1.1*c, 1.4)["hit"])
              for c in [.25, .5, 1., 2., 4.]]
    assert max(scaled)-min(scaled) < 2e-15
    return dict(same_window_singular_values=repeated_s.tolist(),
                two_window_singular_values=varied_s.tolist(),
                drift_to_distance_score_ratios=ratios,
                scaling_invariance_max_difference=max(scaled)-min(scaled))


def run():
    started = perf_counter()
    errors = dict(probability_scaled=0., distance_derivative_relative=0.,
                  drift_derivative_relative=0., prior_kernel_difference=0.)
    count = 0
    for z, u in itertools.product([1e-8, 1e-4, .01, .05, .2, .5, 2., 6., 12.],
                                   [-8., -2., -1e-10, 0., 1e-10, 2., 8.]):
        v = probability_terms(z, u, 1., 1.)
        p, px, pn = reference(z, u, 1., 1.)
        errors["probability_scaled"] = max(errors["probability_scaled"],
            float(abs(mp.mpf(float(v["hit"]))-p)/max(mp.mpf("1e-100"), abs(p))))
        errors["distance_derivative_relative"] = max(errors["distance_derivative_relative"],
            float(abs(mp.mpf(float(v["d_hit_distance"]))-px)/abs(px)))
        errors["drift_derivative_relative"] = max(errors["drift_derivative_relative"],
            float(abs(mp.mpf(float(v["d_hit_drift"]))-pn)/abs(pn)))
        old = kernel(z, u, 1., 1.)
        errors["prior_kernel_difference"] = max(errors["prior_kernel_difference"],
            float(max(abs(v["hit"]-old["hit"]), abs(v["survival"]-old["survival"]))))
        count += 1
    assert max(errors.values()) < 2e-11, errors
    dimensional = 0.
    for sigma, window in [(0.03, .2), (.7, 1.3), (12., 30.)]:
        for z, u in [(.2, -2.), (.5, 0.), (2., 2.)]:
            x, nu = z*sigma*np.sqrt(window), u*sigma/np.sqrt(window)
            v = probability_terms(x, nu, sigma, window)
            _, px, pn = reference(x, nu, sigma, window)
            dimensional = max(dimensional,
                float(abs(mp.mpf(float(v["d_hit_distance"]))-px)/abs(px)),
                float(abs(mp.mpf(float(v["d_hit_drift"]))-pn)/abs(pn)))
    assert dimensional < 2e-11
    inverse = []
    for x, nu in itertools.product([1e-5, .02, .2, 1., 4., 8.], [-2., 0., 2.]):
        v = probability_terms(x, nu, 1., 1.)
        r = invert_log_survival(float(v["log_survival"]), nu, 1., 1.)
        error = abs(r["distance"]-x)/max(1, x)
        assert error < 2e-12, (x, nu, r)
        inverse.append(dict(distance=x, drift=nu, scaled_error=error, evaluations=r["evaluations"]))
    fd_errors, moment_errors = [], []
    rng = np.random.default_rng(2026122541)
    for seed in [2026122542, 2026122543]:
        model = LearnedBoundaryWrite(fixture(seed=seed))
        for _ in range(3):
            theta = rng.uniform(-.5, .5, model.dim+model.boundary_dim)
            v = model.evaluate(theta, moments=True)
            fd = finite_difference(model, theta)
            fd_errors.append(float(np.max(abs(fd-v["gradient"])/(1+abs(v["gradient"])))))
            stopped = (v["drift"]*v["expected_time"]-v["expected_displacement"])/model.sigma**2
            gw = np.einsum("nkd,nk->d", model.X, stopped)/model.n + model.lam_w*theta[:model.dim]
            moment_errors.append(float(np.max(abs(gw-v["gradient"][:model.dim]))))
    assert max(fd_errors) < 2e-8 and max(moment_errors) < 2e-10
    enum_model = LearnedBoundaryWrite(fixture(n=5))
    theta = np.array([.2, -.1, .4, .15, -.2, .3, -.1])
    evidence, gradient, histories = enumeration(enum_model, theta)
    v = enum_model.evaluate(theta)
    enum_error = max(float(np.max(abs(evidence-v["evidence"]))),
                     float(np.max(abs(gradient-v["gradient"]))))
    assert enum_error < 3e-12
    traces = []
    for seed in [2026122544, 2026122545]:
        model = LearnedBoundaryWrite(fixture(seed=seed, n=64))
        for start in [np.zeros(7), np.array([1.45, -1.45, 1.45, -1.45, -1.8, 1.8, -1.8])]:
            theta = start.copy()
            lower = np.array([-1.5]*4+[-2.]*3)
            upper = -lower
            trace = [model.objective(theta)]
            updates = []
            for _ in range(30):
                theta, audit = model.gem_step(theta, lower, upper)
                updates.append(audit)
                trace.append(model.objective(theta))
                assert np.all(theta >= lower) and np.all(theta <= upper)
            assert max(np.diff(trace)) <= 0 and trace[-1] < trace[0]-1e-5
            traces.append(dict(seed=seed,initial=start.tolist(),objectives=trace,
                               final_parameters=theta.tolist(),updates=updates))
    rejected = 0
    bad = [(0, 0, 1, 1), (1, 0, 0, 1), (1, 0, 1, 0),
           (1, math.nan, 1, 1), (13, 0, 1, 1), (1, 9, 1, 1)]
    for args in bad:
        try:
            probability_terms(*args)
        except (ValueError, ArithmeticError):
            rejected += 1
        else:
            raise AssertionError(("invalid input accepted", args))
    for value in [0., math.inf, math.nan, -1e6]:
        try:
            invert_log_survival(value, 0., 1., 1.)
        except (ValueError, ArithmeticError):
            rejected += 1
        else:
            raise AssertionError(("invalid inverse target accepted", value))
    sources = {name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
               for name in ["boundary.py", "check.py"]}
    return dict(schema="hepta.hcsn.learned-boundary.mathematical-checks.v1",status="passed",
                synthetic_only=True,performance_claim=False,scalar_cases=count,
                scalar_max_errors=errors,dimensional_derivative_max_relative=dimensional,
                inverse_cases=inverse,fd_scaled_errors=fd_errors,moment_score_errors=moment_errors,
                enumeration_histories=histories,enumeration_max_error=enum_error,
                identification=identification_checks(),gem_traces=traces,rejected=rejected,
                dependency_sha256=FIXED_SOURCE_SHA256,source_sha256=sources,
                environment=dict(python=sys.version,numpy=np.__version__,scipy=scipy.__version__,
                                 mpmath=mp.__version__,platform=platform.platform()),
                seconds=perf_counter()-started)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("retain prior mathematical checks")
    r = run()
    args.out.write_text(json.dumps(r, indent=2, sort_keys=True)+"\n")
    print(json.dumps({k:r[k] for k in ["status","scalar_cases","scalar_max_errors",
        "dimensional_derivative_max_relative","fd_scaled_errors","enumeration_histories",
        "enumeration_max_error","identification","rejected","seconds"]},sort_keys=True))


if __name__ == "__main__":
    main()
