"""Review retained arrays and counters without replaying or refitting a model."""

import gzip
import hashlib
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
RUN = HERE / "run_v1"
NAMES = ("boundary_weights", "flux_weights", "input_weights", "bias")


def close(a, b):
    return bool(np.allclose(a, b, rtol=2e-13, atol=1e-30))


def expected_counts(**values):
    fields = ("replay_calls_attempted", "replay_cell_steps_requested", "replay_cell_steps_completed",
              "network_calls_attempted", "network_cell_steps_requested", "network_cell_steps_completed",
              "backward_calls_attempted", "backward_cell_steps_completed", "loss_evaluations_completed")
    return dict({k: 0 for k in fields}, failures=[], **values)


def main():
    protocol = json.loads((HERE/"protocol.json").read_text())
    frozen = json.loads((HERE/"frozen_sources.json").read_text())
    summary = json.loads((RUN/"summary.json").read_text())
    compressed = (RUN/"raw_data.json.gz").read_bytes()
    encoded = gzip.decompress(compressed)
    raw = json.loads(encoded)
    env = json.loads((HERE/"run_environment_v1.json").read_text())
    started = json.loads((RUN/"started.json").read_text())
    c, train, n = len(protocol["known"]["physical"]), protocol["training_runs"], protocol["training_steps"]
    test, nt, updates = protocol["heldout_runs"], protocol["heldout_steps"], protocol["adam"]["steps"]
    true = np.concatenate([np.array(protocol["teacher_controller"][key]).ravel() for key in NAMES])
    panels = {p["noise_std"]: p["observed"] for p in raw["observed_panels"]}
    scale = protocol["adam"]["loss_scale"]
    evaluation_steps = (train*n+test*nt)*c
    direct_counts = expected_counts(replay_calls_attempted=train*c,
        replay_cell_steps_requested=train*c*n, replay_cell_steps_completed=train*c*n)
    direct_eval = expected_counts(network_calls_attempted=train+test,
        network_cell_steps_requested=evaluation_steps, network_cell_steps_completed=evaluation_steps,
        loss_evaluations_completed=1)
    adam_counts = expected_counts(network_calls_attempted=(updates+1)*train,
        network_cell_steps_requested=(updates+1)*train*n*c,
        network_cell_steps_completed=(updates+1)*train*n*c,
        backward_calls_attempted=updates*train*n, backward_cell_steps_completed=updates*train*n*c,
        loss_evaluations_completed=updates+1)
    adam_eval = expected_counts(network_calls_attempted=test, network_cell_steps_requested=test*nt*c,
                               network_cell_steps_completed=test*nt*c)
    rows = []
    for method in ("direct", "adam"):
        for item in raw[method]:
            record, fit = item["record"], item["fit"]
            vector = np.array(fit["vector"])
            delta = vector-true
            parameter_max = float(abs(delta).max())
            parameter_rmse = float(np.sqrt(np.mean(delta*delta)))
            training = item["training"] if method == "direct" else fit["final"]
            observed = panels[record["noise_std"]]
            denominator = sum(len(o["inputs"])*c for o in observed)
            loss, square = 0., 0.
            for prediction, o in zip(training["predictions"], observed):
                residual = np.array(prediction["boundary"])-np.array(o["boundary"])[1:]
                square += float(np.sum(residual**2))
                loss += .5*float(np.sum((residual/scale)**2))/denominator
            rmse = float(np.sqrt(square/denominator))
            held = []
            for prediction, truth in zip(item["heldout"], raw["holdout_truth"]):
                b = np.array(prediction["predicted_boundary"])-np.array(truth["boundary"])[1:]
                j = np.array(prediction["predicted_intensity"])-truth["intensity"]
                b_rmse, j_rmse = float(np.sqrt(np.mean(b*b))), float(np.sqrt(np.mean(j*j)))
                held.append({"boundary_rmse": b_rmse, "intensity_rmse": j_rmse,
                             "reported_match": close(b_rmse, prediction["boundary_rmse"])
                                               and close(j_rmse, prediction["intensity_rmse"])})
            checks = {"parameter_metrics": close(parameter_max, record["maximum_parameter_error"])
                                                and close(parameter_rmse, record["parameter_rmse"]),
                      "training_metrics": close(loss, record["training_loss"]) and close(rmse, record["training_boundary_rmse"]),
                      "heldout_metrics": all(x["reported_match"] for x in held),
                      "fit_counters": record["fit_counts"] == (direct_counts if method == "direct" else adam_counts),
                      "evaluation_counters": record["evaluation_counts"] == (direct_eval if method == "direct" else adam_eval)}
            detail = {"method": method, "noise_std": record["noise_std"], "seed": record.get("seed"),
                      "parameter_max_error": parameter_max, "parameter_rmse": parameter_rmse,
                      "training_loss": loss, "training_boundary_rmse": rmse, "heldout": held,
                      "fit_seconds_recorded": record["fit_seconds"], "checks": checks}
            if method == "direct":
                features, targets, replay_errors = [], [], []
                for o, replay, truth in zip(observed, fit["replay"], raw["training_truth"]):
                    b, u, j = np.array(o["boundary"]), np.array(o["inputs"]), np.array(replay["intensity"])
                    mb = np.tanh((b[:-1]-protocol["known"]["anchors"])/np.array(protocol["known"]["scales"]))
                    features.append(np.column_stack((mb, j[:-1]/(1+j[:-1]), u, np.ones(len(u)))))
                    targets.append(np.arctanh(np.diff(b, axis=0)/(protocol["known"]["profile"]["dt"]*np.array(protocol["known"]["velocity"]))))
                    replay_errors.append(float(np.sqrt(np.mean((j[1:]-truth["intensity"])**2))))
                X, Y = np.concatenate(features), np.concatenate(targets)
                columns = np.linalg.norm(X, axis=0)
                singular = np.linalg.svd(X/columns, compute_uv=False)
                rank = int(np.sum(singular > np.finfo(float).eps*max(X.shape)*singular[0]))
                residual = X@np.array(fit["rows"]).T-Y
                checks["saved_features_and_targets"] = np.array_equal(X, fit["design"]) and np.array_equal(Y, fit["target"])
                checks["rank_and_singular_values"] = rank == fit["rank"] == X.shape[1] and close(singular, fit["scaled_singular_values"])
                checks["inverse_residual"] = close(float(np.sqrt(np.mean(residual**2))), fit["inverse_target_rmse"])
                checks["replay_metric"] = close(replay_errors, record["replayed_intensity_rmse"])
                detail["normal_equation_residual"] = float(np.max(abs((X/columns).T@residual)))
                checks["least_squares_stationarity"] = detail["normal_equation_residual"] <= 1e-10
            else:
                trace = fit["trace"]
                checks["update_trace"] = (fit["updates_completed"] == updates and len(trace) == updates+1
                    and [t["iteration"] for t in trace] == list(range(updates+1))
                    and np.array_equal(trace[-1]["vector"], vector) and trace[-1]["loss"] == loss)
            rows.append(detail)

    qualification = json.loads((RUN/"gradient_qualification.json").read_text())
    manual, fd_rows = np.array(qualification["manual"]), []
    for stencil in qualification["stencils"]:
        fd = np.array([(v["plus"]-v["minus"])/(2*stencil["step"]) for v in stencil["values"]])
        error = abs(fd-manual)
        allowance = protocol["gradient_qualification"]["absolute_tolerance"] + protocol["gradient_qualification"]["relative_tolerance"]*np.maximum(abs(fd), abs(manual))
        fd_rows.append({"step": stencil["step"], "components": len(fd), "maximum_error": float(error.max()),
                        "passed": bool(np.array_equal(fd, stencil["finite_difference"]) and np.all(error <= allowance))})
    detached_difference = float(np.max(abs(manual-qualification["detached_gradient"])))
    expected_qualification = expected_counts(network_calls_attempted=2+2*len(manual)*len(fd_rows),
        network_cell_steps_requested=(2+2*len(manual)*len(fd_rows))*n*c,
        network_cell_steps_completed=(2+2*len(manual)*len(fd_rows))*n*c,
        backward_calls_attempted=2*n, backward_cell_steps_completed=2*n*c,
        loss_evaluations_completed=2+2*len(manual)*len(fd_rows))
    control = json.loads((RUN/"guard_rank_controls.json").read_text())
    duplicate = np.array(raw["direct"][0]["fit"]["design"])
    duplicate[:, 2*c+1] = duplicate[:, 2*c]
    singular = np.linalg.svd(duplicate/np.linalg.norm(duplicate, axis=0), compute_uv=False)
    rank = int(np.sum(singular > np.finfo(float).eps*max(duplicate.shape)*singular[0]))
    null = np.zeros(duplicate.shape[1]); null[2*c:2*c+2] = [1,-1]
    null_residual = float(np.max(abs(duplicate@null)))
    self_record = raw["self_recovery"]
    old, recovered = np.array(self_record["initial_vector"]), np.array(self_record["fit"]["vector"])
    self_error = float(np.max(abs(recovered-old)))
    before, after = float(np.linalg.norm(old-true)), float(np.linalg.norm(recovered-true))
    self_counts = expected_counts(replay_calls_attempted=train*c, replay_cell_steps_requested=train*n*c,
        replay_cell_steps_completed=train*n*c, network_calls_attempted=train,
        network_cell_steps_requested=train*n*c, network_cell_steps_completed=train*n*c)
    source_mismatches = [name for name, sha in frozen["source_sha256"].items()
                         if hashlib.sha256((REPO/name).read_bytes()).hexdigest() != sha]
    checks = {"raw_compressed_digest": hashlib.sha256(compressed).hexdigest() == summary["raw_compressed_sha256"],
              "raw_content_digest": hashlib.sha256(encoded).hexdigest() == summary["raw_uncompressed_sha256"],
              "sources": not source_mismatches and json.loads((RUN/"sources_before.json").read_text())
                         == json.loads((RUN/"sources_after.json").read_text()) == frozen["source_sha256"],
              "protocol": json.loads((RUN/"protocol.json").read_text()) == protocol
                          and hashlib.sha256((HERE/"protocol.json").read_bytes()).hexdigest() == started["protocol_sha256"],
              "frozen_manifest": hashlib.sha256((HERE/"frozen_sources.json").read_bytes()).hexdigest() == started["frozen_sha256"],
              "generation_counts": summary["generation"]["counts"] == expected_counts(
                  network_calls_attempted=train+test, network_cell_steps_requested=evaluation_steps,
                  network_cell_steps_completed=evaluation_steps),
              "qualification_counts": qualification["counts"] == expected_qualification,
              "gradient_stencils": all(r["passed"] for r in fd_rows),
              "detached_control": detached_difference == qualification["detached_maximum_gradient_difference"]
                  and detached_difference > protocol["gradient_qualification"]["detached_minimum_difference"]
                  and qualification["detached_forward_equal"],
              "duplicate_column": rank == control["duplicate_input_column"]["rank"] == 6 and null_residual == 0,
              "self_recovery": self_error == self_record["maximum_self_recovery_error"]
                  and before == self_record["external_teacher_distance_before"]
                  and after == self_record["external_teacher_distance_after"] and self_record["counts"] == self_counts,
              "single_thread_receipt": all(pool["num_threads"] == 1 for key in ("threadpools_before", "threadpools_after") for pool in env[key])
                  and bool(env["threadpools_before"]) and bool(env["threadpools_after"]),
              "no_run_failure": summary["failure"] is None}
    result = {"schema": "controller-learning-independent-raw-review-v1",
              "scope": "Stored-array arithmetic, SVD rank and counter review only; no trajectory, replay, gradient or fit rerun.",
              "checks": checks, "source_mismatches": source_mismatches, "methods": rows,
              "finite_difference": fd_rows, "detached_maximum_difference": detached_difference,
              "duplicate_rank": rank, "duplicate_null_residual": null_residual,
              "self_recovery": {"maximum_error": self_error, "teacher_distance_before": before,
                                "teacher_distance_after": after},
              "timing_scope": protocol["timing"]}
    result["passed"] = all(checks.values()) and all(all(row["checks"].values()) for row in rows)
    (HERE/"RAW_REVIEW.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\n")
    print(json.dumps({k: v for k,v in result.items() if k != "methods"}, indent=2))


if __name__ == "__main__":
    main()
