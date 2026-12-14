"""Identify physical couplings and rates from observed SSPRK3 stage states.

The boundary table, amplitude, and exogenous receiver noise are known. No
derivatives or teacher parameters enter the fitting interface. All three
actual RK evaluation states and the next state are required observations.
This is conditional operator identification, not partially observed task
training. The two rate regressions precede one multi-output linear solve.
"""

import hashlib
from pathlib import Path
import sys

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import smooth_receiver


RECEIVER_SHA = "86d9ec6035fac70c15b773a1a5b4718af96306f6bc63d1c040bbce05e08f4152"
if hashlib.sha256(Path(smooth_receiver.__file__).read_bytes()).hexdigest() != RECEIVER_SHA:
    raise ValueError("frozen receiver dependency changed")
RK_WEIGHTS = np.array([1 / 6, 1 / 6, 2 / 3], dtype=np.float64)


def average_stages(values, dt):
    """The three RHS evaluation stages, never the Euler substage endpoints."""
    return dt * np.einsum("s,msn->mn", RK_WEIGHTS, values)


def scalar_rate(design, target, name):
    q, y = design.ravel(), target.ravel()
    excitation = float(q @ q)
    if excitation <= 1e-24 or not np.isfinite(excitation):
        raise ValueError(name + " is not excited")
    estimate = float((q @ y) / excitation)
    residual = y - estimate * q
    return estimate, {"design_squared_norm": excitation,
                      "max_absolute_residual": float(np.max(np.abs(residual))),
                      "residual_l2": float(np.linalg.norm(residual)),
                      "target_l2": float(np.linalg.norm(y))}


