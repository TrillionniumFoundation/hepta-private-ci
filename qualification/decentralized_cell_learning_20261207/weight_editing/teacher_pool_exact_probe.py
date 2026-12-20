"""Exact enumeration of sampled teacher targets through a fixed ridge head.

The estimator uses a routed-teacher control variate, following the sampling
principle in VISTA (arXiv:2612.07534v1); the fixed-head linearity calculation
is an algebraic extension, not a reproduction of its language-model results.
"""
from fractions import Fraction as F
from pathlib import Path
from hashlib import sha256
import json


def transpose(a):
    return [list(row) for row in zip(*a)]


def mm(a, b):
    return [[sum((x * y for x, y in zip(row, col)), F(0)) for col in zip(*b)] for row in a]


def add(a, b, scale=F(1)):
    return [[x + scale * y for x, y in zip(ar, br)] for ar, br in zip(a, b)]


def solve(a, b):
    n, m = len(a), len(b[0])
    work = [ar[:] + br[:] for ar, br in zip(a, b)]
    for j in range(n):
        pivot = next(i for i in range(j, n) if work[i][j])
        work[j], work[pivot] = work[pivot], work[j]
        factor = work[j][j]
        work[j] = [v / factor for v in work[j]]
        for i in range(n):
            if i != j:
                factor = work[i][j]
                work[i] = [u - factor * v for u, v in zip(work[i], work[j])]
    return [row[n:n + m] for row in work]


def sqnorm(a):
    return sum((v * v for row in a for v in row), F(0))


