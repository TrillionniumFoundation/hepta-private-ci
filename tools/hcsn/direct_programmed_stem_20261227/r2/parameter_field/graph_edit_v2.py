"""Explicit block-metric editing with exact trust checks on published weights.

The solve is bounded FP64 construction. Trust and post-materialization residual
checks interpret the supplied and returned binary64 values as exact rationals.
"""
from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
import math

import numpy as np

from .graph_edit import Shard, graph_metric, identity, matrix


PROFILE = {
    "schema": "hepta.hcsn.parameter-field-graph-edit.v2",
    "endpoint_absolute_tolerance_after_original_row_scaling": 2e-11,
    "endpoint_relative_target_tolerance": 2e-12,
    "scaled_schur_residual_relative_tolerance": 2e-11,
    "stationarity_componentwise_relative_tolerance": 2e-11,
    "rank_rule": "lambda > eps * max(active_rows, coordinates) * lambda_max",
    "rank_scope": "retained spectrum of the row-scaled whitened Schur operator; not a proof of exact rank",
    "trust_rule": "exact rational quadratic form of final stored theta minus stored prior <= exact radius squared",
    "representable_single_coordinate_equalities": "materialize exact declared value before every final gate",
}


def rational(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def decimal(value, *, sqrt=False):
    with localcontext() as context:
        context.prec = 64
        number = Decimal(value.numerator) / Decimal(value.denominator)
        return str(number.sqrt() if sqrt else number)


def float_or_none(value):
    try:
        result = float(value)
    except OverflowError:
        return None
    return result if math.isfinite(result) and (result != 0 or value == 0) else None


def exact_rows(array):
    return [[F(float(value)) for value in row] for row in array]


def solve(shards, target, *, trust_radius):
    """Return a bounded approximate KKT solution only after exact trust gating.

    M=L L.T; z=L.T delta; B=A L^-T. Each original boundary row and then
    each whitened row is scaled before forming the bounded Schur operator.
    A numeric-range rejection does not assert mathematical incompatibility.
    """
    if (not isinstance(shards, (tuple, list)) or not 1 <= len(shards) <= 16
            or any(not isinstance(shard, Shard) for shard in shards)):
        raise ValueError("one to sixteen explicit shards required")
    if (type(trust_radius) not in (int, float) or not np.isfinite(trust_radius)
            or not 0 < trust_radius <= 1e6):
        raise ValueError("positive bounded trust radius required")
    ordered = sorted(shards, key=lambda shard: shard.owner)
    owners = [shard.owner for shard in ordered]
    if len(set(owners)) != len(owners):
        raise ValueError("each owner must occur exactly once")
    coordinates = [i for shard in ordered for i in shard.coordinates]
    dimension = len(coordinates)
    if sorted(coordinates) != list(range(dimension)) or dimension > 256:
        raise ValueError("coordinates must be covered exactly once without gaps")
    if len({shard.coordinate_contract for shard in ordered}) != 1:
        raise ValueError("coordinate contracts differ")
    b = matrix(target, "target")
    n = ordered[0].boundary.shape[0]
    if b.shape != (n, 1) or any(shard.boundary.shape[0] != n for shard in ordered):
        raise ValueError("shared boundary dimensions differ")
    report = dict(PROFILE, accepted=False, owners=owners, total_parameters=dimension,
                  boundary_rows=n, optimizer_steps=0, model_gradient_evaluations=0,
                  inferred_unseen_semantics=False, network_protocol_implemented=False,
                  input_identity=identity(dict(profile=PROFILE,
                      shards=[shard.payload() for shard in ordered],
                      target=b.tolist(), trust_radius=trust_radius)))
    original_scale = np.maximum.reduce([np.max(np.abs(shard.boundary), axis=1)
                                        for shard in ordered])
    active = np.flatnonzero(original_scale > 0)
    zero = np.flatnonzero(original_scale == 0)
    report.update(active_rows=active.tolist(), zero_rows=zero.tolist(),
                  original_row_scales=original_scale.tolist())
    if any(b[row, 0] != 0 for row in zero):
        report["reason"] = "exactly_incompatible_zero_boundary"
        return None, report

    boundaries = [exact_rows(shard.boundary) for shard in ordered]
    metrics = [exact_rows(shard.metric) for shard in ordered]
    priors = [[F(float(x)) for x in shard.prior[:, 0]] for shard in ordered]
    targets = [F(float(x)) for x in b[:, 0]]
    anchors = {}
    for row in active:
        entries = [(block, j, boundary[row][j])
                   for block, boundary in enumerate(boundaries)
                   for j in range(len(boundary[row])) if boundary[row][j]]
        if len(entries) == 1:
            block, j, coefficient = entries[0]
            value = targets[row] / coefficient
            converted = float_or_none(value)
            if converted is not None and F(converted) == value:
                key = (block, j)
                if key in anchors and anchors[key] != value:
                    report["reason"] = "exactly_incompatible_coordinate_anchors"
                    return None, report
                anchors[key] = value
    report["exact_single_coordinate_anchors"] = [
        {"coordinate": ordered[block].coordinates[j], "value_exact": rational(value)}
        for (block, j), value in sorted(anchors.items())]
    factors = [np.linalg.cholesky(shard.metric) for shard in ordered]
    dual_original = [F(0) for _ in range(n)]
    if len(active):
        whitened = [np.linalg.solve(factor,
                     (shard.boundary[active] / original_scale[active, None]).T).T
                    for shard, factor in zip(ordered, factors)]
        if any(not np.isfinite(value).all() for value in whitened):
            report["reason"] = "unsupported_whitening_range"
            return None, report
        white_scale = np.maximum.reduce([np.max(np.abs(value), axis=1) for value in whitened])
        if np.any(white_scale <= 0):
            report["reason"] = "unresolved_nonzero_whitened_row"
            return None, report
        normalized = [value / white_scale[:, None] for value in whitened]
        scales = [F(float(original_scale[row])) * F(float(white_scale[index]))
                  for index, row in enumerate(active)]
        residual = [targets[row] - sum(
            boundary[row][j] * prior[j]
            for boundary, prior in zip(boundaries, priors) for j in range(len(prior)))
            for row in active]
        exact_rhs = [value / scale for value, scale in zip(residual, scales)]
        rhs_values = [float_or_none(value) for value in exact_rhs]
        if any(value is None for value in rhs_values):
            report["reason"] = "unsupported_scaled_rhs_range"
            return None, report
        rhs = np.array(rhs_values)[:, None]
        gram = sum((value @ value.T for value in normalized),
                   start=np.zeros((len(active), len(active))))
        gram = (gram + gram.T) / 2
        values, vectors = np.linalg.eigh(gram)
        if not np.isfinite(values).all() or not np.isfinite(vectors).all():
            report["reason"] = "unsupported_scaled_schur_eigendecomposition"
            return None, report
        largest = float(np.max(values))
        cutoff = float(np.finfo(float).eps * max(len(active), dimension) * largest)
        if largest <= 0 or np.min(values) < -cutoff:
            report["reason"] = "unsupported_scaled_schur_spectrum"
            return None, report
        keep = values > cutoff
        dual = vectors[:, keep] @ ((vectors[:, keep].T @ rhs) / values[keep, None])
        if not np.isfinite(dual).all():
            report["reason"] = "unsupported_scaled_dual_range"
            return None, report
        dual_f = [F(float(value)) for value in dual[:, 0]]
        gram_f = exact_rows(gram)
        schur_error = max(abs(sum(row[j] * dual_f[j] for j in range(len(active))) - value)
                          for row, value in zip(gram_f, exact_rhs))
        rhs_scale = max(abs(value) for value in exact_rhs)
        compatible = schur_error <= F(PROFILE["scaled_schur_residual_relative_tolerance"]) * rhs_scale
        report.update(boundary_rank=int(keep.sum()), rank_cutoff=cutoff,
                      schur_eigenvalues=values.tolist(), whitened_row_scales=white_scale.tolist(),
                      scaled_rhs_exact=[rational(value) for value in exact_rhs],
                      scaled_dual=dual[:, 0].tolist(),
                      scaled_schur_residual_exact=rational(schur_error),
                      scaled_schur_rhs_scale_exact=rational(rhs_scale))
        if not compatible:
            report["reason"] = "boundary_outside_retained_numeric_range"
            return None, report
        deltas = [np.linalg.solve(factor.T, value.T @ dual)
                  for factor, value in zip(factors, normalized)]
        for row, value, scale in zip(active, dual_f, scales):
            dual_original[row] = value / scale
    else:
        deltas = [np.zeros_like(shard.prior) for shard in ordered]
        report.update(boundary_rank=0, rank_cutoff=0.0, schur_eigenvalues=[],
                      whitened_row_scales=[], scaled_rhs_exact=[], scaled_dual=[],
                      scaled_schur_residual_exact=rational(F(0)),
                      scaled_schur_rhs_scale_exact=rational(F(0)))

    materialized = [shard.prior + delta for shard, delta in zip(ordered, deltas)]
    for (block, j), value in anchors.items():
        materialized[block][j, 0] = (ordered[block].prior[j, 0]
                                   if priors[block][j] == value else float(value))
    if any(not np.isfinite(value).all() or np.max(np.abs(value)) > 1e8 for value in materialized):
        report["reason"] = "invalid_materialized_result"
        return None, report
    actual = [[F(float(value)) - old for value, old in zip(theta[:, 0], prior)]
              for theta, prior in zip(materialized, priors)]
    quadratic = sum(delta[i] * metric[i][j] * delta[j]
                    for metric, delta in zip(metrics, actual)
                    for i in range(len(delta)) for j in range(len(delta)))
    if quadratic < 0:
        report["reason"] = "negative_exact_materialized_quadratic"
        return None, report
    radius_squared = F(trust_radius) ** 2
    endpoint_errors = [abs(sum(boundary[row][j] * (prior[j] + delta[j])
                       for boundary, prior, delta in zip(boundaries, priors, actual)
                       for j in range(len(delta))) - targets[row]) for row in range(n)]
    endpoint_pass = all(endpoint_errors[row] / F(float(original_scale[row])) <=
        F(PROFILE["endpoint_absolute_tolerance_after_original_row_scaling"]) +
        F(PROFILE["endpoint_relative_target_tolerance"]) *
        abs(targets[row] / F(float(original_scale[row]))) for row in active)
    stationarity_ratios, stationarity_errors = [], []
    for boundary, metric, delta in zip(boundaries, metrics, actual):
        for j in range(len(delta)):
            left = [metric[j][k] * delta[k] for k in range(len(delta))]
            right = [boundary[row][j] * dual_original[row] for row in range(n)]
            error = abs(sum(left) - sum(right))
            scale = sum(abs(value) for value in left + right)
            stationarity_errors.append(error)
            stationarity_ratios.append(error / scale if scale else F(0))
    stationarity_ratio = max(stationarity_ratios)
    stationarity_pass = stationarity_ratio <= F(PROFILE["stationarity_componentwise_relative_tolerance"])
    result = np.empty((dimension, 1))
    for shard, value in zip(ordered, materialized):
        result[list(shard.coordinates)] = value
    norm_display = decimal(quadratic, sqrt=True)
    norm_float = float(norm_display)
    if not math.isfinite(norm_float) or (norm_float == 0 and quadratic != 0):
        norm_float = None
    report.update(metric_norm=norm_float, metric_norm_decimal=norm_display,
                  metric_norm_squared_exact=rational(quadratic),
                  trust_radius_squared_exact=rational(radius_squared),
                  exact_materialized_trust_pass=quadratic <= radius_squared,
                  materialized_endpoint_pass=endpoint_pass,
                  endpoint_max_error_decimal=decimal(max(endpoint_errors)),
                  endpoint_errors_exact=[rational(value) for value in endpoint_errors],
                  materialized_stationarity_pass=stationarity_pass,
                  stationarity_max_error_decimal=decimal(max(stationarity_errors)),
                  stationarity_max_relative_error_exact=rational(stationarity_ratio),
                  original_dual_exact=[rational(value) for value in dual_original],
                  weight_sha256=hashlib.sha256(result.astype("<f8").tobytes()).hexdigest())
    if quadratic > radius_squared:
        report["reason"] = "exact_materialized_trust_radius"
    elif not endpoint_pass:
        report["reason"] = "materialized_endpoint_tolerance"
    elif not stationarity_pass:
        report["reason"] = "materialized_stationarity_tolerance"
    else:
        report.update(accepted=True, reason="accepted_with_exact_trust_and_declared_numeric_tolerances")
        return np.frombuffer(result.tobytes(), dtype=np.float64).reshape(result.shape), report
    return None, report
