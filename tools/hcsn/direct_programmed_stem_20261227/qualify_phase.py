"""Reproduce the retained phase qualification, with independent CPU references.

This preserves the computations originally executed inline on 2026-12-27.
Use a new --out path; an existing scientific receipt is never overwritten.
"""
import argparse
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import scipy
from scipy.integrate import quad
from scipy.linalg import expm

from phase_primitives import first_hit, first_hit_mean, invert_hit_from_mean
from phase_primitives import make_parameter_bank, renewal


def qualify(output):
    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    source = Path(__file__).resolve().parent / "phase_primitives.py"
    profiles = [(0, 0), (0, .5), (.5, 0), (.5, .5), (.5, .5000000000005),
                (.5, .4999999999995), (.5, 1), (1, .5), (1e-10, 1),
                (1, 1e-10), (8, 3), (1000, 1000)]
    times = [0, 1e-12, 1e-6, .001, .5, 3, 40]
    errors = dict.fromkeys(("survival_expm", "cdf_expm", "transient_expm",
        "renewal_endpoint_expm", "renewal_count_augmented_expm", "renewal_count_quad",
        "first_hit_semigroup", "renewal_semigroup", "count_semigroup",
        "small_cdf_decimal_relative", "tail_survival_decimal_relative"), 0.0)
    cases = 0

    def record(name, error):
        errors[name] = max(errors[name], float(np.max(np.abs(error))))

    for alpha, hit in profiles:
        q = np.array([[-alpha, alpha], [0, -hit]], float)
        qr = np.array([[-alpha, alpha], [hit, -hit]], float)
        reward = np.zeros((3, 3))
        reward[:2, :2], reward[1, 2] = qr, hit
        for a in (0, .2, 1):
            p = np.array([1-a, a])
            for t in times:
                f, r = first_hit(alpha, hit, a, t), renewal(alpha, hit, a, t)
                ref, rr = p @ expm(q*t), p @ expm(qr*t)
                nr = np.r_[p, 0] @ expm(reward*t)
                record("survival_expm", f["survival"]-ref.sum())
                record("cdf_expm", f["first_hit_cdf"]-(1-ref.sum()))
                record("transient_expm", f["transient_probabilities"]-ref)
                record("renewal_endpoint_expm", r["endpoint_ready"]-rr[1])
                record("renewal_count_augmented_expm", r["expected_renewal_count"]-nr[2])
                assert float(f["first_hit_cdf"]) >= -2e-14
                assert float(f["survival"]) >= -2e-14
                assert -2e-14 <= float(r["endpoint_ready"]) <= 1+2e-14
                assert float(r["expected_renewal_count"])+2e-12 >= float(f["first_hit_cdf"])
                assert abs(float(f["first_hit_cdf"])+float(f["survival"])-1) < 1e-12
                cases += 1
            if max(alpha, hit) <= 8:
                t = 3.7
                integrated = quad(lambda s: hit*(p @ expm(qr*s))[1], 0, t,
                                  epsabs=2e-12, epsrel=2e-12)[0]
                record("renewal_count_quad", renewal(alpha, hit, a, t)["expected_renewal_count"]-integrated)
        s, t = .7, 1.3
        def first_matrix(u):
            return np.stack([first_hit(alpha, hit, a, u)["transient_probabilities"] for a in (0, 1)])
        def reset_matrix(u):
            return np.stack([renewal(alpha, hit, a, u)["endpoint_probabilities"] for a in (0, 1)])
        def counts(u):
            return np.array([renewal(alpha, hit, a, u)["expected_renewal_count"] for a in (0, 1)])
        record("first_hit_semigroup", first_matrix(s+t)-first_matrix(s) @ first_matrix(t))
        record("renewal_semigroup", reset_matrix(s+t)-reset_matrix(s) @ reset_matrix(t))
        record("count_semigroup", counts(s+t)-counts(s)-reset_matrix(s) @ counts(t))
    with localcontext() as context:
        context.prec = 80
        tiny = [(.5, .5, 0, 1e-12), (.5, .5000000000005, 0, 1e-12),
                (.5, 1, 0, 1e-10), (1e-10, 1, 0, 1e-8), (.5, .5, .2, 1e-12)]
        for alpha, hit, a, t in tiny:
            aa, hh, pp, tt = map(lambda x: Decimal(str(x)), (alpha, hit, a, t))
            one = Decimal(1)
            pair = (one-(one+aa*tt)*(-aa*tt).exp() if aa == hh else
                    one-(hh*(-aa*tt).exp()-aa*(-hh*tt).exp())/(hh-aa))
            ref = pp*(one-(-hh*tt).exp())+(one-pp)*pair
            found = Decimal(str(float(first_hit(alpha, hit, a, t)["first_hit_cdf"])))
            record("small_cdf_decimal_relative", float(abs((found-ref)/ref)))
        for t in (100, 1000, 1400):
            z = Decimal(t)/2
            ref = (Decimal(1)+z)*(-z).exp()
            found = Decimal(str(float(first_hit(.5, .5, 0, t)["survival"])))
            record("tail_survival_decimal_relative", float(abs((found-ref)/ref)))
    inversions = []
    for alpha, a, hit, bounds in [(.5, 0, .25, (0, 1)), (.5, .3, 1, (.1, 1)),
                                  (.5, 1, .1, (.1, 1)), (0, 1, .5, (0, 1))]:
        entry = invert_hit_from_mean(float(first_hit_mean(alpha, hit, a)), alpha, a, bounds)
        assert abs(entry["hit"]-hit) < 1e-14
        inversions.append(entry)
    invalid = [
        ("negative_rate", lambda: first_hit(-.1, .5, .2, 1)),
        ("negative_time", lambda: renewal(.5, .5, .2, -1)),
        ("nan", lambda: first_hit(float("nan"), .5, .2, 1)),
        ("infinite", lambda: renewal(.5, .5, .2, float("inf"))),
        ("ready_above_one", lambda: first_hit(.5, .5, 1.01, 1)),
        ("bool", lambda: first_hit(True, .5, .2, 1)),
        ("bound_exceeded", lambda: renewal(1e7, .5, .2, 1)),
        ("unreachable_fast_mean", lambda: invert_hit_from_mean(.1, .5, 0)),
        ("unreachable_slow_mean", lambda: invert_hit_from_mean(100, .5, 0, (.1, 1))),
        ("non_hitting_mass", lambda: invert_hit_from_mean(4, 0, .9)),
        ("infinite_moment_underdetermined", lambda: invert_hit_from_mean(float("inf"), .5, 0)),
        ("zero_upper_hit", lambda: invert_hit_from_mean(4, .5, 0, (0, 0))),
    ]
    rejects = {}
    for name, call in invalid:
        try:
            call()
            rejects[name] = False
        except ValueError:
            rejects[name] = True
    assert all(rejects.values())
    assert np.isinf(first_hit_mean(0, .5, .5)) and np.isinf(first_hit_mean(.5, 0, 1))
    assert float(first_hit_mean(0, .5, 1)) == 2
    assert np.max(np.abs(first_hit(.5, .5, np.array([0, .5, 1]), 0)["survival"]-1)) == 0
    assert np.max(np.abs(renewal(0, 0, np.array([0, .5, 1]), 9)["endpoint_ready"]-np.array([0, .5, 1]))) == 0
    thresholds = dict.fromkeys(errors, 2e-11)
    thresholds.update(renewal_count_augmented_expm=2e-7,
                      small_cdf_decimal_relative=2e-13, tail_survival_decimal_relative=2e-13)
    bank = {k: v.tolist() if isinstance(v, np.ndarray) else v for k, v in make_parameter_bank().items()}
    example = {k: float(v) for k, v in first_hit(.5, .5, 0, 20).items() if k != "transient_probabilities"}
    example.update({k: float(v) for k, v in renewal(.5, .5, 0, 20).items() if k != "endpoint_probabilities"})
    report = dict(schema="hepta.hcsn.direct-phase-qualification.v1", review_date="2026-12-27",
        source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(), numpy=np.__version__,
        scipy=scipy.__version__, cpu_only=True, torch_imported="torch" in sys.modules,
        optimizer_steps=0, gpu_weight_updates=0, cases=cases,
        reference_methods=["scipy.linalg.expm transient and renewal generators",
            "independent augmented generator Markov reward expectation",
            "scipy.integrate.quad of instantaneous event rate",
            "80-digit Decimal exponential references for tiny CDF and long survival tails",
            "probability and Markov reward semigroup identities"], maximum_errors=errors,
        absolute_acceptance_thresholds_except_declared_relative=thresholds,
        invalid_cases_rejected=rejects, moment_inversions=inversions,
        distinct_semantics_example=example, parameter_bank=bank,
        passed=all(errors[k] <= thresholds[k] for k in errors) and all(rejects.values()),
        scope="Exact fixed-rate two-phase temporal primitive qualification; not full HCSN dynamic-task advantage or general QVI proof.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    result = qualify(parser.parse_args().out)
    print(json.dumps({k: result[k] for k in ("passed", "cases", "maximum_errors")}))
    raise SystemExit(0 if result["passed"] else 1)
