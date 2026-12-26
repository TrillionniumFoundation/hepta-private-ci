"""Coordinator of a globally coupled, block-SPD, joint H/R KL reduction.

Only received owner statistics enter the reduction and original gradient norm.
Full owner features and Q blocks are deliberately absent from this API.
"""
from dataclasses import dataclass
import json
import math
from pathlib import Path

import numpy as np
from scipy.linalg import solve_triangular
from scipy.special import logsumexp

from contracts import (canonical, decode, digest, encode, file_digest, matrix,
                       ordered_results, packet_body, preserve_diagnostics, request, scalar)


@dataclass(frozen=True)
class Record:
    json_text: str
    sha256: str

    @property
    def data(self):
        return json.loads(self.json_text)


def _record(shared, kind, payload):
    _source(shared)
    body = {"kind": kind, "problem_sha256": shared.identity_sha256,
            "source_sha256": shared.identity["coordinator_source_sha256"], "payload": payload}
    return Record(canonical(body).decode(), digest(body))


def _source(shared):
    shared.recheck()
    if file_digest(Path(__file__)) != shared.identity["coordinator_source_sha256"]:
        raise ValueError("registered coordinator source changed")


def _state(shared, value, kind):
    _source(shared)
    body = value.data
    if (digest(body) != value.sha256 or body["kind"] != kind
            or body["problem_sha256"] != shared.identity_sha256
            or body["source_sha256"] != shared.identity["coordinator_source_sha256"]):
        raise ValueError("coordinator stage state identity differs")
    return body["payload"]


def _same_requests(actual, expected):
    if not isinstance(actual, dict) or set(actual) != set(expected):
        raise ValueError('registered request owner set differs')
    if any(canonical(actual[k]) != canonical(expected[k]) for k in expected):
        raise ValueError('request bytes differ from the deterministic coordinator stage')


def _by_owner(packets):
    return {p["body"]["owner_id"]: p for p in packets}


def _sum_arrays(packets, name, shape):
    total = np.zeros(shape)
    with np.errstate(over="raise", invalid="raise"):
        for packet in packets:
            total += decode(packet["body"]["payload"][name], shape, name)
    return matrix(total, "received sum " + name, shape)


def symmetric_spectrum(value, *, total_width, rank_rtol=1e-12, require_full=False):
    a = matrix(value, "symmetric Gram")
    tolerance = scalar(rank_rtol, "Gram rank tolerance", positive=True)
    if a.shape[0] != a.shape[1] or tolerance >= 1 or type(total_width) is not int or total_width < 1:
        raise ValueError("invalid Gram dimensions or rank policy")
    symmetry = float(np.linalg.norm(a - a.T))
    norm = float(np.linalg.norm(a))
    if not np.isfinite(symmetry) or not np.isfinite(norm):
        raise FloatingPointError('nonfinite Gram diagnostic norm')
    if symmetry > 1e-12 * max(1., norm):
        raise ValueError("received Gram is not numerically symmetric")
    symmetric = .5 * a + .5 * a.T
    eigenvalues, vectors = np.linalg.eigh(symmetric)
    if not np.isfinite(eigenvalues).all() or not np.isfinite(vectors).all():
        raise FloatingPointError('nonfinite Gram eigensystem')
    scale = float(np.max(np.abs(eigenvalues), initial=0.))
    zero = 64 * np.finfo(float).eps * max(1, len(a), total_width) * scale
    cutoff = max(tolerance * scale, 4 * zero)
    if np.any(eigenvalues < -zero):
        raise ValueError("received Gram is indefinite beyond fixed roundoff scale")
    if np.any((eigenvalues > zero) & (eigenvalues <= cutoff)):
        raise ValueError("ambiguous numerical Gram rank")
    keep = eigenvalues > cutoff
    values, basis = eigenvalues[keep], vectors[:, keep]
    if require_full and len(values) != len(a):
        raise ValueError("global protection must have full registered row rank")
    for column in range(basis.shape[1]):
        pivot = int(np.argmax(np.abs(basis[:, column])))
        if basis[pivot, column] < 0:
            basis[:, column] *= -1.
    report = {"rank": len(values), "minimum_eigenvalue": float(eigenvalues[0]) if len(eigenvalues) else 0.,
              "maximum_eigenvalue": float(np.max(eigenvalues, initial=0.)),
              "numerical_zero": zero, "rank_cutoff": cutoff, "symmetry_error": symmetry,
              "jitter_added": False, "rank_scope": "fixed ordinary F64 Gram diagnostics",
              "sign_rule": "first largest-absolute entry in each retained eigenvector is nonnegative"}
    return symmetric, values, basis, report


