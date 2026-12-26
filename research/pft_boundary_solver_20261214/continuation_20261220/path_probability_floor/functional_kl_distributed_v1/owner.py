"""Four deterministic owner phases for a shared weighted target/calibration problem.

The owner sees only its registered feature columns and metric block. The fourth
phase evaluates the original gradient at the *received aggregate* displacements,
rather than reusing the ideal reduced displacement as if floating point were exact.
"""
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.linalg import solve_triangular

from contracts import (array_identity, decode, encode, file_digest, matrix,
                       packet_body, readonly, result, scalar)


@dataclass(frozen=True)
class OwnerBlock:
    shared: object
    owner_id: str
    hidden: np.ndarray
    calibration: np.ndarray
    protection: np.ndarray
    metric: np.ndarray
    cholesky: np.ndarray
    cholesky_sha256: str

    @property
    def joint(self):
        return np.vstack((self.hidden, self.calibration))

    def recheck(self):
        self.shared.recheck()
        if file_digest(Path(__file__)) != self.shared.identity["owner_source_sha256"]:
            raise ValueError("registered owner source changed")
        expected = self.shared.descriptor(self.owner_id)["arrays"]
        actual = {name: array_identity(value) for name, value in (
            ("H", self.hidden), ("R", self.calibration), ("P", self.protection), ("Q", self.metric))}
        if actual != expected or array_identity(self.cholesky)["sha256"] != self.cholesky_sha256:
            raise ValueError("owner input or derived Cholesky bytes changed")


@dataclass(frozen=True)
class ResidualState:
    owner_id: str
    problem_sha256: str
    phase2_receipt_sha256: str
    residual: np.ndarray
    residual_sha256: str


@dataclass(frozen=True)
class UpdateState:
    owner_id: str
    problem_sha256: str
    phase3_receipt_sha256: str
    update: np.ndarray
    update_sha256: str


def admit_owner(shared, owner_id, hidden, calibration, protection, metric):
    entry = shared.descriptor(owner_id)
    width = entry["feature_columns"][1] - entry["feature_columns"][0]
    h = matrix(hidden, "owner H", (shared.target_rows, width))
    r = matrix(calibration, "owner R", (shared.calibration_rows, width))
    p = matrix(protection, "owner P", (shared.protection_rows, width))
    q = matrix(metric, "owner Q", (width, width))
    if not np.array_equal(q, q.T):
        raise ValueError("v1 owner metric must be exactly symmetric; no averaging or jitter")
    chol = np.linalg.cholesky(q)
    owner = OwnerBlock(shared, owner_id, readonly(h), readonly(r), readonly(p),
                       readonly(q), readonly(chol), array_identity(chol)["sha256"])
    owner.recheck()
    return owner


def _request(owner, packet, phase, previous=None):
    owner.recheck()
    b = packet_body(packet, owner.shared, "request", owner.owner_id, phase)
    prior = None if previous is None else previous["sha256"]
    if previous is not None:
        old = packet_body(previous, owner.shared, "result", owner.owner_id, phase - 1)
        if old.get("complete") is not True:
            raise ValueError("previous owner phase did not complete")
    if b.get("previous_receipt_sha256") != prior:
        raise ValueError("owner request names a different predecessor")
    return b["payload"]


def phase1(owner, request_packet):
    payload = _request(owner, request_packet, 1)
    if payload:
        raise ValueError("phase1 has no numerical request payload")
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        white_m = solve_triangular(owner.cholesky, owner.joint.T, lower=True).T
        white_p = solve_triangular(owner.cholesky, owner.protection.T, lower=True).T
        a = white_p @ white_p.T
        d = white_m @ white_p.T
        trace = float(np.sum(white_m * white_m))
    owner.recheck()
    return result(owner.shared, owner.owner_id, 1, request_packet, None,
                  {"A": encode(a), "D": encode(d), "weighted_joint_trace": scalar(trace, "trace", nonnegative=True)})


