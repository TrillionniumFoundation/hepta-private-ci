#!/usr/bin/env python3
"""Independent high-precision CE checks and finite-difference policy checks."""
from decimal import Decimal, localcontext
import json
from pathlib import Path

import numpy as np

import joint_control as jc

ROOT = Path(__file__).resolve().parent


def gradient_check(theta, env, base_protocol, protocol, phase):
    cfg = protocol["verification"]
    rng = np.random.default_rng(cfg["seed"])
    _, grad = jc.objective(theta, env, base_protocol)
    _, wrong = jc.objective(theta, env, base_protocol, "physical_occupancy_ablation")
    directions, offset = [], 0
    for block, (shape, count) in enumerate(zip(jc.base.shapes(base_protocol), cfg["coordinates_by_block"], strict=True)):
        size = int(np.prod(shape))
        for index in offset + rng.choice(size, count, replace=False):
            vector = np.zeros_like(theta)
            vector[index] = 1
            directions.append((f"block{block}_coordinate{index}", vector))
        offset += size
    for index in range(cfg["random_directions"]):
        vector = rng.normal(size=len(theta))
        directions.append((f"direction{index}", vector / np.linalg.norm(vector)))
    rows, step = [], cfg["central_step"]
    for name, vector in directions:
        numeric = (jc.objective(theta + step * vector, env, base_protocol, gradient=False)
                   - jc.objective(theta - step * vector, env, base_protocol, gradient=False)) / (2 * step)
        analytic, ablation = float(grad @ vector), float(wrong @ vector)
        tolerance = cfg["absolute_tolerance"] + cfg["relative_tolerance"] * max(abs(numeric), abs(analytic))
        rows.append({"direction": name, "analytic": analytic, "numeric": numeric,
                     "absolute_error": abs(analytic - numeric), "tolerance_ratio": abs(analytic - numeric) / tolerance,
                     "physical_ablation_error": abs(ablation - numeric)})
    return {"phase": phase, "passed": all(row["tolerance_ratio"] <= 1 for row in rows),
            "max_absolute_error": max(row["absolute_error"] for row in rows),
            "ablation_max_error": max(row["physical_ablation_error"] for row in rows), "rows": rows}


def decimal_ce(p, x, eta):
    """Scalar Decimal definition; no reuse of the production expm1/shift code."""
    with localcontext() as ctx:
        ctx.prec = 90
        probability = [Decimal(str(v)) for v in p]
        total = sum(probability)
        probability = [v / total for v in probability]
        values, risk = [Decimal(str(v)) for v in x], Decimal(str(eta))
        if risk == 0:
            return float(sum(a * b for a, b in zip(probability, values, strict=True)))
        moment = sum(a * (-risk * b).exp() for a, b in zip(probability, values, strict=True) if a)
        return float(-moment.ln() / risk)


def numerical_checks():
    rng = np.random.default_rng(202612185)
    rows = []
    for eta in (0, 1e-14, 1e-8, 0.5, 3, 1000):
        for index in range(8):
            p = rng.uniform(.1, 1, 5)
            p[index % 5] = 0
            p /= p.sum()
            x = rng.uniform(-2, 2, 5)
            actual, tilt, logit = jc.certainty_equivalent(p, x, eta)
            reference = decimal_ce(p, x, eta)
            raised, _, _ = jc.certainty_equivalent(p, x + rng.uniform(0, .01, 5), eta)
            shift = .137
            shifted = jc.certainty_equivalent(p, x + shift, eta)[0]
            checks = {"decimal_error": abs(float(actual) - reference),
                      "translation_error": abs(float(shifted - actual) - shift),
                      "tilted_mass_error": abs(float(tilt.sum()) - 1),
                      "logit_sum_error": abs(float(logit.sum())),
                      "monotonicity_violation": max(0, float(actual - raised)),
                      "lipschitz_violation": max(0, float(raised - actual) - .01),
                      "unsupported_tilt": float(tilt[index % 5])}
            if max(checks.values()) > 3e-12:
                raise ArithmeticError(f"CE verification failed: {eta}, {checks}")
            rows.append({"eta": eta, "case": index, "checks": checks})
    # An unsupported large negative value must never overflow or gain mass.
    p, x, eta = [0., 1e-100, 1.], [-1e6, -100., 100.], 1000.
    value, tilt, _ = jc.certainty_equivalent(p, x, eta)
    if abs(float(value) - decimal_ce(p, x, eta)) > 3e-12 or tilt[0] != 0:
        raise ArithmeticError("Extreme supported-minimum check failed")
    rejected = []
    for p, x, eta in (([.3, .3], [0, 1], 1), ([-.1, 1.1], [0, 1], 1),
                      ([.5, .5], [0, float("nan")], 1), ([.5, .5], [0, 1], -1),
                      ([.5, .5], [-1e308, 1e308], 1e-308)):
        try:
            jc.certainty_equivalent(p, x, eta)
        except ValueError:
            rejected.append(True)
        else:
            raise ArithmeticError("Invalid CE domain accepted")
    protocol = json.loads((ROOT / "PROTOCOL.json").read_text())
    p = json.loads((ROOT.parent / "LEARNING_PROTOCOL.json").read_text())
    env = jc.attach_preferences(jc.base.environment(p, 2, 202612185), protocol, p["horizon"])
    policies = jc.baselines(env, p)
    oracle = jc.evaluate(policies["exact_recursive_bellman"], env)[0][:, -1, 0]
    uniform = policies["uniform_including_emit"]
    checked = jc.measure(uniform, env, p, oracle)
    if abs(checked["means"]["physical_work"] - 3.3616) > 1e-13:
        raise ArithmeticError("Uniform-policy work identity failed")
    try:
        jc.measure(uniform, env, {**p, "modeled_budget": 4}, oracle)
    except ArithmeticError as error:
        if "pathwise budget" not in str(error):
            raise
    else:
        raise ArithmeticError("Mean-feasible but pathwise-infeasible policy was accepted")
    return {"passed": True, "decimal_cases": rows, "extreme_case_passed": True,
            "invalid_domain_rejections": len(rejected), "pathwise_budget_rejection": True,
            "budget_negative_control": {"mean_work": 3.3616, "cap": 4, "violation_probability": .4096}}


if __name__ == "__main__":
    result = numerical_checks()
    print(json.dumps({"passed": result["passed"], "decimal_cases": len(result["decimal_cases"]),
                      "maximum_decimal_error": max(r["checks"]["decimal_error"] for r in result["decimal_cases"])}))
