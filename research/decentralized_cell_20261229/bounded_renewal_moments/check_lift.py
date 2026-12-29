"""Independent count-state, Erlang and high-precision moment checks."""
from decimal import Decimal, localcontext
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import time
import numpy as np
from scipy.linalg import expm
from scipy.special import gammainc
from scipy.stats import poisson
from lift import Segment, bounded_utility, moment_lift

ROOT = Path(__file__).resolve().parent


def count_law(segments, cap, initial):
    """Aggregate the entire N>=cap tail; do not delete or renormalize it."""
    state = np.zeros(2*cap+1)
    state[:2] = initial, 1-initial
    for segment in segments:
        q = np.zeros((state.size, state.size))
        for n in range(cap):
            ready, inactive = 2*n, 2*n+1
            q[ready, ready], q[inactive, inactive] = -segment.hazard, -.5
            q[ready, inactive] = .5
            destination = 2*(n+1)+1 if n+1 < cap else 2*cap
            q[destination, ready] = segment.hazard
        state = expm(q*segment.duration) @ state
    p = np.r_[state[:-1].reshape(cap, 2).sum(axis=1), state[-1]]
    assert p.min() >= -2e-14 and abs(p.sum()-1) < 2e-13
    return p


def erlang_law(t, cap, initial):
    tails = [1.] + [initial*gammainc(2*n-1, .5*t)
                        +(1-initial)*gammainc(2*n, .5*t) for n in range(1, cap+1)]
    return np.r_[np.array(tails[:-1])-tails[1:], tails[-1]]


def uniformized_law(h, t, cap, initial):
    """Sparse jump iteration with explicit omitted Poisson probability mass."""
    rate = max(h, .5)
    state = np.zeros(2*cap+1)
    state[:2] = initial, 1-initial
    weight = math.exp(-rate*t)
    total = weight*state
    m = 0
    while poisson.sf(m, rate*t) > 1e-14:
        nxt = np.zeros_like(state)
        for n in range(cap):
            ready, inactive = 2*n, 2*n+1
            nxt[ready] += state[ready]*(1-h/rate)+state[inactive]*.5/rate
            nxt[inactive] += state[inactive]*(1-.5/rate)
            nxt[2*(n+1)+1 if n+1 < cap else 2*cap] += state[ready]*h/rate
        nxt[-1] += state[-1]
        state = nxt
        m += 1
        weight *= rate*t/m
        total += weight*state
        assert m < 4096
    p = np.r_[total[:-1].reshape(cap, 2).sum(axis=1), total[-1]]
    return p, float(poisson.sf(m, rate*t)), m


def decimal_moments(t, eta, initial):
    """Closed PGF at h=recovery=.5 with 80-digit arithmetic."""
    with localcontext() as ctx:
        ctx.prec = 80
        t, eta, initial = map(Decimal.from_float, (t, eta, initial))
        def pgf(z):
            d = z.sqrt()
            x = d*t/2
            c, s = (x.exp()+(-x).exp())/2, (x.exp()-(-x).exp())/2
            return (-t/2).exp()*(c+(1+(z-1)*initial)*s/d)
        g1, g2 = pgf((-eta).exp()), pgf((-2*eta).exp())
        return dict(mean=str(1-g1), second=str(1-2*g1+g2), variance=str(g2-g1*g1))


