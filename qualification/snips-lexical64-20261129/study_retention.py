"""One preregistered, disjoint A1/B/A2 stream with fixed-prefix ridge prior."""
import argparse
import json
from pathlib import Path

import numpy as np

from study_common import ROOT, check_weights, clock, elapsed, features, json_bytes, load_rows, metrics, normal_diagnostics, protocol, sha
from study_models import delta_update, prototypes, rls_update
from study_worker import persist, write_synced


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--selected", type=Path, required=True)
    parser.add_argument("--selected-sha256", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    started = clock()
    config, harness_sha = protocol()
    raw = args.selected.read_bytes()
    if sha(raw) != args.selected_sha256:
        raise ValueError("selection changed")
    selection = json.loads(raw)
    if selection["harness_manifest_sha256"] != harness_sha or selection["holdout_evaluated"] is not False:
        raise ValueError("selection scope mismatch")
    args.out.mkdir(parents=True, exist_ok=False)
    begin = clock()
    rows = load_rows(config)
    x, y, labels, roles, _ = features(rows, config)
    input_cost = elapsed(begin)
    train_indices = np.flatnonzero(roles != "holdout")
    test_indices = np.flatnonzero(roles == "holdout")
    a1 = set()
    for label in (0, 1, 2):
        indices = [index for index in train_indices if labels[index] == label]
        indices.sort(key=lambda index: (sha((config["seed_domain"] + ":phase:" + rows[index]["normalized_text"]).encode()), rows[index]["source_id"]))
        a1.update(indices[:len(indices) // 2])
    phases = [
        ("A1", np.array([index for index in train_indices if index in a1], dtype=np.int64)),
        ("B", np.array([index for index in train_indices if labels[index] >= 3], dtype=np.int64)),
        ("A2", np.array([index for index in train_indices if labels[index] < 3 and index not in a1], dtype=np.int64)),
    ]
    if sorted(np.concatenate([indices for _, indices in phases]).tolist()) != train_indices.tolist():
        raise ValueError("stream does not cover each training row exactly once")
    prior = len(train_indices) * 0.01
    methods = ("ridge", "rls", "sgd", "delta_reference", "prototype")
    weights = {method: np.zeros((7, 64), dtype=np.float64) for method in methods}
    covariance, gram, cross = np.eye(64) / prior, np.zeros((64, 64)), np.zeros((64, 7))
    sums, counts = np.zeros((7, 64)), np.zeros(7)
    seen, records, gates = [], [], []
    clips = 0
    for phase_name, indices in phases:
        seen.extend(indices.tolist())
        xp, yp = x[indices], y[indices]
        for method in methods:
            begin = clock()
            state = {}
            if method == "ridge":
                gram += xp.T @ xp
                cross += xp.T @ yp
                weights[method] = np.linalg.solve(gram + prior * np.eye(64), cross).T
                state = {"gram": gram, "cross": cross}
            elif method == "rls":
                rls_update(weights[method], covariance, xp, yp)
                state = {"covariance": covariance}
            elif method == "sgd":
                rate = selection["selected"]["learning_rate"]
                for offset in range(0, len(indices), 32):
                    xb, yb = xp[offset:offset + 32], yp[offset:offset + 32]
                    weights[method] -= rate * (
                        (xb @ weights[method].T - yb).T @ xb / len(xb) + 0.01 * weights[method]
                    )
                    check_weights(weights[method])
            elif method == "delta_reference":
                clips += delta_update(weights[method], xp, yp)
            else:
                sums += yp.T @ xp
                counts += yp.sum(axis=0)
                weights[method] = prototypes(sums)
                state = {"sums": sums, "counts": counts}
            update_cost = elapsed(begin)
            check_weights(weights[method])
            begin = clock()
            scores = x[test_indices] @ weights[method].T
            a_mask, b_mask = labels[test_indices] < 3, labels[test_indices] >= 3
            a_metrics, b_metrics = metrics(scores[a_mask], y[test_indices][a_mask]), metrics(scores[b_mask], y[test_indices][b_mask])
            prefix = metrics(x[seen] @ weights[method].T, y[seen])
            prefix_regularizer = prior / len(seen)
            prefix_objective = 0.5 * prefix["mse"] + 0.5 * prefix_regularizer * float(np.sum(weights[method] ** 2))
            evaluation_cost = elapsed(begin)
            begin = clock()
            destination = args.out / f"{phase_name}-{method}"
            destination.mkdir()
            artifacts = persist(destination, weights[method], state, scores, [])
            persistence_cost = elapsed(begin)
            records.append({
                "phase": phase_name, "method": method, "new_rows": len(indices), "seen_rows": len(seen),
                "fixed_prior": prior, "prefix_regularizer": prefix_regularizer,
                "prefix_objective": prefix_objective,
                "a_holdout": {key: a_metrics[key] for key in ("mse", "accuracy", "examples")},
                "b_holdout": {key: b_metrics[key] for key in ("mse", "accuracy", "examples")},
                "all_holdout": metrics(scores, y[test_indices]),
                "cost": {"update_solve": update_cost, "evaluation": evaluation_cost, "persist_readback": persistence_cost},
                "weight_sha256": sha(weights[method].tobytes()), "artifacts": artifacts,
                "max_abs_weight": float(np.max(np.abs(weights[method]))),
                "clip_events_cumulative": clips if method == "delta_reference" else None,
                "scope": "SGD stream is an online reference; ridge/RLS prefix objective uses fixed final-N prior",
            })
        difference = np.linalg.norm(weights["rls"] - weights["ridge"]) / max(np.linalg.norm(weights["ridge"]), np.finfo(float).tiny)
        score_error = float(np.max(np.abs(x @ (weights["rls"] - weights["ridge"]).T)))
        minimum = float(np.linalg.eigvalsh(covariance)[0])
        normal = normal_diagnostics(weights["ridge"], gram, cross, prior)
        gates.append({
            "phase": phase_name, "rls_ridge_relative_weight_error": float(difference),
            "rls_ridge_max_score_error": score_error, "rls_covariance_min_eigenvalue": minimum,
            "ridge_normal_equation": normal,
            "pass": bool(difference <= 1e-8 and score_error <= 1e-8 and minimum > 0 and normal["system_gate"] and normal["residual_gate"]),
        })
    result = {
        "schema": "snips.lexical64.retention.v1", "harness_manifest_sha256": harness_sha,
        "selection_sha256": args.selected_sha256, "data_manifest_sha256": config["data_manifest_sha256"],
        "input_cost": input_cost, "phase_counts": {name: len(indices) for name, indices in phases},
        "records": records, "numeric_gates": gates, "all_numeric_gates_pass": all(gate["pass"] for gate in gates),
        "worker_elapsed": elapsed(started), "heldout_checkpoints_preregistered": 3,
    }
    write_synced(args.out / "observation.json", json_bytes(result))
    print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
