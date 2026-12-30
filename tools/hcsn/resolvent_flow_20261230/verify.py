"""Cross-check the alternate resolvent formula against A7 and independent references."""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import sys
import time
import numpy as np
import mpmath as mp
import scipy
from scipy.integrate import quad


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


HERE = Path(__file__).resolve().parent
model = load("hcsn_semigroup_resolvent", HERE / "resolvent.py")
oracle = load("hcsn_quadrature_boundary", HERE.parent / "rollover_oracle_20261228/oracle.py")


def legacy(theta, x):
    basis = np.eye(10)
    old = model.base.FullHX([model.Dual(v, basis[i]) for i, v in enumerate(theta)])
    arg = model.Dual(x, basis[-1])
    e = old.equity(arg)
    f, g = old.first_hit(arg, old.m)
    debt = old.c / old.R + old.discount * old.q * (1 - f)
    debt += (old.alpha * old.b / old.m - old.c / old.R) * g
    out = [old.b, e, f, g, debt]
    return np.array([v.v for v in out]), np.array([v.g for v in out])


def scaled(actual, reference):
    return float(np.max(np.abs(np.asarray(actual) - reference) / (1 + np.abs(reference))))


def green_equity(theta, x, b):
    p = oracle.Parameters(*map(float, theta))
    eta, gamma = p.roots
    variance = p.sigma**2
    z = (eta + gamma) / 2
    q, m = p.r + p.liquidity, p.maturity
    c, principal = p.coupon / m, p.principal / m
    gap = principal - c / q
    constant = c / q - (1 - p.tax) * p.coupon - principal + gap * math.exp(-q * m)

    def integrand(y):
        f, g = oracle.first_passage(p, y)
        flow = (p.delta * b * math.exp(y) + constant
                - gap * math.exp(-q * m) * f + (p.alpha * b / m - c / q) * g)
        if y >= x:
            kernel = math.exp(-eta * (y - x)) * (-math.expm1(-2 * z * x))
        else:
            kernel = math.exp(-gamma * (x - y)) * (-math.expm1(-2 * z * y))
        return kernel * flow / (variance * z)

    cutoff = max(40., 12 * p.sigma * math.sqrt(m) + abs(p.mu) * m + 3)
    total = quad(integrand, 0, x, epsabs=2e-11, epsrel=2e-11, limit=250)[0]
    total += quad(integrand, x, cutoff, epsabs=2e-11, epsrel=2e-11, limit=250)[0]
    factor = (-math.expm1(-2 * z * x)) * math.exp(eta * x) / (variance * z)
    total += factor * (p.delta * b * math.exp(-(eta - 1) * cutoff) / (eta - 1)
                       + constant * math.exp(-eta * cutoff) / eta)
    width = p.sigma * math.sqrt(m)
    log_f = np.logaddexp(oracle.log_ndtr((-cutoff-p.mu*m)/width),
                        -2*p.mu*cutoff/variance+oracle.log_ndtr((-cutoff+p.mu*m)/width))
    coefficient = abs(gap)*math.exp(-q*m)+abs(p.alpha*b/m-c/q)
    log_tail_bound = math.log(factor*coefficient/eta)-eta*cutoff+float(log_f)
    return total, log_tail_bound