def phase1_requests(shared):
    _source(shared)
    return {owner: request(shared, owner, 1, None, {}) for owner in shared.owner_order}


def projection(shared, packets, requests, *, rank_rtol=1e-12, geometry_rtol=1e-9):
    _source(shared)
    _same_requests(requests, phase1_requests(shared))
    rank_rtol = scalar(rank_rtol, 'Gram rank tolerance', positive=True)
    geometry_rtol = scalar(geometry_rtol, 'geometry tolerance', positive=True)
    if rank_rtol >= 1 or geometry_rtol >= 1:
        raise ValueError('rank and geometry tolerances must be below one')
    ordered = ordered_results(shared, packets, requests, 1)
    s, n = shared.protection_rows, shared.joint_rows
    a = _sum_arrays(ordered, "A", (s, s))
    d = _sum_arrays(ordered, "D", (n, s))
    if s:
        a, _, _, spectrum = symmetric_spectrum(a, total_width=shared.width,
                                                rank_rtol=rank_rtol, require_full=True)
        chol = np.linalg.cholesky(a)
        b = solve_triangular(chol.T, solve_triangular(chol, d.T, lower=True), lower=False).T
    else:
        b, spectrum = np.empty((n, 0)), {"rank": 0, "jitter_added": False}
    error = float(np.linalg.norm(b @ a - d))
    tolerance = scalar(geometry_rtol, "geometry tolerance", positive=True)
    if error > tolerance * max(1., float(np.linalg.norm(d))):
        raise ValueError("global protection projection solve residual rejected")
    trace = math.fsum(scalar(p["body"]["payload"]["weighted_joint_trace"], "joint trace", nonnegative=True)
                      for p in ordered)
    return _record(shared, "projection", {"A": encode(a), "D": encode(d), "B": encode(b),
                   "spectrum": spectrum, "projection_solve_error": error,
                   "weighted_joint_trace": trace, "rank_rtol": rank_rtol,
                   "geometry_rtol": geometry_rtol, "phase1_results": list(ordered)})


def phase2_requests(shared, projected):
    p = _state(shared, projected, "projection")
    previous = _by_owner(p["phase1_results"])
    return {owner: request(shared, owner, 2, previous[owner]["sha256"],
                           {"B": p["B"], "projection_sha256": projected.sha256})
            for owner in shared.owner_order}


def reduction(shared, projected, packets, requests):
    p = _state(shared, projected, "projection")
    previous = _by_owner(p["phase1_results"])
    _same_requests(requests, phase2_requests(shared, projected))
    ordered = ordered_results(shared, packets, requests, 2, previous)
    if any(v["body"]["payload"].get("projection_sha256") != projected.sha256 for v in ordered):
        raise ValueError("owner projected a different global protection problem")
    n, s = shared.joint_rows, shared.protection_rows
    k = _sum_arrays(ordered, "K", (n, n))
    cross = _sum_arrays(ordered, "P_cross", (s, n))
    a = decode(p["A"], (s, s), "global A")
    cross_norm = float(np.linalg.norm(cross))
    scale = max(1., math.sqrt(float(np.linalg.norm(a)) * float(np.linalg.norm(k))))
    if cross_norm > p["geometry_rtol"] * scale:
        raise ValueError("aggregate weighted protection cross residual rejected")
    k, eigenvalues, basis, spectrum = symmetric_spectrum(
        k, total_width=shared.width, rank_rtol=p["rank_rtol"])
    r = len(eigenvalues)
    reduced = basis * np.sqrt(eigenvalues)[None, :]
    inverse_lift = basis / np.sqrt(eigenvalues)[None, :]
    reconstruction = float(np.linalg.norm(k - reduced @ reduced.T))
    orthogonality = float(np.linalg.norm(basis.T @ basis - np.eye(r)))
    if (reconstruction > p["geometry_rtol"] * max(1., float(np.linalg.norm(k)))
            or orthogonality > p["geometry_rtol"] * max(1, r)):
        raise ValueError("joint Gram spectral consistency rejected")
    return _record(shared, "reduction", {"projection_sha256": projected.sha256,
                   "K": encode(k), "basis": encode(basis), "eigenvalues": encode(eigenvalues[:, None]),
                   "reduced_joint_features": encode(reduced), "inverse_sqrt_lift": encode(inverse_lift),
                   "spectrum": spectrum, "weighted_protection_cross_norm": cross_norm,
                   "Gram_reconstruction_error": reconstruction, "basis_orthogonality_error": orthogonality,
                   "phase2_results": list(ordered), "uses_received_owner_statistics_only": True})


