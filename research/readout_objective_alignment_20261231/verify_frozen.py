"""Posthoc certificates for fixed saved weights; no candidate fit or body call."""
import argparse
import json
from pathlib import Path
import time

import numpy as np
from scipy.optimize import nnls

from align_methods import load_fit, margin_targets, protection
from run_alignment import save, sha


def main(args):
    root = Path(__file__).resolve().parent
    protocol = json.loads((root / "PROTOCOL.json").read_text())
    fixed = protocol["fixed_constants"]
    seal_path = root / "run_001/CANDIDATE_SEAL.json"
    seal_sha = sha(seal_path)
    seal = json.loads(seal_path.read_text())
    before = {}
    for arm in seal["arms"]:
        for name, key in [("CANDIDATE.f64le", "candidate_sha256"), ("WEIGHTS.npz", "weights_npz_sha256")]:
            path = root / "run_001" / arm["arm"] / name
            before[str(path)] = sha(path)
            assert before[str(path)] == arm[key]
    args.out.mkdir(exist_ok=False)
    started = time.perf_counter()
    x, labels, prior, cached, saved, blobs = load_fit(args.reference, args.archive, args.cached, protocol)
    target, projection = margin_targets(x @ prior, labels, fixed["target_margin"])
    residual_target = target - x @ prior
    ridge = fixed["lambda"]
    h = x.T @ x + ridge * np.eye(9)
    rhs = x.T @ residual_target
    a, b, old_margins, anchors = protection(x, labels, prior, fixed["protected_margin_fraction"])
    with np.load(root / "run_001/margin_projected_protected/WEIGHTS.npz", allow_pickle=False) as z:
        primary = z["weights"].copy()
    delta = primary - prior
    vector = delta.ravel(order="F")
    slack = a @ vector - b
    gradient = (h @ delta - rhs).ravel(order="F")
    active = np.flatnonzero(np.abs(slack) <= fixed["qp_primal_tolerance"])
    multipliers = np.zeros(len(b))
    certificate_started = time.perf_counter()
    if len(active):
        multipliers[active], nnls_residual = nnls(a[active].T, gradient, maxiter=10 * len(active))
    else:
        nnls_residual = float(np.linalg.norm(gradient))
    certificate_wall = time.perf_counter() - certificate_started
    stationarity = gradient - a.T @ multipliers
    dual_rhs = rhs + (a.T @ multipliers).reshape(9, 10, order="F")
    dual_minimizer = np.linalg.solve(h, dual_rhs)
    primal_value = .5 * np.sum((x @ delta - residual_target) ** 2) + .5 * ridge * np.sum(delta ** 2)
    dual_value = .5 * np.sum(residual_target ** 2) - .5 * np.sum(dual_rhs * dual_minimizer) + multipliers @ b
    difference = delta - dual_minimizer
    stable_gap = .5 * np.sum(difference * (h @ difference)) + multipliers @ slack
    radius = float(np.min(-b / np.linalg.norm(a, axis=1)))
    new_margins = old_margins + a @ vector
    np.savez_compressed(args.out / "QP_CERTIFICATE.npz", X=x, labels=labels, prior=prior,
                        target=target, residual_target=residual_target, hessian_per_class=h, rhs=rhs,
                        A=a, b=b, protected_indices=anchors, old_margins=old_margins,
                        primary_weights=primary, delta=delta, slack=slack, gradient=gradient,
                        active_indices=active, reconstructed_multipliers=multipliers,
                        stationarity=stationarity, new_margins=new_margins)
    qp = {"candidate_weights_unchanged": True, "protected_rows": len(anchors),
          "protected_feature_rank": int(np.linalg.matrix_rank(x[anchors])),
          "feature_dimension_including_bias": 9, "constraints": len(b), "active_constraints": len(active),
          "minimum_zero_update_slack": float(np.min(-b)), "positive_inscribed_frobenius_radius": radius,
          "actual_delta_frobenius": float(np.linalg.norm(delta)),
          "minimum_actual_margin": float(new_margins.min()),
          "primal_max_violation": float(np.maximum(-slack, 0).max()),
          "all_protected_argmax_correct": bool(np.all((x[anchors] @ primary).argmax(axis=1) == labels[anchors])),
          "reconstructed_stationarity_max_abs": float(np.abs(stationarity).max()),
          "reconstructed_stationarity_scaled": float(np.abs(stationarity).max() / (1 + np.abs(rhs).max())),
          "reconstructed_dual_min": float(multipliers.min()),
          "reconstructed_complementarity_max_abs": float(np.max(np.abs(multipliers * slack))),
          "primal_objective": float(primal_value), "dual_lower_bound_float64": float(dual_value),
          "signed_primal_minus_dual": float(primal_value - dual_value),
          "stable_signed_gap": float(stable_gap), "nnls_residual_l2": float(nnls_residual),
          "dual_reconstruction_wall_seconds": certificate_wall,
          "certificate_identity": "New nonnegative-dual certificate for the frozen primal. Original SLSQP multipliers were not individually saved; the original KKT summary remains separate and unchanged.",
          "roundoff_scope": "Float64 diagnostics, including tiny primal infeasibility and signed gaps; not interval arithmetic."}
    with np.load(root / "run_001/softmax_ce/WEIGHTS.npz", allow_pickle=False) as z:
        ce_weights = z["weights"].copy()
    original_ce = json.loads((root / "run_001/softmax_ce/RESULT.json").read_text())
    assert original_ce["eligible"] is False
    scores = x @ ce_weights
    probabilities = np.exp(scores - scores.max(axis=1, keepdims=True))
    probabilities /= probabilities.sum(axis=1, keepdims=True)
    scores0 = x @ prior
    probabilities0 = np.exp(scores0 - scores0.max(axis=1, keepdims=True))
    probabilities0 /= probabilities0.sum(axis=1, keepdims=True)
    y = np.eye(10)[labels]
    ce_gradient = x.T @ (probabilities - y) + ridge * (ce_weights - prior)
    initial_gradient = x.T @ (probabilities0 - y)
    scaled = float(np.abs(ce_gradient).max() / (1 + np.abs(initial_gradient).max()))
    np.savez_compressed(args.out / "CE_GRADIENT_CERTIFICATE.npz", weights=ce_weights,
                        initial_gradient=initial_gradient, final_gradient=ce_gradient)
    ce = {"original_eligibility": False, "original_eligibility_preserved": True, "refit": False,
          "analytic_gradient_max_abs": float(np.abs(ce_gradient).max()), "analytic_scaled_gradient": scaled,
          "predeclared_gate": fixed["ce_scaled_gradient_tolerance"], "gradient_l2": float(np.linalg.norm(ce_gradient)),
          "strong_convexity_objective_gap_bound_float64": float(np.sum(ce_gradient ** 2) / (2 * ridge)),
          "bound_theorem": "For this unconstrained lambda-strongly-convex regularized softmax objective, F(W)-F* <= ||gradient F(W)||_F^2/(2 lambda). Float64 diagnostic; it does not change the failed predeclared gate."}
    eigenvalues = np.linalg.eigvalsh(x.T @ x)
    geometry = {"feature_gram_eigenvalues": eigenvalues.tolist(),
                "prior_direction_retention_lambda1": (1 / (eigenvalues + 1)).tolist(),
                "prior_direction_retention_lambda256": (256 / (eigenvalues + 256)).tolist(),
                "projected_target_max_abs": float(np.abs(target).max()),
                "projected_target_entries_abs_above8": int(np.sum(np.abs(target) > 8)),
                "residual_target_max_abs": float(np.abs(residual_target).max()),
                "residual_target_entries_abs_above8": int(np.sum(np.abs(residual_target) > 8)),
                "scope": "Target-range diagnostic only; output logits are not assumed to have the native target-input bound."}
    train = np.loadtxt(root / "confirmation_001/pendigits.tra", delimiter=",")
    test = np.loadtxt(root / "confirmation_001/pendigits.tes", delimiter=",")
    training_coordinates = {tuple(row[:16]) for row in train}
    test_coordinates = [tuple(row[:16]) for row in test]
    duplicates = {"official_test_coordinate_rows_matching_any_official_train_row":
                  sum(row in training_coordinates for row in test_coordinates),
                  "official_test_within_test_duplicate_coordinate_rows": len(test_coordinates) - len(set(test_coordinates)),
                  "scope": "Postconfirmation descriptive check of retained public files; no row is removed and no candidate or score is changed."}
    assert before == {path: sha(path) for path in before} and sha(seal_path) == seal_sha
    result = {"schema": "hepta.research.frozen-readout-posthoc-certificate.v1",
              "script_sha256": sha(__file__), "candidate_seal_sha256": seal_sha,
              "no_new_candidate_or_body_forward_or_official_evaluation": True,
              "qp": qp, "ce": ce, "projection": projection, "geometry": geometry,
              "descriptive_duplicates": duplicates,
              "worker_certificate_wall_seconds": time.perf_counter() - started,
              "artifacts": {name: sha(args.out / name) for name in ["QP_CERTIFICATE.npz", "CE_GRADIENT_CERTIFICATE.npz"]}}
    save(args.out / "RESULT.json", result)
    print(json.dumps(result, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["reference", "archive", "cached", "out"]:
        parser.add_argument("--" + name, type=Path, required=True)
    main(parser.parse_args())