def identify(stages, following, drives, amplitude, noise=0., dt=1 / 128,
             max_condition=1e8, replay_tolerance=1e-8):
    """Recover eta, alpha=eta*kappa, and every physical W entry.

    stages: (observations, 3, 4*cells), in RHS order (state, first, second).
    following: (observations, 4*cells), with observed x/h/z/w coordinates.
    drives: (observations, cells), held fixed during each recorded step.
    Returns a fresh model description only after domain and rank checks.
    No clipping, parameter projection, or teacher-value fallback is used.
    """
    stages, following, drives = (np.asarray(a) for a in (stages, following, drives))
    if any(a.dtype != np.float64 or not np.isfinite(a).all()
           for a in (stages, following, drives)):
        raise ValueError("finite binary64 observations required")
    if (stages.ndim != 3 or stages.shape[1] != 3 or stages.shape[0] == 0
            or stages.shape[2] == 0 or stages.shape[2] % 4
            or following.shape != (stages.shape[0], stages.shape[2])):
        raise ValueError("actual stage and following-state shapes required")
    cells = stages.shape[2] // 4
    if drives.shape != (stages.shape[0], cells):
        raise ValueError("one known held drive per transition and cell required")
    if (not np.isfinite(dt) or not 0 < dt <= 1 / 128
            or not np.isfinite(max_condition) or max_condition < 1
            or not np.isfinite(replay_tolerance) or replay_tolerance <= 0):
        raise ValueError("positive qualified step and condition limit required")
    if not np.isfinite(amplitude) or not .0003 <= amplitude <= .00049:
        raise ValueError("known positive amplitude outside declared box")
    flow = smooth_receiver.SmoothNoisyFlow(np.zeros((cells, cells)), noise)
    calibration = np.array([0., .7, amplitude, 2.], dtype=np.float64)
    for state in (stages[:, 0], stages[:, 1], stages[:, 2], following):
        flow.validate(state, calibration)
    if np.any(np.abs(drives) > .05):
        raise ValueError("known input outside its declared bound")
    x, z, w = stages[..., 0::4], stages[..., 2::4], stages[..., 3::4]
    received = np.stack([flow.wire_details(stages[:, j], calibration)["received"]
                         for j in range(3)], axis=1)
    z_design = average_stages(2 * x - z, dt)
    eta, eta_info = scalar_rate(z_design, following[:, 2::4] - z[:, 0], "eta")
    w_design = average_stages(received - w, dt)
    alpha, alpha_info = scalar_rate(w_design, following[:, 3::4] - w[:, 0], "alpha")
    if not .3 <= eta <= 1.2:
        raise ValueError("identified eta outside declared box")
    ratio = alpha / eta
    if not np.isfinite(ratio) or not .5 <= ratio <= 3:
        raise ValueError("identified receiver ratio outside declared box")
    theta = np.array([0., eta, amplitude, ratio], dtype=np.float64)
    decoded = (ratio * received + (1 - ratio) * w) / 2
    features = average_stages(decoded, dt)
    uncoupled = np.stack([
        flow.base.rhs(flow.neural_state(stages[:, j]), theta[:3], drives)[:, 0::3]
        for j in range(3)
    ], axis=1)
    target = following[:, 0::4] - x[:, 0] - average_stages(uncoupled, dt)
    coefficients, _, rank, singular = np.linalg.lstsq(features, target, rcond=None)
    condition = float(singular[0] / singular[-1]) if singular[-1] > 0 else float("inf")
    if rank != cells or condition > max_condition:
        raise ValueError("coupling design is rank deficient or ill conditioned")
    physical_weights = coefficients.T
    row_norms = np.sum(np.abs(physical_weights), axis=1)
    if not np.isfinite(physical_weights).all() or np.any(row_norms > .5):
        raise ValueError("identified physical coupling exceeds invariant-domain budget")
    residual = target - features @ coefficients
    result = {
        "eta": eta, "alpha": alpha, "ratio": ratio, "amplitude": float(amplitude),
        "physical_weights": physical_weights,
        "diagnostics": {"observations": int(stages.shape[0]), "cells": cells,
                        "identified_parameters": cells * cells + 2,
                        "eta": eta_info, "alpha": alpha_info,
                        "design_rank": int(rank), "design_condition_2": condition,
                        "design_singular_values": singular.tolist(),
                        "maximum_row_absolute_sum": float(np.max(row_norms)),
                        "maximum_coupling_residual": float(np.max(np.abs(residual))),
                        "coupling_residual_frobenius": float(np.linalg.norm(residual)),
                        "inverse_evaluations": flow.inverse_evaluations,
                        "maximum_inverse_residual": flow.max_visited_inverse_residual,
                        "observed_bytes": stages.nbytes + following.nbytes + drives.nbytes,
                        "uses_parameter_jacobians": False,
                        "uses_reverse_bp": False},
    }
    candidate, candidate_theta = make_identified_flow(result, noise)
    replay, _, _, internal = candidate.step(stages[:, 0], candidate_theta, dt, drive=drives)
    recorded_replay = np.stack((internal[0], internal[1], internal[3]), axis=1)
    replay_error = max(float(np.max(np.abs(recorded_replay - stages))),
                       float(np.max(np.abs(replay - following))))
    result["diagnostics"]["all_stage_replay_maximum_error"] = replay_error
    result["diagnostics"]["all_stage_replay_tolerance"] = float(replay_tolerance)
    result["diagnostics"]["validation_inverse_evaluations"] = candidate.inverse_evaluations
    if replay_error > replay_tolerance:
        raise ValueError("identified operator does not reproduce observed RK stages")
    return result


def make_identified_flow(result, noise=0.):
    """Represent a physical W with fixed gain=.5, avoiding factor ambiguity."""
    weights = np.asarray(result["physical_weights"], dtype=np.float64)
    flow = smooth_receiver.SmoothNoisyFlow(2 * weights, noise)
    theta = np.array([.5, result["eta"], result["amplitude"], result["ratio"]],
                     dtype=np.float64)
    return flow, theta


def source_manifest():
    return {"identification_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "receiver_sha256": RECEIVER_SHA, **smooth_receiver.source_manifest()}
