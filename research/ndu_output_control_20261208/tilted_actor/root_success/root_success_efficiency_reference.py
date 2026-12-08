"""Two exact variance/cost laws; no random, Torch, provider or neural work."""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


def mean(rows, fn):
    return sum((p*fn(x, s) for p, x, s in rows), F(0))


def capped(rows, baseline, cap, mode):
    m = v = cost = F(0)
    for _ in range(cap):
        nm = nv = nc = F(0)
        for probability, x, score in rows:
            for accepted, coin_probability in ((0, 1-x), (1, x)):
                if mode == "success":
                    local = -accepted*score
                elif mode == "score_cv":
                    local = (baseline-accepted)*score
                elif mode == "centered_cycle":
                    local = -(x-baseline)*score
                elif mode == "invalid_X_score_baseline":
                    local = (x-accepted)*score
                else:
                    raise ValueError(mode)
                survive, weight = 1-accepted, probability*coin_probability
                nm += weight*(local+survive*m)
                nv += weight*(local*local+2*local*survive*m+survive*v)
                nc += weight*(1+survive*cost)
        m, v, cost = nm, nv, nc
    return {"mean": m, "second": v, "variance": v-m*m, "cost": cost,
            "work_variance": (v-m*m)*cost}


def summarize(rows, baseline, cap):
    assert sum(p for p, _, _ in rows) == 1
    assert all(F(1, 2) <= x <= 1 for _, x, _ in rows)
    assert mean(rows, lambda x, s: s) == 0
    q = mean(rows, lambda x, s: x)
    d = mean(rows, lambda x, s: x*s)
    d2 = mean(rows, lambda x, s: ((x-baseline)*s)**2)
    a = mean(rows, lambda x, s: (x-baseline)*s*(1-x))
    g = -d/q
    success_second = mean(rows, lambda x, s: x*s*s)/q
    success_variance = success_second-g*g
    independent_variance = d2*(2-q)/q**2-g*g
    cycle_variance = d2/q+2*a*d/q**2-g*g
    r, f = 1-q, 1-(1-q)**cap
    geom = [(k, r**(k-1)*q) for k in range(1, cap)] + [(cap, r**(cap-1))]
    assert sum(p for _, p in geom) == 1
    m1, m2 = sum(k*p for k, p in geom), sum(k*k*p for k, p in geom)
    assert m1 == f/q
    assert m2 == (2-q-r**cap*(2+(2*cap-1)*q))/q**2
    finite = {mode: capped(rows, baseline, cap, mode) for mode in
              ("success", "score_cv", "centered_cycle", "invalid_X_score_baseline")}
    for mode in ("success", "score_cv", "centered_cycle"):
        assert finite[mode]["mean"] == f*g and finite[mode]["cost"] == f/q
    assert finite["success"]["second"] == f*success_second
    assert finite["invalid_X_score_baseline"]["mean"] == 0 != f*g
    variance_n, cost_n = d2*m2-(f*g)**2, 1+m1
    finite["independent_centered_D_times_Mcap"] = {
        "mean": f*g, "variance": variance_n, "cost": cost_n, "work_variance": variance_n*cost_n}
    return {"q": q, "q_derivative": d, "log_H_gradient": g, "cap": cap, "baseline": baseline,
        "cap_target_multiplier": f, "uncapped": {
            "success_variance": success_variance, "success_cost": 1/q,
            "independent_variance": independent_variance, "independent_cost": 1+1/q,
            "cycle_variance": cycle_variance, "cycle_cost": 1/q,
            "success_over_independent_work_variance": success_variance/(independent_variance*(q+1)),
            "success_over_cycle_work_variance": success_variance/cycle_variance},
        "finite": finite, "finite_success_over_independent_work_variance":
            finite["success"]["work_variance"]/(variance_n*cost_n)}


def encode(value):
    if isinstance(value, F):
        return {"fraction": str(value), "decimal": float(value)}
    if isinstance(value, dict):
        return {key: encode(item) for key, item in value.items()}
    if isinstance(value, list):
        return [encode(item) for item in value]
    return value


def main(output):
    c, eps, lam, cap = F(3, 4), F(1, 100), F(1, 100), 8
    binary = summarize([(F(1, 2), c+eps, F(1, 2)), (F(1, 2), c-eps, F(-1, 2))], c, cap)
    assert binary["q_derivative"] == eps/2
    assert binary["uncapped"]["success_variance"] == (1-eps**2/c**2)/4
    assert binary["uncapped"]["independent_variance"] == eps**2*(1-c)/(4*c*c)
    assert binary["uncapped"]["success_over_independent_work_variance"] == F(89984, 7)
    # Mixed pair outcomes are merged; their complete joint actor score is zero.
    pair = summarize([(F(1, 4), F(2, 3), F(1)), (F(1, 2), F(2, 3), F(0)),
                      (F(1, 4), F(2, 3)+lam/3, F(-1))], F(2, 3), cap)
    q = pair["q"]
    assert q == (8+lam)/12 and pair["q_derivative"] == -lam/12
    assert pair["uncapped"]["success_variance"] == (32+12*lam)/(144*q*q)
    assert pair["uncapped"]["independent_variance"] == lam*lam*(7-4*q)/(144*q*q)
    assert pair["uncapped"]["cycle_variance"] == lam*lam*(7-lam)/(432*q*q)
    assert pair["uncapped"]["success_over_independent_work_variance"] == 144*(8+3*lam)/(lam*lam*(13-lam)*(20+lam))
    constant = capped([(F(1, 2), c, F(1, 2)), (F(1, 2), c, F(-1, 2))], c, cap, "centered_cycle")
    assert constant["mean"] == constant["variance"] == 0
    result = {"schema": "hepta.root-success.efficiency-exact-reference.v1", "status": "passed",
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "scope": "two_exact_laws_and_cap8_moment_recursions", "lambda": lam,
        "kernel_eigenvalues": [lam, 2-lam], "binary": binary, "proper_pair": pair,
        "constant_payoff_centered_cycle": constant,
        "cost_unit": "one_complete_root; equal_scored_and_value_root_cost_assumed",
        "native_performance_or_uniform_variance_dominance_claimed": False,
        "random_draws": 0, "neural_calls": 0, "optimizer_updates": 0, "provider_calls": 0}
    with Path(output).open("x") as stream:
        json.dump(encode(result), stream, sort_keys=True, indent=2, allow_nan=False); stream.write("\n")
    print(json.dumps({"status": "passed", "output": str(Path(output).resolve())}, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    main(parser.parse_args().output)