def nearest_away(x):
    sign = 1 if x >= 0 else -1
    x = abs(x)
    return F(sign * ((2 * x.numerator + x.denominator) // (2 * x.denominator)))


def main():
    z = [[F(v) for v in row] for row in ((1, -1, 0), (1, 0, -1), (1, 1, 0), (1, 0, 1))]
    labels = ((0, 0, 1, 1), (1, 1, 0, 0), (0, 1, 0, 1))
    teachers = [[[F(int(a == j)) for j in range(2)] for a in actions] for actions in labels]
    routed, t1, t2 = teachers
    mix, p, rho, proposal = F(1, 2), F(1, 4), (F(3, 4), F(1, 4)), (F(1, 2), F(1, 2))
    residuals = [add(t, routed, -1) for t in (t1, t2)]
    target = routed
    for weight, residual in zip(rho, residuals):
        target = add(target, residual, mix * weight)
    outcomes = [(1 - p, routed)] + [
        (p * q, add(routed, residual, mix * r / (p * q)))
        for q, r, residual in zip(proposal, rho, residuals)]
    assert sum(prob for prob, _ in outcomes) == 1
    zt = transpose(z)
    ridge = F(1, 2)
    gram = mm(zt, z)
    for i in range(len(gram)):
        gram[i][i] += ridge
    fit = lambda y: solve(gram, mm(zt, y))
    target_w = fit(target)
    mean_y = [[F(0)] * 2 for _ in z]
    mean_w = [[F(0)] * 2 for _ in target_w]
    mean_clipped_w = [[F(0)] * 2 for _ in target_w]
    mean_q24_w = [[F(0)] * 2 for _ in target_w]
    models = []
    qscale = 1 << 24
    for prob, y in outcomes:
        w = fit(y)
        mean_y = add(mean_y, y, prob)
        mean_w = add(mean_w, w, prob)
        clipped_y = [[max(F(0), min(F(1), v)) for v in row] for row in y]
        mean_clipped_w = add(mean_clipped_w, fit(clipped_y), prob)
        rounded_w = [[nearest_away(v * qscale) / qscale for v in row] for row in w]
        mean_q24_w = add(mean_q24_w, rounded_w, prob)
        models.append({"probability": prob, "target": y, "weights": w,
                       "has_negative_pseudotarget": any(v < 0 for row in y for v in row)})
    assert mean_y == target and mean_w == target_w
    clipping_bias = sqnorm(add(mean_clipped_w, target_w, -1))
    assert clipping_bias > 0
    variance = sum((prob * sqnorm(mm(z, add(fit(y), target_w, -1))) for prob, y in outcomes), F(0))
    assert variance > 0
    def objective(w):
        return sqnorm(add(mm(z, w), target, -1)) + ridge * sqnorm(w)
    mean_objective = sum((prob * objective(fit(y)) for prob, y in outcomes), F(0))
    expected_excess = mean_objective - objective(target_w)
    exact_variance_penalty = variance + ridge * sum((prob * sqnorm(add(fit(y), target_w, -1)) for prob, y in outcomes), F(0))
    assert expected_excess == exact_variance_penalty > 0
    quantization_bias = sqnorm(add(mean_q24_w, target_w, -1))
    assert quantization_bias > 0
    query_variance_curve = []
    for rate in (F(1, 8), F(1, 4), F(1, 2), F(1)):
        alternatives = [(1 - rate, routed)] + [
            (rate * q, add(routed, residual, mix * r / (rate * q)))
            for q, r, residual in zip(proposal, rho, residuals)]
        excess = sum((prob * objective(fit(y)) for prob, y in alternatives), F(0)) - objective(target_w)
        query_variance_curve.append({"query_probability": rate, "expected_queries": 1 + rate,
                                     "expected_objective_excess": excess})
    # Retain the first development control: all sampled teacher differences
    # that clipping alters lie in ker(Z^T), so THIS control has zero weight bias.
    # Clipping can introduce bias; it is not guaranteed to do so in every design.
    control_labels = ((0, 1, 0, 1), (1, 0, 1, 0), (0, 0, 1, 1))
    controls = [[[F(int(a == j)) for j in range(2)] for a in actions] for actions in control_labels]
    control_target = controls[0]
    control_clipped_mean = [[F(0)] * 2 for _ in target_w]
    control_outcomes = [(1 - p, controls[0])]
    for teacher, r, q in zip(controls[1:], rho, proposal):
        residual = add(teacher, controls[0], -1)
        control_target = add(control_target, residual, mix * r)
        control_outcomes.append((p * q, add(controls[0], residual, mix * r / (p * q))))
    for prob, y in control_outcomes:
        control_clipped_mean = add(control_clipped_mean, fit([[max(F(0), min(F(1), v)) for v in row] for row in y]), prob)
    control_clipping_bias = sqnorm(add(control_clipped_mean, fit(control_target), -1))
    assert control_clipping_bias == 0
    # Unbiased scores need not yield unbiased/retained argmax decisions.
    # A strict example: score difference -1 w.p. .9 and +11 w.p. .1 has mean +.2.
    assert F(9, 10) * (-1) + F(1, 10) * 11 == F(1, 5)
    result = {"schema": "fixed-ridge-teacher-pool-exact-probe-v1",
              "primary_sampling_reference": "https://arxiv.org/html/2612.07534v1",
              "paper_status": "preprint; submitted 2026-12-04; not a peer-reviewed result here",
              "conditions": ["fixed features, samples, lambda and prior",
                             "predictable proposal with positive support on every nonzero correction",
                             "sampling randomization independent of current unobserved teacher response conditional on history",
                             "no clipping, rejection-based reselection, or Q24 rounding in the unbiased-weight statement"],
              "Z": z, "ridge_lambda": ridge, "teacher_mixing_mass": mix,
              "auxiliary_query_probability": p, "auxiliary_weights": rho, "proposal": proposal,
              "expected_teacher_queries": 1 + p, "exact_pool_teacher_queries": 3,
              "target": target, "outcomes": models, "expected_target": mean_y,
              "exact_pool_weights": target_w, "expected_unquantized_weights": mean_w,
              "target_and_weight_expectation_exactly_equal": True,
              "clipped_target_weight_bias_squared": clipping_bias,
              "q24_weight_expectation_bias_squared": quantization_bias,
              "expected_fixed_pool_objective_excess": expected_excess,
              "prediction_variance_squared": variance,
              "query_variance_curve": query_variance_curve,
              "development_nullspace_control_clipping_bias_squared": control_clipping_bias,
              "argmax_counterexample": {"score_difference_values": [-1, 11],
                                        "probabilities": [F(9, 10), F(1, 10)],
                                        "mean_difference": F(1, 5),
                                        "positive_mean_but_negative_action_probability": F(9, 10)},
              "empirical_model_training_executed": False,
              "native_action_only_onehot_profile_compatible": False,
              "profile_reason": "unbiased sampled pseudo-targets can be negative; onehot contract must not be bypassed",
              "source_sha256": sha256(Path(__file__).read_bytes()).hexdigest()}
    def encode(v):
        if isinstance(v, F):
            return {"numerator": str(v.numerator), "denominator": str(v.denominator), "approx": float(v)}
        raise TypeError(type(v).__name__)
    output = Path(__file__).with_name("teacher_pool_exact_results.json")
    output.write_text(json.dumps(result, default=encode, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"result": str(output), "exact_weight_equality": True,
                      "expected_queries": float(1+p), "clipping_bias_squared": float(clipping_bias),
                      "expected_objective_excess": float(expected_excess),
                      "q24_expectation_bias_squared": float(quantization_bias)}))


if __name__ == "__main__":
    main()