def evaluate_shifts(shared, joint_shift):
    shift = matrix(joint_shift, "actual joint displacement", (shared.joint_rows, shared.columns))
    t = shared.target_rows
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        z = shared.target_logits.copy()
        z[:, shared.writable] += shift[:t]
        relative = z - z[np.arange(t), shared.targets, None]
        losses = logsumexp(relative, axis=1)
        target_probabilities = np.exp(relative[:, shared.writable] - losses[:, None])
        target_gradient = target_probabilities.copy()
        locations = {int(token): i for i, token in enumerate(shared.writable)}
        target_gradient[np.arange(t), [locations[int(y)] for y in shared.targets]] -= 1.
        zc = shared.calibration_logits.copy()
        zc[:, shared.writable] += shift[t:]
        parent_shifted = shared.calibration_logits - np.max(shared.calibration_logits, axis=1, keepdims=True)
        parent_logp = parent_shifted - logsumexp(parent_shifted, axis=1)[:, None]
        parent_probabilities = np.exp(parent_logp)
        shifted = zc - np.max(zc, axis=1, keepdims=True)
        logp = shifted - logsumexp(shifted, axis=1)[:, None]
        probabilities = np.exp(logp)
        per_row = np.sum(parent_probabilities * (parent_logp - logp), axis=1)
        calibration_gradient = (probabilities[:, shared.writable] -
                                parent_probabilities[:, shared.writable]) / shared.calibration_rows
        loss = float(np.sum(losses))
        mean_kl = float(np.mean(per_row))
    if not np.isfinite(loss) or not np.isfinite(mean_kl):
        raise FloatingPointError('nonfinite aggregate loss or KL')
    for value in (target_gradient, calibration_gradient, per_row, losses):
        if not np.isfinite(value).all():
            raise FloatingPointError("nonfinite full-vocabulary actual-shift evaluation")
    return {"path_loss": loss, "alpha": -math.log(shared.rho),
            "path_probability_F64": math.exp(-loss), "mean_forward_KL": mean_kl,
            "minimum_unclipped_row_KL": float(np.min(per_row)),
            "per_row_KL": per_row.tolist(), "conditional_NLL": losses.tolist(),
            "target_shift_gradient": encode(target_gradient),
            "calibration_shift_gradient": encode(calibration_gradient)}


