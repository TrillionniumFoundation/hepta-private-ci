#!/usr/bin/env python3
"""Exact eight-point belief counterexample, not an executed model trajectory."""
import argparse
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from pathlib import Path


def exact(x):
    return {"numerator": str(x.numerator), "denominator": str(x.denominator),
            "display_float": float(x)}


def distribution(sigma):
    return [(F(3, 4) + F(a, 8), F(1, 4) + F(b, 8), F(s),
             (1 + F(sigma * a * b * s, 2)) / 8)
            for a, b, s in product((-1, 1), repeat=3)]


def mean(rows, function):
    return sum((w * function(p, h, s) for p, h, s, w in rows), F(0))


def marginal(rows, axes):
    result = {}
    for row in rows:
        key = tuple(row[i] for i in axes)
        result[key] = result.get(key, F(0)) + row[-1]
    return result


def verify():
    checks = []

    def require(condition, description):
        if not condition:
            raise AssertionError(description)
        checks.append(description)

    beliefs = {sigma: distribution(sigma) for sigma in (-1, 1)}
    summaries, forecasts, rows_for_output = {}, {}, {}
    for sigma, rows in beliefs.items():
        require(sum((r[-1] for r in rows), F(0)) == 1, f"belief {sigma} normalized")
        require({r[-1] for r in rows} == {F(1, 16), F(3, 16)},
                f"belief {sigma} all eight masses strictly positive")
        ep, eh, es = [mean(rows, lambda p, h, s, i=i: (p, h, s)[i]) for i in range(3)]
        eps = mean(rows, lambda p, h, s: p * s)
        ehs = mean(rows, lambda p, h, s: h * s)
        eph = mean(rows, lambda p, h, s: p * h)
        ephs = mean(rows, lambda p, h, s: p * h * s)
        summaries[sigma] = (mean(rows, lambda p, h, s: int(s == 1)), ep, eh,
                            eps - ep * es, ehs - eh * es, eph - ep * eh)
        require(summaries[sigma] == (F(1, 2), F(3, 4), F(1, 4), F(0), F(0), F(0)),
                f"belief {sigma} six summary fields match the stated values")
        require(ephs == F(sigma, 128), f"belief {sigma} third-order moment")
        formula = F(1, 2) + eps - es / 2 - 2 * ephs + ehs
        path_total = F(0)
        for p, h, s, weight in rows:
            for next_s in (-1, 1):
                transition = 1 - h if next_s == s else h
                emission = p if next_s == 1 else 1 - p
                path_total += weight * transition * emission
        require(formula == path_total, f"belief {sigma} formula equals full next-path sum")
        require(path_total == F(1, 2) - F(sigma, 64), f"belief {sigma} exact next forecast")
        forecasts[sigma] = path_total
        rows_for_output[str(sigma)] = {
            "atoms": [{"p": exact(p), "h": exact(h), "s": exact(s), "mass": exact(w)}
                      for p, h, s, w in rows],
            "six_summary_fields": [exact(x) for x in summaries[sigma]],
            "third_order_p_h_s": exact(ephs), "next_observation_plus": exact(path_total)}
    for axes in ((0, 1), (0, 2), (1, 2)):
        require(marginal(beliefs[-1], axes) == marginal(beliefs[1], axes),
                "complete bivariate marginals equal: " + str(axes))
    require(summaries[-1] == summaries[1], "the complete six-field summary is identical")
    require(forecasts[-1] - forecasts[1] == F(1, 32), "future-observation probabilities differ by 1/32")
    require(forecasts[1] < F(1, 2) < forecasts[-1], "unique optimal prediction actions are opposite")
    for action in (-1, 1):
        regrets = []
        for forecast in forecasts.values():
            reward = forecast if action == 1 else 1 - forecast
            regrets.append(max(forecast, 1 - forecast) - reward)
        require(sorted(regrets) == [F(0), F(1, 32)],
                f"common deterministic action {action} incurs worst regret 1/32")
    require((F(1, 32) + F(0)) / 2 == F(1, 64), "randomized minimax lower bound from average regret")
    return {"schema": "hepta.joint-state-sufficiency.exact-example.v1",
            "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "all_checks_passed": True, "check_count": len(checks), "checks": checks,
            "beliefs": rows_for_output,
            "scope": "two explicitly defined positive beliefs; reachability from the fixed continuous-prior model is not asserted",
            "new_model_training_stochastic_native_runs": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = verify()
    raw = (json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode()
    with args.output.open("xb") as stream:
        stream.write(raw)
    print(json.dumps({"checks": result["check_count"], "passed": True,
                      "result_bytes": len(raw), "result_sha256": hashlib.sha256(raw).hexdigest(),
                      "source_sha256": result["source_sha256"]}))


if __name__ == "__main__":
    main()