def main():
    start = time.perf_counter()
    upstream = ROOT / "upstream_moment_risk.py"
    expected = "a03626e97176fd46bdc49c9015b261cbb04daf948514992f5e7b7fac9b74dbec"
    assert hashlib.sha256(upstream.read_bytes()).hexdigest() == expected
    spec = importlib.util.spec_from_file_location("ce99_moment_risk", upstream)
    risk = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = risk
    spec.loader.exec_module(risk)
    driver = risk.Driver()
    checks = []
    result = dict(schema="hepta.bounded-renewal-moment-lift.check.v1", completed=False,
                  upstream_moment_risk_sha256=expected, checks=checks,
                  production_adoption=False, independent_users=0, gradient_updates=0,
                  tolerances_are_not_certified_roundoff_bounds=True)
    def record(name, passed, **values):
        checks.append(dict(name=name, passed=bool(passed), **values))
    try:
        for h in (0., .1, .5, 1.):
            for initial in (0., .4, 1.):
                for duration in (0., 1e-10, .2, 2., 20., 100.):
                    segments = [Segment(duration, h)]
                    law = count_law(segments, 12, initial)
                    previous_value = None
                    for eta in (.01, .2, 1.):
                        out = moment_lift(segments, eta, initial)
                        payoff = -np.expm1(-eta*np.arange(13))
                        mean, second = float(law@payoff), float(law@(payoff*payoff))
                        variance = float(law@np.square(payoff-mean))
                        tail_bound = math.exp(-12*eta)*float(law[-1])
                        delta_mean, delta_second = out["mean"]-mean, out["second_moment"]-second
                        value = bounded_utility(out, driver, risk.from_moments)
                        capped = risk.from_moments(mean, variance, driver)
                        general_budget = risk.moment_error_bound(driver, 1., tail_bound, 2*tail_bound,
                            implicit_residual=value["implicit_residual"]+capped["implicit_residual"])
                        budget = driver.inverse_lipschitz*(tail_bound
                            + value["implicit_residual"]+capped["implicit_residual"])
                        error = abs(value["value"]-capped["value"])
                        tolerance = 2e-12
                        passed = (-tolerance <= delta_mean <= tail_bound+tolerance
                            and -tolerance <= delta_second <= 2*tail_bound+tolerance
                            and abs(out["variance"]-variance) <= 4*tail_bound+tolerance
                            and -tolerance <= out["variance"]-variance
                            and value["value"]-capped["value"] >= -tolerance
                            and error <= budget+tolerance)
                        if previous_value is not None:
                            passed = passed and value["value"] >= previous_value-tolerance
                        previous_value = value["value"]
                        record("capped-law-bound", passed, h=h, initial=initial, duration=duration,
                               eta=eta, lifted=out, count_tail=float(law[-1]), tail_bound=tail_bound,
                               mean_error=delta_mean, second_error=delta_second,
                               utility=value, capped_utility=capped, utility_error=error,
                               mathematical_tail_utility_bound=budget,
                               general_two_moment_utility_bound=general_budget,
                               numerical_comparison_tolerance=tolerance)
                    if h == .5:
                        error = float(np.max(np.abs(law-erlang_law(duration, 12, initial))))
                        record("independent-Erlang-law", error <= 2e-13,
                               duration=duration, initial=initial, maximum_error=error)
        for h in (.1, .5, 1.):
            for duration in (.2, 2., 20., 100.):
                law = count_law([Segment(duration, h)], 12, .4)
                discrete, omitted, terms = uniformized_law(h, duration, 12, .4)
                error = float(np.max(np.abs(law-discrete)))
                record("independent-uniformization", error <= omitted+2e-13,
                       h=h, duration=duration, terms=terms, omitted_poisson_mass=omitted,
                       sum_retained_probability=float(discrete.sum()), maximum_error=error)
        for duration, eta in ((1e-12, 1e-12), (1e-8, 1e-6)):
            out = moment_lift([Segment(duration, .5)], eta, .4)
            exact = decimal_moments(duration, eta, .4)
            relative = {key: abs(out[target]-float(exact[key]))/float(exact[key])
                        for key, target in (("mean", "mean"), ("second", "second_moment"),
                                            ("variance", "variance"))}
            q = math.exp(-eta)
            matrix = np.array([[-.5, .5], [.5*q, -.5]])
            naive_mean = 1-float((expm(duration*matrix) @ np.array([.4, .6])).sum())
            record("80-digit-small-time", max(relative.values()) <= 1e-9,
                   duration=duration, eta=eta, exact=exact, relative_errors=relative,
                   lifted=out, naive_one_minus_pgf=naive_mean)
        schedule = [Segment(1., .1), Segment(2., 1.), Segment(.5, 0.)]
        law = count_law(schedule, 16, .4)
        for eta in (.01, .2, 1.):
            out = moment_lift(schedule, eta, .4)
            payoff = -np.expm1(-eta*np.arange(17))
            mean, second = float(law@payoff), float(law@(payoff*payoff))
            bound = math.exp(-16*eta)*float(law[-1])
            record("ordered-piecewise-schedule", -2e-12 <= out["mean"]-mean <= bound+2e-12
                   and -2e-12 <= out["second_moment"]-second <= 2*bound+2e-12,
                   eta=eta, mean_error=out["mean"]-mean, second_error=out["second_moment"]-second,
                   tail_bound=bound, lifted=out)
        reverse = moment_lift(list(reversed(schedule)), .2, .4)
        forward = moment_lift(schedule, .2, .4)
        record("time-order-matters", abs(reverse["mean"]-forward["mean"]) > 1e-6,
               forward_mean=forward["mean"], reverse_mean=reverse["mean"])
        rejected = False
        try:
            bounded_utility(forward, risk.Driver(beta=1.001), risk.from_moments)
        except ValueError:
            rejected = True
        record("reject-outside-sufficient-profile", rejected)
        overflow_cases = [
            ("coefficient-overflow", risk.Driver(dt=1e308,rho=1e308,curvature=0,beta=.3),0.),
            ("rounded-zero-bracket-slope", risk.Driver(dt=1.,rho=1e20,curvature=1e20),0.),
            ("variance-division-overflow", risk.Driver(dt=1e-320),0.),
            ("midpoint-bracket-overflow", risk.Driver(dt=1e308,rho=0,curvature=0),1.),
        ]
        for name, bad_driver, reward in overflow_cases:
            reason = None
            try:
                bounded_utility(forward,bad_driver,risk.from_moments,reward)
            except ValueError as exc:
                reason = str(exc)
            record("reject-"+name,reason is not None,reason=reason,
                   driver=vars(bad_driver),reward=reward)
        def nonfinite_solver(mean,variance,driver,reward):
            value = risk.from_moments(mean,variance,driver,reward)
            value["implicit_residual"] = float("nan")
            return value
        reason = None
        try:
            bounded_utility(forward,driver,nonfinite_solver)
        except FloatingPointError as exc:
            reason = str(exc)
        record("reject-nonfinite-solver-output",reason is not None,reason=reason)
        equal_driver = risk.Driver(dt=.5,rho=.4,curvature=.4,beta=.3)
        lower_utility = risk.from_moments(0.,0.,equal_driver)["value"]
        box_factor = 1./equal_driver.h_prime(lower_utility)
        record("equal-rho-curvature-bounded-box",abs(box_factor-5./6.)<1e-15
               and equal_driver.inverse_lipschitz==1.,
               global_factor=equal_driver.inverse_lipschitz,bounded_box_factor=box_factor,
               qualification="analytic fixed reward box; no dynamic-law claim")
        result["completed"] = True
    except Exception as exc:
        result["failure"] = dict(type=type(exc).__name__, message=str(exc))
    result["passed"] = sum(row["passed"] for row in checks)
    result["checked"] = len(checks)
    result["all_checks_passed"] = result["completed"] and result["passed"] == len(checks)
    result["elapsed_seconds"] = time.perf_counter()-start
    result["source_sha256"] = {n: hashlib.sha256((ROOT/n).read_bytes()).hexdigest()
                               for n in ("lift.py", "check_lift.py")}
    output = ROOT / "RESULTS.json"
    with output.open("x") as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write("\n")
    print(json.dumps({k: result[k] for k in ("all_checks_passed", "checked", "passed", "elapsed_seconds")}))
    return 0 if result["all_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