def solve_reduced(shared, reduced, solver_options):
    data = _state(shared, reduced, "reduction")
    from upstream import load_solver
    solver = load_solver()
    options = solver.SolverOptions(**solver_options)
    options.validate()
    r, q = data["spectrum"]["rank"], shared.columns
    feature = decode(data["reduced_joint_features"], (shared.joint_rows, r), "joint reduced features")
    calls = 0
    if r:
        calls = 1
        w, report = solver.solve_functional_kl_floor(
            feature[:shared.target_rows], shared.target_logits, shared.targets, shared.writable,
            feature[shared.target_rows:], shared.calibration_logits,
            np.empty((0, r)), np.eye(r), kappa=shared.kappa, rho=shared.rho, options=options)
    else:
        diagnostic = evaluate_shifts(shared, np.zeros((shared.joint_rows, q)))
        accepted = diagnostic["path_loss"] <= diagnostic["alpha"] and diagnostic["path_probability_F64"] >= shared.rho
        w = np.empty((0, q)) if accepted else None
        report = {"accepted": bool(accepted), "status": "zero_joint_rank_zero_update" if accepted else "zero_joint_rank_boundary_rejected",
                  "multiplier": 0., "objective": 0., "energy": 0., "calibration_kl": 0.,
                  "general_infeasibility_proven": False, "ordinary_F64_diagnostics_only": True,
                  "analytic_objective_lower_bound": 0., "original_diagnostic": diagnostic}
    report, nonfinite_paths = preserve_diagnostics(report)
    accepted = bool(report["accepted"]) and not nonfinite_paths
    coefficient = None
    if accepted:
        w = matrix(w, "returned ORIGINAL INPUT coordinates", (r, q))
        if "reduction" in report and report["reduction"]["original_width"] != r:
            raise ValueError("upstream returned a different input-coordinate contract")
        inverse = decode(data["inverse_sqrt_lift"], (shared.joint_rows, r), "inverse spectral lift")
        coefficient = inverse @ w
        matrix(coefficient, "finite pullback coefficient", (shared.joint_rows, q))
    return _record(shared, "solution", {"reduction_sha256": reduced.sha256,
                   "accepted": accepted, "solver_calls": calls, "solver_report": report,
                   "solver_report_nonfinite_paths": nonfinite_paths,
                   "solver_options": dict(solver_options),
                   "returned_input_update": None if w is None else encode(w),
                   "coefficient": None if coefficient is None else encode(coefficient),
                   "internal_reduced_coordinates_used_for_owner_pullback": False})


def phase3_requests(shared, reduced, solution):
    r, s = _state(shared, reduced, "reduction"), _state(shared, solution, "solution")
    if not s["accepted"] or s["reduction_sha256"] != reduced.sha256:
        raise ValueError("reduced solver did not accept this registered reduction")
    previous = _by_owner(r["phase2_results"])
    return {owner: request(shared, owner, 3, previous[owner]["sha256"],
                           {"coefficient": s["coefficient"], "reduced_solution_sha256": solution.sha256})
            for owner in shared.owner_order}


def aggregate_proposal(shared, reduced, solution, packets, requests):
    r, s = _state(shared, reduced, "reduction"), _state(shared, solution, "solution")
    if not s["accepted"] or s["reduction_sha256"] != reduced.sha256:
        raise ValueError("proposal has no accepted matching reduction")
    previous = _by_owner(r["phase2_results"])
    _same_requests(requests, phase3_requests(shared, reduced, solution))
    ordered = ordered_results(shared, packets, requests, 3, previous)
    updates = []
    for packet in ordered:
        owner, payload = packet["body"]["owner_id"], packet["body"]["payload"]
        entry = shared.descriptor(owner)
        width = entry["feature_columns"][1] - entry["feature_columns"][0]
        updates.append(encode(decode(payload["U"], (width, shared.columns), "owner U")))
        if (payload["reduced_solution_sha256"] != solution.sha256
                or payload["residual_sha256"] != previous[owner]["body"]["payload"]["residual_sha256"]):
            raise ValueError("proposal binds a different coefficient or local residual")
    mu = _sum_arrays(ordered, "MU", (shared.joint_rows, shared.columns))
    pu = _sum_arrays(ordered, "PU", (shared.protection_rows, shared.columns))
    energy = math.fsum(scalar(p["body"]["payload"]["energy"], "owner energy", nonnegative=True) for p in ordered)
    rank = r["spectrum"]["rank"]
    w = decode(s["returned_input_update"], (rank, shared.columns), "returned input update")
    feature = decode(r["reduced_joint_features"], (shared.joint_rows, rank), "joint reduced features")
    return _record(shared, "aggregate", {"solution_sha256": solution.sha256,
                   "reduction_sha256": reduced.sha256, "MU": encode(mu), "PU": encode(pu),
                   "energy": energy, "reduced_energy": float(.5 * np.sum(w * w)),
                   "expected_joint_shift": encode(feature @ w), "owner_update_blocks": updates,
                   "phase3_results": list(ordered), "candidate_created_from_received_owner_blocks": True})