def high_precision(theta, x):
    r, delta, sigma, alpha, tax, ell, maturity, coupon, principal = map(mp.mpf, theta)
    x = mp.mpf(x)
    s2, q = sigma**2, r + ell
    a = (r - delta - s2 / 2) / s2
    z = mp.sqrt(a*a + 2*r/s2)
    zq = mp.sqrt(a*a + 2*q/s2)
    eta, gamma = z - a, z + a
    width = sigma * mp.sqrt(maturity)
    phi = lambda u: mp.exp(-u*u/2)/mp.sqrt(2*mp.pi)
    cdf = lambda u: mp.erfc(-u/mp.sqrt(2))/2

    def normal_integral(lam, k):
        if abs(lam) < mp.mpf("1e-10"):
            moments = [cdf(k/width), k*cdf(k/width)+width*phi(k/width)]
            for n in range(2, 7):
                moments.append(k*moments[-1]+(n-1)*width**2*moments[-2])
            return sum((-lam)**n* moments[n+1] / ((n+1)*mp.factorial(n)) for n in range(6))
        return (cdf(k/width)-mp.exp(-lam*k+lam**2*width**2/2)
                *cdf(k/width-lam*width))/lam

    i_f = normal_integral(eta, -a*s2*maturity)+normal_integral(gamma, a*s2*maturity)
    i_g = normal_integral(z-zq, -zq*s2*maturity)+normal_integral(z+zq, zq*s2*maturity)
    c, principal_unit = coupon/maturity, principal/maturity
    gap = principal_unit-c/q
    numerator = ((1-tax)*coupon-mp.expm1(-q*maturity)*gap)/eta
    numerator += mp.exp(-q*maturity)*gap*i_f+c/q*i_g
    b = numerator/(s2*(gamma+1)/2+alpha/maturity*i_g)

    def hit(discount):
        root = mp.sqrt(a*a+2*discount/s2)
        first = mp.exp((-a+root)*x)*cdf(-x/width-root*width)
        second = mp.exp((-a-root)*x)*cdf(-x/width+root*width)
        return first+second, x/(s2*root)*(first-second)

    f = cdf(-x/width-a*width)+mp.exp(-2*a*x)*cdf(-x/width+a*width)
    g, _ = hit(q)
    gr, _ = hit(r)
    h = mp.exp(-gamma*x)
    r_one = -mp.expm1(-gamma*x)/r
    r_survival = ((1-f)-mp.exp(r*maturity)*(h-gr))/r
    if abs(ell) < mp.mpf("1e-20"):
        r_hit = mp.quad(lambda u: maturity*mp.exp(-ell*maturity*u)*(h-gr)
                        -hit(r+u*ell)[1], [0, 1])
    else:
        r_hit = ((g-gr)+mp.expm1(-ell*maturity)*(h-gr))/(-ell)
    equity = b*(mp.exp(x)-h)+(c/q-(1-tax)*coupon-principal_unit)*r_one
    equity += gap*mp.exp(-q*maturity)*r_survival+(alpha*b/maturity-c/q)*r_hit
    debt = c/q+gap*mp.exp(-q*maturity)*(1-f)+(alpha*b/maturity-c/q)*g
    return [b, equity, f, g, debt]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    mp.mp.dps = 80
    rng = np.random.default_rng(30122026)
    profiles = [model.BASE.copy()]
    for _ in range(16):
        p = model.BASE.copy()
        p[:5] = rng.uniform([.05,.015,.15,.1,.05],[.12,.06,.5,.6,.35])
        p[6:] = rng.uniform([.1,3.,40.],[5.,8.,80.])
        profiles.append(p)
    errors = np.zeros(2)
    count = 0
    rejected = []
    xs = [0.,1e-12,1e-8,1e-5,.0005,.001,.002,.02,.2,1.,3.]
    for index, p in enumerate(profiles):
        for ell in [0.,1e-12,1e-8,1e-4,.01,.05,.1]:
            p = p.copy()
            p[5] = ell
            try:
                for x in xs:
                    actual, tangent = model.evaluate(p, x)
                    old, old_tangent = legacy(p, x)
                    errors = np.maximum(errors,[scaled(actual,old),scaled(tangent,old_tangent)])
                    count += 1
            except ValueError as exc:
                rejected.append({"profile":index,"liquidity":ell,"reason":str(exc)})
    assert count >= 500
    assert max(errors) < 2e-7, errors
    green_errors, green_tail_logs = [], []
    for ell in [0.,1e-12,.01,.1]:
        p = model.BASE.copy()
        p[5] = ell
        b = oracle.boundary(oracle.Parameters(*map(float,p)))["boundary"]
        for x in [.002,.02,.2,1.,3.]:
            actual = model.evaluate(p,x)[0][1]
            reference, log_tail_bound = green_equity(p,x,b)
            green_errors.append(scaled(actual,reference))
            green_tail_logs.append(log_tail_bound)
    assert max(green_errors) < 2e-9

    seam_errors = []
    for maturity in [1.,3.]:
        for size in [.025,.05]:
            for factor in [1-1e-8,1.,1+1e-8]:
                p = model.BASE.copy()
                p[6],p[5] = maturity,size*factor/maturity
                for x in [.003,.3,1.]:
                    value,jacobian = model.evaluate(p,x)
                    reference,reference_jacobian = legacy(p,x)
                    seam_errors.append(max(scaled(value,reference),scaled(jacobian,reference_jacobian)))
    assert max(seam_errors) < 2e-7

    hp_values = []
    tiny_relative = []
    for ell in [0.,1e-12,.01,.1]:
        p = model.BASE.copy()
        p[5] = ell
        for x in [0.,1e-12,1e-8,1e-5,.001,.02,.4,3.]:
            actual = model.evaluate(p,x)[0]
            reference = np.array(list(map(float,high_precision(p,x))))
            hp_values.append(scaled(actual,reference))
            if 0 < x <= 1e-5:
                tiny_relative.append(abs(actual[1]/reference[1]-1))
    assert max(hp_values) < 2e-9
    assert max(tiny_relative) < 2e-9, tiny_relative

    derivative_errors = []
    for ell in [0.,1e-12,.02]:
        p = model.BASE.copy()
        p[5] = ell
        for x in [1e-6,.3]:
            actual = model.evaluate(p,x)[1]
            data = list(map(mp.mpf,p))+[mp.mpf(x)]
            for col in range(10):
                def response(v):
                    at = data.copy()
                    at[col] = v
                    return tuple(high_precision(at[:9],at[9]))
                reference = np.array([float(mp.diff(lambda v:response(v)[row],data[col]))
                                      for row in [0,1,2,3,4]])
                derivative_errors.append(scaled(actual[:,col],reference))
    assert max(derivative_errors) < 2e-7, max(derivative_errors)

    timings = {}
    for ell in [0.,.01,.1]:
        p = model.BASE.copy()
        p[5] = ell
        timings[str(ell)] = {}
        for label, function in [("A7",legacy),("resolvent",model.evaluate)]:
            samples = []
            for _ in range(5):
                begin = time.perf_counter()
                for x in [.01,.03,.1,.3,1.,3.]*3:
                    function(p,x)
                samples.append((time.perf_counter()-begin)/18)
            timings[str(ell)][label+"_median_seconds_per_value_and_jacobian"] = float(np.median(samples))
    report = {
        "seed":30122026,"source_baseline":"8de88fd39f823b7707b6906dbe7892b8855b20dd","kernel_blob":model.KERNEL_BLOB,
        "runtime":{"python":platform.python_version(),"numpy":np.__version__,"scipy":scipy.__version__,"mpmath":mp.__version__},
        "status":"all_checks_passed","A7_comparison":{"evaluations":count,
        "max_scaled_value_error":float(errors[0]),"max_scaled_jacobian_error":float(errors[1]),
        "excluded_profiles":rejected},
        "green_integral":{"evaluations":len(green_errors),"max_scaled_error":max(green_errors),
        "max_log_absolute_omitted_hit_tail_bound":max(green_tail_logs),
        "note":"The exponential and constant tail is integrated analytically. The omitted F/G tail has an analytic upper bound evaluated in F64 log space, without directed rounding."},
        "liquidity_blend_seams":{"evaluations":len(seam_errors),"hm":[.025,.05],"max_scaled_value_or_jacobian_error":max(seam_errors)},
        "high_precision":{"digits":80,"value_evaluations":len(hp_values),
        "max_scaled_value_error":max(hp_values),"tiny_equity_max_relative_error":max(tiny_relative),
        "jacobian_directions":len(derivative_errors),"max_scaled_jacobian_error":max(derivative_errors)},
        "timings":timings,
        "scope":"Alternative equity representation; shared boundary and local series. Finite F64 tests, no universal error bound or network training speed claim.",
        "source_sha256":{n:hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in ["resolvent.py","verify.py"]},
        "elapsed_seconds":time.perf_counter()-started}
    target = Path(args.output)
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))


if __name__ == "__main__":
    main()
