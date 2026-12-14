"""Bounded Q24 router fit and independently accumulated native predictions."""

import math
import time
import warnings

import numpy as np

from native_inference_port import Q, action_contract_schema
from qualify_identity import head_digest


def ridge(rows, regularization):
    started = time.perf_counter_ns()
    q = np.asarray([[Q] + row["features_q24"] for row in rows], dtype=np.int64)
    if q.shape != (8, 3073) or np.any(np.abs(q.astype(object)) > Q):
        raise ValueError("frozen eight-row normalized design required")
    # Each dot has at most 3073 * 2^48 magnitude, strictly below signed i64.
    assert q.shape[1] * Q * Q < 2**63
    integer_gram = q @ q.T
    gram = integer_gram.astype(np.float64) / (Q * Q)
    x = q.astype(np.float64) / Q
    y = np.asarray([row["success"] for row in rows], dtype=np.float64)
    with warnings.catch_warnings(record=True) as observed:
        warnings.simplefilter("always")
        floating_gram = x @ x.T
        system = gram + regularization * np.eye(len(rows))
        alpha = np.linalg.solve(system, y)
    discrepancy = float(np.max(np.abs(floating_gram - gram)))
    # This separate accumulation avoids silently trusting a warned BLAS product.
    theta = np.asarray([[math.fsum(x[i, j] * alpha[i, a] for i in range(8))
                         for a in range(2)] for j in range(3073)])
    prediction = np.asarray([[math.fsum(x[i, j] * theta[j, a] for j in range(3073))
                              for a in range(2)] for i in range(8)])
    residual = prediction - y
    gradient = np.asarray([[math.fsum(x[i, j] * residual[i, a] for i in range(8))
                            + regularization * theta[j, a] for a in range(2)] for j in range(3073)])
    dual_residual = max(abs(math.fsum(system[i, j] * alpha[j, a] for j in range(8)) - y[i, a])
                        for i in range(8) for a in range(2))
    normal_residual = float(np.max(np.abs(gradient)))
    if (not np.isfinite(theta).all() or discrepancy > 1e-8 or dual_residual > 1e-8
            or normal_residual > 1e-8):
        raise ValueError("independent ridge checks failed")
    objective = math.fsum(float(v) ** 2 for v in residual.flat)
    objective += regularization * math.fsum(float(v) ** 2 for v in theta.flat)
    if np.max(np.abs(theta)) > 8:
        raise ValueError("native parameter bounds exceeded; no clipping allowed")
    quantized = (np.sign(theta) * np.floor(np.abs(theta) * Q + .5)).astype(np.int64)
    weights = np.zeros((4, 3072), dtype=np.int64)
    weights[:2] = quantized[1:].T
    bias = [int(quantized[0, 0]), int(quantized[0, 1]), 0, Q // 2]
    receipt = {"lambda": regularization, "rows": 8, "input_width": 3072,
               "gram_integer_max_abs": int(np.max(np.abs(integer_gram))),
               "floating_gram_max_abs_difference": discrepancy, "dual_residual_max_abs": dual_residual,
               "normal_residual_max_abs": normal_residual, "objective": objective,
               "max_abs_coefficient": float(np.max(np.abs(theta))), "warnings": [str(w.message) for w in observed],
               "solve_dimension": 8, "backward_calls": 0, "fit_wall_ns": time.perf_counter_ns() - started}
    return weights.reshape(-1).tolist(), bias, receipt


def numerical_head(cell, encoder, actions, weights, bias):
    value = {"cell_id": cell, "input_width": 3072, "action_width": actions,
             "weights_q24": weights, "bias_q24": bias, "abstain_threshold_q24": Q}
    if len(weights) != (actions + 2) * 3072 or len(bias) != actions + 2:
        raise ValueError("head shape differs")
    if any(type(v) is not int or abs(v) > 8 * Q for v in weights + bias):
        raise ValueError("head integer range differs")
    value["expected_head_digest"] = head_digest(value, 1, encoder)
    return value


def native_outputs(head, features):
    """CellHead V1 numerical contract; identity checks stay with the native owner.

    Mirror CellHeadV1::new/evaluate and SharedFeatureBatchV1 value bounds before
    arithmetic. Python's unbounded accumulator is exact here; the same bounded
    dimensions and Q24 values fit the native i128 accumulator. Bias enters before
    the single division, which truncates toward zero.
    """
    width = head["input_width"]
    actions = head["action_width"]
    if type(width) is not int or not 1 <= width <= 4096:
        raise ValueError("native input width differs")
    if type(actions) is not int or not 1 <= actions <= 16:
        raise ValueError("native action width differs")
    rows = actions + 2
    weights, biases = head["weights_q24"], head["bias_q24"]
    if len(weights) != rows * width or len(biases) != rows:
        raise ValueError("native parameter shape differs")
    if any(type(value) is not int or abs(value) > 8 * Q
           for vector in (weights, biases) for value in vector):
        raise ValueError("native parameter integer range differs")
    threshold = head["abstain_threshold_q24"]
    if type(threshold) is not int or not 0 <= threshold <= 8 * Q:
        raise ValueError("native uncertainty threshold range differs")
    if len(features) != width:
        raise ValueError("width differs")
    if any(type(value) is not int or abs(value) > 8 * Q for value in features):
        raise ValueError("native feature integer range differs")
    result = []
    for i, bias in enumerate(biases):
        total = bias * Q + sum(w * x for w, x in zip(weights[i * width:(i + 1) * width], features))
        value = total // Q if total >= 0 else -((-total) // Q)
        if abs(value) > 8 * Q:
            raise ValueError("native output range would fail")
        result.append(value)
    if result[-1] < 0:
        raise ValueError("native uncertainty output range would fail")
    return result[:actions], result[-1] > threshold


def select_route(logits, abstain, rule):
    if abstain:
        return None
    maximum = max(logits)
    winners = [i for i, value in enumerate(logits) if value == maximum]
    return winners[0] if rule == "first_maximum" or len(winners) == 1 else None


def profile(encoder, router, children, rule):
    if rule not in ("first_maximum", "strict_margin_1"):
        raise ValueError("unknown router selection rule")
    margin = 0 if rule == "first_maximum" else 1
    native_rule = "first_maximum" if rule == "first_maximum" else "minimum_margin"
    value = {"profile": "hepta.native.cell-circuit.v2", "encoder_digest": encoder,
             "generation": 1, "router": router, "branches": [
                 {"edge_id": "edge:expert-" + name, "head": head} for name, head in children],
             "abstain_edge": "edge:router-abstain", "input_schema": "hybrid-six-proposal512-q24-v1",
             "output_schema": action_contract_schema(tuple("ABCD"), native_rule, margin),
             "minimum_margin_q24": margin, "cases": []}
    if rule == "first_maximum":
        value["selection_rule"] = rule
    return value