def make_audit(shared, projected, reduced, solution, aggregate):
    p, r = _state(shared, projected, "projection"), _state(shared, reduced, "reduction")
    s, a = _state(shared, solution, "solution"), _state(shared, aggregate, "aggregate")
    if (r["projection_sha256"] != projected.sha256 or s["reduction_sha256"] != reduced.sha256
            or a["solution_sha256"] != solution.sha256 or a["reduction_sha256"] != reduced.sha256):
        raise ValueError("audit stage chain differs")
    mu = decode(a["MU"], (shared.joint_rows, shared.columns), "received original shifts")
    pu = decode(a["PU"], (shared.protection_rows, shared.columns), "received original protection")
    evaluation = evaluate_shifts(shared, mu)
    lam = scalar(s["solver_report"]["multiplier"], "selected multiplier", nonnegative=True)
    jt = decode(evaluation["target_shift_gradient"], (shared.target_rows, shared.columns), "target derivative")
    jc = decode(evaluation["calibration_shift_gradient"], (shared.calibration_rows, shared.columns), "calibration derivative")
    joint_gradient = np.vstack((lam * jt, shared.kappa * jc))
    aa = decode(p["A"], (shared.protection_rows, shared.protection_rows), "global protection Gram")
    dd = decode(p["D"], (shared.joint_rows, shared.protection_rows), "global mixed Gram")
    if shared.protection_rows:
        chol = np.linalg.cholesky(aa)
        # Actual PU is retained, both in Xi recovery and later in <Xi,PU>.
        right = pu + dd.T @ joint_gradient
        xi = -solve_triangular(chol.T, solve_triangular(chol, right, lower=True), lower=False)
    else:
        xi = np.empty((0, shared.columns))
    return _record(shared, "audit", {"aggregate_sha256": aggregate.sha256,
                   "solution_sha256": solution.sha256, "evaluation": evaluation,
                   "multiplier": lam, "joint_shift_gradient": encode(joint_gradient),
                   "protection_multiplier": encode(xi),
                   "derivative_evaluated_at_received_original_shifts": True})


def phase4_requests(shared, aggregate, audit):
    a, d = _state(shared, aggregate, "aggregate"), _state(shared, audit, "audit")
    if d["aggregate_sha256"] != aggregate.sha256 or d["solution_sha256"] != a["solution_sha256"]:
        raise ValueError("gradient audit is for a different immutable proposal")
    previous = _by_owner(a["phase3_results"])
    return {owner: request(shared, owner, 4, previous[owner]["sha256"],
                           {"multiplier": d["multiplier"], "joint_shift_gradient": d["joint_shift_gradient"],
                            "protection_multiplier": d["protection_multiplier"],
                            "actual_aggregate_evaluation_sha256": audit.sha256})
            for owner in shared.owner_order}


