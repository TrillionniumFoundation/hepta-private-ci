"""Local covariance propagation and GLS of disjoint event-prefix candidates.

Only independent additive label noise is modeled; known inputs are held exact.
Covariance symmetry/PSD checks use 32 * dimension * machine epsilon relative
tolerance. Fusion rejects eigenvalues at that numerical rank threshold, without
ridge or pseudoinverse. Independent group noise is an external assumption.
Covariances are first-order local estimates with unknown, selection-dependent bias.
"""

import importlib.util
from pathlib import Path
import time

import numpy as np

identifier_spec = importlib.util.spec_from_file_location(
    "_noise_event_identifier", Path(__file__).resolve().parent.parent / "qvi_dynamic_event_id_v1/event_identifier.py")
event_identifier = importlib.util.module_from_spec(identifier_spec)
identifier_spec.loader.exec_module(event_identifier)


def _array(value, name):
    array = np.asarray(value)
    if array.dtype.kind not in "fiu":
        raise ValueError(name + " must contain real numeric values")
    array = array.astype(float, copy=True)
    if not np.isfinite(array).all():
        raise ValueError(name + " must be finite")
    return array


def _covariance(value, dimension, name, positive=False):
    matrix = _array(value, name)
    if dimension < 1 or matrix.shape != (dimension, dimension):
        raise ValueError(name + " has an invalid square shape")
    magnitude = float(np.max(np.abs(matrix))) or 1.
    normalized = matrix / magnitude
    tolerance = 32 * dimension * np.finfo(float).eps
    if np.max(np.abs(normalized - normalized.T)) > tolerance:
        raise ValueError(name + " must be symmetric")
    normalized = (normalized + normalized.T) / 2
    eigenvalues = np.linalg.eigvalsh(normalized)
    if eigenvalues[0] < -tolerance:
        raise ValueError(name + " must be positive semidefinite")
    if positive and eigenvalues[0] <= tolerance:
        raise ValueError(name + " is singular or numerically unidentifiable")
    return normalized * magnitude, eigenvalues


def propagated_covariance(jacobian, label_covariance):
    """Return J Sigma J.T for a finite nonempty (parameters, labels) Jacobian.

    label_covariance is a nonnegative scalar VARIANCE, a variance vector of
    length labels, or a symmetric PSD (labels, labels) covariance matrix.
    PSD inputs and singular outputs, including zero variance, are valid here;
    fusion separately rejects singular parameter covariance. No noise is drawn.
    """
    jacobian = _array(jacobian, "jacobian")
    if jacobian.ndim != 2 or min(jacobian.shape) < 1:
        raise ValueError("jacobian must be a nonempty matrix")
    label_count = jacobian.shape[1]
    label_covariance = _array(label_covariance, "label_covariance")
    if label_covariance.ndim == 0:
        if label_covariance < 0:
            raise ValueError("label variance must be nonnegative")
        label_covariance = np.eye(label_count) * label_covariance
    elif label_covariance.ndim == 1:
        if label_covariance.shape != (label_count,) or np.any(label_covariance < 0):
            raise ValueError("label variances must be nonnegative with length labels")
        label_covariance = np.diag(label_covariance)
    label_covariance, _eigenvalues = _covariance(label_covariance, label_count, "label_covariance")
    with np.errstate(over="raise", invalid="raise"):
        covariance = jacobian @ label_covariance @ jacobian.T
    return _covariance(covariance, jacobian.shape[0], "propagated covariance")[0]