def phase2(owner, request_packet, previous_receipt):
    payload = _request(owner, request_packet, 2, previous_receipt)
    shared = owner.shared
    b = decode(payload["B"], (shared.joint_rows, shared.protection_rows), "global B")
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        residual = owner.joint - b @ owner.protection
        white_c = solve_triangular(owner.cholesky, residual.T, lower=True).T
        white_p = solve_triangular(owner.cholesky, owner.protection.T, lower=True).T
        k = white_c @ white_c.T
        p_cross = white_p @ white_c.T
    residual_sha = array_identity(residual)["sha256"]
    owner.recheck()
    receipt = result(shared, owner.owner_id, 2, request_packet, previous_receipt["sha256"],
                     {"K": encode(k), "P_cross": encode(p_cross),
                      "residual_sha256": residual_sha, "projection_sha256": payload["projection_sha256"]})
    state = ResidualState(owner.owner_id, shared.identity_sha256, receipt["sha256"],
                          readonly(residual), residual_sha)
    return receipt, state


def phase3(owner, residual_state, request_packet, previous_receipt):
    payload = _request(owner, request_packet, 3, previous_receipt)
    shared = owner.shared
    previous = packet_body(previous_receipt, shared, "result", owner.owner_id, 2)
    if (residual_state.owner_id != owner.owner_id or residual_state.problem_sha256 != shared.identity_sha256
            or residual_state.phase2_receipt_sha256 != previous_receipt["sha256"]
            or residual_state.residual_sha256 != previous["payload"]["residual_sha256"]
            or array_identity(residual_state.residual)["sha256"] != residual_state.residual_sha256):
        raise ValueError("immutable local phase2 residual differs")
    coefficient = decode(payload["coefficient"], (shared.joint_rows, shared.columns), "pullback coefficient")
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        right = residual_state.residual.T @ coefficient
        first = solve_triangular(owner.cholesky, right, lower=True)
        update = solve_triangular(owner.cholesky.T, first, lower=False)
        mu = owner.joint @ update
        pu = owner.protection @ update
        white_update = owner.cholesky.T @ update
        energy = float(.5 * np.sum(update * (owner.metric @ update)))
        energy_factorization_error = abs(energy - float(.5 * np.sum(white_update * white_update)))
    update_sha = array_identity(update)["sha256"]
    owner.recheck()
    receipt = result(shared, owner.owner_id, 3, request_packet, previous_receipt["sha256"],
                     {"U": encode(update), "MU": encode(mu), "PU": encode(pu),
                      "energy": scalar(energy, "owner energy", nonnegative=True),
                      "Cholesky_energy_identity_error": scalar(energy_factorization_error, "energy identity error", nonnegative=True),
                      "residual_sha256": residual_state.residual_sha256,
                      "reduced_solution_sha256": payload["reduced_solution_sha256"]})
    state = UpdateState(owner.owner_id, shared.identity_sha256, receipt["sha256"],
                        readonly(update), update_sha)
    return receipt, state


def phase4(owner, update_state, request_packet, previous_receipt):
    payload = _request(owner, request_packet, 4, previous_receipt)
    shared = owner.shared
    previous = packet_body(previous_receipt, shared, "result", owner.owner_id, 3)
    if (update_state.owner_id != owner.owner_id or update_state.problem_sha256 != shared.identity_sha256
            or update_state.phase3_receipt_sha256 != previous_receipt["sha256"]
            or update_state.update_sha256 != previous["payload"]["U"]["sha256"]
            or array_identity(update_state.update)["sha256"] != update_state.update_sha256):
        raise ValueError("immutable owner proposal differs")
    scalar(payload["multiplier"], "path multiplier", nonnegative=True)
    j = decode(payload["joint_shift_gradient"], (shared.joint_rows, shared.columns), "actual joint derivative")
    xi = decode(payload["protection_multiplier"], (shared.protection_rows, shared.columns), "equality multiplier")
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        gradient = owner.metric @ update_state.update + owner.joint.T @ j + owner.protection.T @ xi
        white_gradient = solve_triangular(owner.cholesky, gradient, lower=True)
        squared = float(np.sum(white_gradient * white_gradient))
        ordinary_norm = float(np.linalg.norm(gradient))
    owner.recheck()
    return result(shared, owner.owner_id, 4, request_packet, previous_receipt["sha256"],
                  {"Q_inverse_gradient_squared": scalar(squared, "gradient squared", nonnegative=True),
                   "gradient_Frobenius_norm": scalar(ordinary_norm, "gradient norm", nonnegative=True),
                   "proposal_update_sha256": update_state.update_sha256,
                   "actual_aggregate_evaluation_sha256": payload["actual_aggregate_evaluation_sha256"]})
