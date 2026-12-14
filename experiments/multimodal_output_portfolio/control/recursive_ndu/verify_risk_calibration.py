#!/usr/bin/env python3
"""Independent scalar-objective checks for risk-induced probability distortion."""
import argparse
import hashlib
import itertools
import json
import math
import time
from decimal import Decimal, localcontext
from pathlib import Path

import risk_calibration as ref


def d(value):
    return Decimal(str(value))


def decimal_ce(values, p, eta):
    eta = d(eta)
    if eta == 0:
        return sum(w * v for w, v in zip(p, values))
    return -sum(w * (-eta * v).exp() for w, v in zip(p, values)).ln() / eta


def scalar_score(p, q, eta):
    """Direct 90-digit moment, no production CE or optimizer call."""
    pp = [d(x) for x in p]
    total = sum(pp)
    pp = [x / total for x in pp]
    qq = [d(x) for x in q]
    total = sum(qq)
    qq = [x / total for x in qq]
    return decimal_ce([x.ln() for x in qq], pp, eta)


def tree_score(p, q, es, et):
    pp = [[d(x) for x in row] for row in p]
    qq = [[d(x) for x in row] for row in q]
    ps, qs = sum(map(sum, pp)), sum(map(sum, qq))
    pp = [[x / ps for x in row] for row in pp]
    qq = [[x / qs for x in row] for row in qq]
    mass = [sum(row) for row in pp]
    values = [decimal_ce([x.ln() for x in qr], [x / m for x in pr], et)
              for pr, qr, m in zip(pp, qq, mass)]
    return decimal_ce(values, mass, es)


def slow_float_tree(p, q, es, et):
    """Simple direct moments for the exhaustive interior-simplex grid."""
    mass = [sum(row) for row in p]
    inner = []
    for pr, qr, m in zip(p, q, mass):
        if et == 0:
            inner.append(sum(w / m * math.log(x) for w, x in zip(pr, qr)))
        else:
            inner.append(-math.log(sum(w / m * x ** (-et) for w, x in zip(pr, qr))) / et)
    if es == 0:
        return sum(m * v for m, v in zip(mass, inner))
    return -math.log(sum(m * math.exp(-es * v) for m, v in zip(mass, inner))) / es