def fuse_independent_candidates(parameters, covariances, parameter_scales):
    """GLS for independent estimates of one common parameter vector.

    Require shapes (count, dimension), (count, dimension, dimension), and
    (dimension,), count >= 1, positive scales, and positive definite scaled
    covariances. Return parameters, covariance, and condition_diagnostics.
    Linear solves operate in scaled coordinates; no bounds or bias are inferred.
    """
    parameters = _array(parameters, "parameters")
    covariances = _array(covariances, "covariances")
    scales = _array(parameter_scales, "parameter_scales")
    if parameters.ndim != 2 or min(parameters.shape) < 1:
        raise ValueError("parameters must be a nonempty candidate matrix")
    candidate_count, dimension = parameters.shape
    if covariances.shape != (candidate_count, dimension, dimension):
        raise ValueError("covariances must have shape (count, dimension, dimension)")
    if scales.shape != (dimension,) or np.any(scales <= 0):
        raise ValueError("parameter_scales must be positive with length dimension")
    identity = np.eye(dimension)
    information, weighted_parameters = np.zeros_like(identity), np.zeros(dimension)
    conditions = []
    linear_solves = 0
    try:
        with np.errstate(over="raise", divide="raise", invalid="raise"):
            scaled_parameters = parameters / scales
            scaled_covariances = covariances / scales[None, :, None] / scales[None, None, :]
            for estimate, covariance in zip(scaled_parameters, scaled_covariances):
                covariance, eigenvalues = _covariance(covariance, dimension, "scaled covariance", positive=True)
                conditions.append(float(eigenvalues[-1] / eigenvalues[0]))
                linear_solves += 1
                precision = np.linalg.solve(covariance, identity)
                information += precision
                weighted_parameters += precision @ estimate
            information, eigenvalues = _covariance(information, dimension, "scaled information", positive=True)
            linear_solves += 1
            fused_parameters = np.linalg.solve(information, weighted_parameters) * scales
            linear_solves += 1
            fused_covariance = np.linalg.solve(information, identity) * scales[:, None] * scales[None, :]
        return {"parameters": _array(fused_parameters, "fused parameters"),
                "covariance": _covariance(fused_covariance, dimension, "fused covariance")[0],
                "condition_diagnostics": {"scaled_covariance_conditions": conditions,
                    "scaled_information_condition": float(eigenvalues[-1] / eigenvalues[0]),
                    "parameter_scales": scales, "linear_solves": linear_solves}}
    except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
        error.linear_solves = linear_solves
        raise


