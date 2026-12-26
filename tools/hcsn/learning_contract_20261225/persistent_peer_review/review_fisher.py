"""Independent label-symmetry and expected-score definition checks for Fisher updates."""
import hashlib
import json
from pathlib import Path
import sys
import time
import numpy as np

HERE = Path(__file__).resolve().parent
HCSN = HERE.parents[1]
sys.path.insert(0, str(HCSN/"coupled_force_20261225"))
sys.path.insert(0, str(HCSN/"fisher_update_20261225"))
from fit import generate, model, P
from coupled import Observation
from natural import observed_fisher, box_quadratic_step


def probability_and_jacobian(current, weights):
    state, derivative, _ = current.state(weights, gradient=True)
    mass, dmass = state.sum(axis=(1, 2)), derivative.sum(axis=(1, 2))
    e, de = state[:, 1, :].sum(axis=1), derivative[:, 1, :, :].sum(axis=1)
    return e/mass, de/mass[:, None]-e[:, None]*dmass/mass[:, None]**2, dmass


def run():
    started = time.perf_counter()
    data = generate(168201, 24)
    active = ~np.all(data.symbols == data.symbols[:, :1], axis=1)
    args = [value[active] for value in (data.features, data.durations, data.symbols)]
    positive = model(Observation(*args, np.ones(active.sum())))
    negative = model(Observation(*args, -np.ones(active.sum())))
    rng = np.random.default_rng(168202)
    lower, upper = np.array(P["lower"]), np.array(P["upper"])
    rows = []
    for _ in range(6):
        weights = lower+(upper-lower)*rng.uniform(.15, .85, len(lower))
        p, dp, dm = probability_and_jacobian(positive, weights)
        q, dq, _ = probability_and_jacobian(negative, weights)
        _, gradient, metric = observed_fisher(positive, weights)
        _, _, other = observed_fisher(negative, weights)
        positive_score, negative_score = dp/p[:, None], dq/q[:, None]
        expected_score = p[:, None]*positive_score+q[:, None]*negative_score
        definition = np.einsum("n,ni,nj->ij", p, positive_score, positive_score)
        definition += np.einsum("n,ni,nj->ij", q, negative_score, negative_score)
        definition += positive.lam*np.eye(positive.dim)
        direction, audit = box_quadratic_step(gradient, metric, lower-weights, upper-weights)
        slope, norm_squared = float(gradient@direction), float(direction@metric@direction)
        row = {"weights": weights.tolist(), "probability_complement_error": float(np.max(abs(p+q-1))),
               "jacobian_complement_error": float(np.max(abs(dp+dq))),
               "truncation_mass_derivative_max": float(np.max(abs(dm))),
               "expected_score_max": float(np.max(abs(expected_score))),
               "label_invariant_metric_error": float(np.max(abs(metric-other))),
               "expected_score_metric_error": float(np.max(abs(metric-definition))),
               "directional_derivative": slope, "metric_squared_step": norm_squared,
               "quadratic_descent_bound_residual": slope+.5*norm_squared, **audit}
        assert max(row[k] for k in ("probability_complement_error", "jacobian_complement_error",
                   "truncation_mass_derivative_max", "expected_score_max")) < 2e-12
        assert max(row["label_invariant_metric_error"], row["expected_score_metric_error"]) < 2e-10
        assert slope < 0 and slope+.5*norm_squared <= 1e-12
        rows.append(row)
    sources = [HCSN/"fisher_update_20261225"/"natural.py", HCSN/"coupled_force_20261225"/"coupled.py",
               HCSN/"coupled_force_20261225"/"fit.py", HCSN/"coupled_force_20261225"/"PROTOCOL.json",
               HCSN/"coupled_force_20261225"/"CURVES.json", HERE/"review_fisher.py"]
    report = {"schema": "hcsn.persistent_peer_review.fisher_definition.v1", "informative_observations": int(active.sum()),
              "rows": rows, "source_sha256": {str(p.relative_to(HCSN)): hashlib.sha256(p.read_bytes()).hexdigest()
                                                   for p in sources},
              "elapsed_seconds": time.perf_counter()-started}
    (HERE/"FISHER_DEFINITION_CHECKS.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps({"independent_cases": len(rows),
                      "expected_score_metric_max_error": max(r["expected_score_metric_error"] for r in rows),
                      "label_symmetry_max_error": max(r["label_invariant_metric_error"] for r in rows),
                      "seconds": report["elapsed_seconds"]}, indent=2))


if __name__ == "__main__":
    run()