def run():
    started = time.perf_counter()
    etas = [0., .2, 1., 4., 8.]
    priors = [(0.9, 0.1), (.5, .5), (.7, .2, .1), (.45, .45, .09, .01),
              (1e-12, .2, .8 - 1e-12)]
    error = inversion = kkt = 0.
    rows = []
    with localcontext() as context:
        context.prec = 90
        for p, eta in itertools.product(priors, etas + [1e-9]):
            result = ref.optimum(p, eta)
            exact_value = scalar_score(p, result["q"], eta)
            error = max(error, abs(float(exact_value) - result["optimal_risk_score"]))
            recovered = ref.inverse_optimal_law(result["q"], eta)
            inversion = max(inversion, max(abs(x - y) for x, y in zip(p, recovered)))
            kkt = max(kkt, result["log_kkt_spread"])
            assert result["risk_score_improvement"] >= -2e-14
            assert result["expected_log_score_regret"] >= -2e-14
            assert error < 2e-13 and inversion < 2e-14 and kkt < 2e-12
            rows.append(result)
        # Optimize a binary problem by derivative bisection, not the power law.
        binary = []
        for eta in etas[1:]:
            left, right, p, e = d("1e-25"), 1 - d("1e-25"), d(".9"), d(eta)
            for _ in range(180):
                q = (left + right) / 2
                derivative = -p * q ** (-e - 1) + (1 - p) * (1 - q) ** (-e - 1)
                if derivative < 0:
                    left = q
                else:
                    right = q
            optimum = (left + right) / 2
            proposed = ref.optimum((.9, .1), eta)["q"][0]
            discrepancy = abs(float(optimum) - proposed)
            assert discrepancy < 3e-16
            binary.append(dict(eta=eta, root=str(optimum), discrepancy=discrepancy))

        joint = ((.45, .45), (.09, .01))
        grid = [((a / 20, b / 20), (c / 20, (20 - a - b - c) / 20))
                for a in range(1, 18) for b in range(1, 19 - a) for c in range(1, 20 - a - b)]
        hierarchies, max_tree_error, max_directional = [], 0., 0.
        for es, et in itertools.product(etas, repeat=2):
            result = ref.hierarchical_optimum(joint, es, et)
            value = tree_score(joint, result["q"], es, et)
            max_tree_error = max(max_tree_error, abs(float(value) - result["optimal_risk_score"]))
            best_grid = max(slow_float_tree(joint, q, es, et) for q in grid)
            assert best_grid <= result["optimal_risk_score"] + 3e-14
            flat_q = [d(x) for row in result["q"] for x in row]
            # Finite perturbations transfer probability from cell 3 to each other cell.
            h = d("1e-12")
            for i in range(3):
                left, right = flat_q.copy(), flat_q.copy()
                left[i] -= h
                left[3] += h
                right[i] += h
                right[3] -= h
                vl = tree_score(joint, (left[:2], left[2:]), es, et)
                vr = tree_score(joint, (right[:2], right[2:]), es, et)
                direction = abs(float((vr - vl) / (2 * h)))
                max_directional = max(max_directional, direction)
                assert direction < 2e-12
            if es == et:
                flat = ref.optimum([x for row in joint for x in row], es)
                assert max(abs(x - y) for x, y in zip(flat["q"], (x for row in result["q"] for x in row))) < 3e-16
            result["best_positive_simplex_grid_value"] = best_grid
            hierarchies.append(result)
        assert max_tree_error < 2e-14
        properized_grid_count, properized_error = 0, 0.
        for eta in etas:
            p = (.9, .1)
            truth = ref.properized_log_score(p, p, eta)
            for i in range(1, 100):
                q = (i / 100, 1 - i / 100)
                candidate = ref.properized_log_score(p, q, eta)
                plain = scalar_score(p, q, 0)
                target = plain if eta == 0 else -(1 - d(eta) * plain).ln() / d(eta)
                properized_error = max(properized_error, abs(float(target) - candidate))
                assert candidate <= truth + 2e-14
                assert properized_error < 2e-14
                properized_grid_count += 1
        bad = [lambda: ref.optimum((.9, 0.), 1), lambda: ref.optimum((.2, .3), 1),
               lambda: ref.optimum((.5, .5), -1), lambda: ref.optimum((.5, .5), float("inf")),
               lambda: ref.optimum((.5, .5), 1e8), lambda: ref.log_score((.5, .5), (1.,), 1),
               lambda: ref.hierarchical_optimum(((.5,), (.2, .3)), 1, 1)]
        for reject in bad:
            try:
                reject()
            except ValueError:
                pass
            else:
                raise AssertionError("invalid problem accepted")
    return dict(schema="hepta-risk-calibration-witness-v1",complete=True,elapsed_seconds=time.perf_counter()-started,
                precision_digits=90,flat_cases=len(rows),binary_derivative_bisections=binary,
                flat_maximum_score_error=error,inversion_maximum_error=inversion,log_kkt_maximum_spread=kkt,
                hierarchy_cases=len(hierarchies),grid_points_per_case=len(grid),grid_evaluations=len(grid)*len(hierarchies),
                hierarchy_maximum_score_error=max_tree_error,maximum_hierarchy_directional_derivative=max_directional,
                properized_grid_count=properized_grid_count,properized_maximum_score_error=properized_error,
                invalid_inputs_rejected=len(bad),flat_results=rows,hierarchy_results=hierarchies,
                scope="Known finite data laws; independent scalar moments, binary root solves and finite witnesses. No neural training or population calibration claim.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    value = run()
    value["source_sha256"] = hashlib.sha256(Path(ref.__file__).read_bytes()).hexdigest()
    value["verifier_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    Path(args.output).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")
    print(json.dumps({k: v for k, v in value.items() if k not in ("flat_results", "hierarchy_results")}))