def pairwise_prefix_candidates(known_config, observations, parameter_bounds, noise_std):
    """Identify adjacent disjoint pairs from 4..64 (even) observed trajectories.

    Each observation has exactly u,x0,b0,target. noise_std is a finite positive
    scalar STANDARD DEVIATION; independent group/label noise is assumed externally.
    Bounds (5,2) supply parameter scales via their widths. Invalid API inputs
    raise ValueError; group failures retain original evidence and counters.
    Exact prefix consistency is diagnostic only; failure is expected under noise.
    Identifier domain checks stay strict; bounds/domain rejection can induce
    selection bias. Local covariance gives no finite-noise guarantee.
    A single survivor is allowed (accepted_count == 1), with no automatic adoption.
    Full replay remains external; no teacher or heldout data are accessed here.
    """
    started = time.perf_counter()
    if not isinstance(observations, (list, tuple)) or not 4 <= len(observations) <= 64 or len(observations) % 2:
        raise ValueError("observations require an even trajectory count from 4 to 64")
    if any(not isinstance(row, dict) or set(row) != {"u", "x0", "b0", "target"} for row in observations):
        raise ValueError("observations admit exactly u,x0,b0,target")
    bounds = _array(parameter_bounds, "parameter_bounds")
    if bounds.shape != (5, 2) or np.any(bounds[:, 0] >= bounds[:, 1]):
        raise ValueError("parameter_bounds must contain five finite ordered intervals")
    standard_deviation = _array(noise_std, "noise_std")
    if standard_deviation.ndim != 0 or standard_deviation <= 0:
        raise ValueError("noise_std must be a strictly positive scalar standard deviation")
    with np.errstate(over="ignore", under="ignore"):
        variance = float(standard_deviation * standard_deviation)
        scales = _array(bounds[:, 1] - bounds[:, 0], "bound widths")
    if not np.isfinite(variance) or variance <= 0 or np.any(scales <= 0):
        raise ValueError("noise variance and bound widths must be representable and positive")
    result = {"status": "rejected", "parameters": None, "covariance": None,
        "candidate_count": len(observations) // 2, "accepted_count": 0, "groups": [], "rejections": [],
        "condition_diagnostics": None, "identifier_wall_seconds": 0.,
        "counts": {"identifier_calls": 0, "covariance_propagations": 0, "fusion_calls": 0, "gls_linear_solves": 0},
        "parameter_order": event_identifier.PARAMETER_ORDER, "label_noise_variance": variance,
        "covariance_scope": "first_order_local_only", "bias": "unknown",
        "finite_noise_guarantee": False, "automatic_adoption_allowed": False,
        "exact_prefix_consistency_scope": "Diagnostic only; failure expected under measurement noise.",
        "selection_bias": "Domain/bounds/rank rejection can induce selection bias; unquantified and uncorrected.",
        "noise_assumption": "Independent group/label errors and equal variance assumed externally; known inputs exact.",
        "validation_scope": "Complete train and heldout forward replay required and separately charged."}
    accepted_parameters, accepted_covariances = [], []
    for offset in range(0, len(observations), 2):
        group_started = time.perf_counter()
        group = {"observation_indices": [offset, offset + 1], "status": "rejected"}
        result["counts"]["identifier_calls"] += 1
        try:
            evidence = event_identifier.identify(known_config, observations[offset:offset + 2], parameter_bounds=bounds)
            group.update(identifier_evidence=evidence, prefix_consistency_passed=evidence.get("prefix_consistency_passed"))
            if evidence.get("status") != "candidate":
                raise ValueError("identifier_status_must_be_candidate")
            estimate = _array(evidence["parameters"], "candidate parameters")
            jacobian = _array(evidence["observation_jacobian"], "observation_jacobian")
            if estimate.shape != (5,) or jacobian.shape != (5, 8):
                raise ValueError("each pair must return parameters (5,) and Jacobian (5,8)")
            if np.any(estimate < bounds[:, 0]) or np.any(estimate > bounds[:, 1]):
                raise ValueError("candidate leaves parameter_bounds")
            result["counts"]["covariance_propagations"] += 1
            covariance = propagated_covariance(jacobian, variance)
            group.update(parameters=estimate, covariance=covariance)
            with np.errstate(over="raise", divide="raise", invalid="raise"):
                _matrix, eigenvalues = _covariance(covariance / scales[:, None] / scales[None, :],
                                                   5, "scaled group covariance", positive=True)
            group.update(status="candidate", scaled_covariance_condition=float(eigenvalues[-1] / eigenvalues[0]))
            accepted_parameters.append(estimate)
            accepted_covariances.append(covariance)
        except event_identifier.IdentificationRejected as error:
            group.update(code=error.code, reason=str(error), identifier_evidence=error.evidence)
        except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
            group.update(code="candidate_rejected", reason=str(error))
        evidence = group.get("identifier_evidence", {})
        group["counts"] = dict(evidence.get("counts", {}))
        for counter, amount in group["counts"].items():
            result["counts"][counter] = result["counts"].get(counter, 0) + amount
        result["identifier_wall_seconds"] += evidence.get("wall_seconds", 0.)
        group["wall_seconds"] = time.perf_counter() - group_started
        result["groups"].append(group)
        if group["status"] == "rejected":
            result["rejections"].append(group)
    result["accepted_count"] = len(accepted_parameters)
    if accepted_parameters:
        result["counts"]["fusion_calls"] += 1
        fused = None
        try:
            fused = fuse_independent_candidates(accepted_parameters, accepted_covariances, scales)
            result["condition_diagnostics"] = fused["condition_diagnostics"]
            result["counts"]["gls_linear_solves"] = fused["condition_diagnostics"]["linear_solves"]
            if np.any(fused["parameters"] < bounds[:, 0]) or np.any(fused["parameters"] > bounds[:, 1]):
                raise ValueError("fused candidate leaves parameter_bounds; no clipping")
            result.update(fused, status="candidate")
        except (ValueError, ArithmeticError, np.linalg.LinAlgError) as error:
            result.update(code="fusion_rejected", reason=str(error))
            result["counts"]["gls_linear_solves"] = getattr(error, "linear_solves", result["counts"]["gls_linear_solves"])
            result["rejections"].append({"stage": "fusion", "code": "fusion_rejected", "reason": str(error),
                                         "fusion_evidence": fused})
    else:
        result.update(code="no_qualified_groups", reason="Every prefix group was rejected")
    result["wall_seconds"] = time.perf_counter() - started
    return result