def verify_original(shared, solution, aggregate, audit, packets, requests):
    s, a = _state(shared, solution, "solution"), _state(shared, aggregate, "aggregate")
    d = _state(shared, audit, "audit")
    if (a["solution_sha256"] != solution.sha256 or d["solution_sha256"] != solution.sha256
            or d["aggregate_sha256"] != aggregate.sha256):
        raise ValueError("final candidate chain differs")
    previous = _by_owner(a["phase3_results"])
    _same_requests(requests, phase4_requests(shared, aggregate, audit))
    ordered = ordered_results(shared, packets, requests, 4, previous)
    values = []
    for packet in ordered:
        owner, payload = packet["body"]["owner_id"], packet["body"]["payload"]
        if (payload["actual_aggregate_evaluation_sha256"] != audit.sha256
                or payload["proposal_update_sha256"] != previous[owner]["body"]["payload"]["U"]["sha256"]):
            raise ValueError("gradient receipt refers to different displacement/proposal")
        values.append(scalar(payload["Q_inverse_gradient_squared"], "owner gradient norm squared", nonnegative=True))
    tau = math.fsum(values)
    stationarity = math.sqrt(tau)
    pu = decode(a["PU"], (shared.protection_rows, shared.columns), "actual PU")
    mu = decode(a["MU"], (shared.joint_rows, shared.columns), "actual MU")
    expected = decode(a["expected_joint_shift"], (shared.joint_rows, shared.columns), "reduced MU")
    xi = decode(d["protection_multiplier"], (shared.protection_rows, shared.columns), "actual Xi")
    ev, opt = d["evaluation"], s["solver_options"]
    energy, kl, lam = a["energy"], ev["mean_forward_KL"], d["multiplier"]
    objective = energy + shared.kappa * kl
    equality = float(np.sum(xi * pu))
    complementarity = lam * (ev["path_loss"] - ev["alpha"])
    lower = objective + complementarity + equality - .5 * tau
    best_lower = max(0., lower)  # Separate exact-real analytic lower bound, never a KL clip.
    gap = objective - best_lower
    scale = max(1., abs(objective), abs(energy), abs(shared.kappa * kl))
    roundoff_scale = max(scale, abs(complementarity), abs(equality), .5 * tau)
    allowance = 64 * np.finfo(float).eps * (shared.width + shared.joint_rows + shared.columns) * roundoff_scale
    protection = float(np.max(np.abs(pu), initial=0.))
    target_error = float(np.linalg.norm(mu[:shared.target_rows] - expected[:shared.target_rows]))
    cal_error = float(np.linalg.norm(mu[shared.target_rows:] - expected[shared.target_rows:]))
    energy_error = abs(energy - a["reduced_energy"])
    limit = opt["stationarity_tolerance"] * max(1., math.sqrt(2 * energy))
    finite = all(np.isfinite(x) for x in (tau, objective, lower, gap, allowance, equality, complementarity,
                                         target_error, cal_error, protection, energy_error))
    gates = {"finite_original_diagnostics": finite,
             "strict_original_loss": ev["path_loss"] <= ev["alpha"],
             "strict_original_probability": ev["path_probability_F64"] >= shared.rho,
             "original_protection": protection <= opt["protection_tolerance"],
             "target_range_identity": target_error <= opt["consistency_tolerance"] * max(1., float(np.linalg.norm(mu[:shared.target_rows]))),
             "calibration_range_identity": cal_error <= opt["consistency_tolerance"] * max(1., float(np.linalg.norm(mu[shared.target_rows:]))),
             "metric_energy_identity": energy_error <= opt["consistency_tolerance"] * max(1., abs(energy), abs(a["reduced_energy"])),
             "original_Q_inverse_stationarity": stationarity <= limit,
             "original_complementarity": abs(complementarity) <= opt["relative_gap_tolerance"] * scale,
             "selected_original_dual_gap": -allowance <= gap <= opt["relative_gap_tolerance"] * scale}
    return _record(shared, "final", {"accepted": bool(all(gates.values())), "gates": gates,
                   "objective": objective, "energy": energy, "calibration_KL": kl,
                   "path_loss": ev["path_loss"], "alpha": ev["alpha"], "path_probability_F64": ev["path_probability_F64"],
                   "original_protection_max": protection, "target_range_error": target_error,
                   "calibration_range_error": cal_error, "energy_identity_error": energy_error,
                   "multiplier": lam, "equality_dual_term_retained": equality,
                   "complementarity": complementarity, "owner_Q_inverse_gradient_squared": values,
                   "Q_inverse_gradient_squared_sum": tau, "original_Q_inverse_stationarity_norm": stationarity,
                   "stationarity_limit": limit, "selected_original_lower_diagnostic": lower,
                   "best_of_selected_and_analytic_zero_lower": best_lower, "ordinary_F64_duality_gap": gap,
                   "objective_scale": scale, "negative_gap_roundoff_allowance": allowance,
                   "ordinary_F64_diagnostics_only": True, "proposal_sha256": aggregate.sha256,
                   "audit_sha256": audit.sha256, "phase4_results": list(ordered),
                   "physical_owner_jobs": 0, "new_model_forwards": 0, "full_training_speedup": None})
