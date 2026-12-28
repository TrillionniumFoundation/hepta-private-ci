"""Unique fixed terminal-square qualification; results directory must be new."""
import hashlib
import json
import os
from pathlib import Path
import platform
import sys
import time
import traceback

import numpy as np

import multilayer_edit as network
import terminal_square as terminal


def plain(value):
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    return value


def maximum(a):
    a = np.asarray(a)
    return float(np.max(np.abs(a))) if a.size else 0.0


def flatten_forward(value):
    arrays = {}
    for j, layer in enumerate(value["layers"]):
        for name, item in layer.items():
            if isinstance(item, np.ndarray):
                arrays[f"layer_{j}_{name}"] = item
    arrays["terminal_channels"] = value["terminal_channels"]
    arrays["old_head_logits"] = value["old_head_logits"]
    return arrays


def main():
    started = time.perf_counter()
    root = Path(__file__).resolve().parent
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((root / "protocol.json").read_text())
    fixture = json.loads((root / protocol["network_fixture"]).read_text())
    checks, cases, exceptions = [], [], []
    counts = {"guard_calls": 0, "baseline_forward_calls": 0,
              "path_forward_calls": 0, "solver_successes": 0,
              "solver_attempts": 0, "expected_solver_rejections": 0}
    phases = {k: 0.0 for k in ("guard", "solver", "forward", "checks", "io", "target_and_reference")}
    tol = protocol["tolerances"]

    def timed(key, fn, *args, **kwargs):
        stamp = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            phases[key] += time.perf_counter() - stamp

    def save_json(path, value):
        timed("io", path.write_text, json.dumps(plain(value), ensure_ascii=False, indent=2, allow_nan=False) + "\n")

    def save_npz(path, **values):
        timed("io", np.savez_compressed, path, **values)

    def check(name, passed, **metrics):
        stamp = time.perf_counter()
        checks.append({"name": name, "pass": bool(passed), "metrics": plain(metrics)})
        phases["checks"] += time.perf_counter() - stamp

    def equal(name, actual, wanted, threshold=None):
        error = maximum(np.asarray(actual) - np.asarray(wanted))
        gate = tol["matrix_atol"] if threshold is None else threshold
        check(name, error <= gate, maximum_absolute_error=error, tolerance=gate)

    def forward(layers, X, head, baseline):
        counts["baseline_forward_calls" if baseline else "path_forward_calls"] += 1
        return timed("forward", network.forward, layers, X, head)

    def logits(state, head):
        last = state["layers"][-1]
        return (np.asarray(head["H_call"]) @ last["log_call"]
                + np.asarray(head["H_risk"]) @ last["risk_logit"]
                + np.asarray(head["bias"])[:, None])

    save_json(out / "protocol_used.json", protocol)
    save_json(out / "runtime.json", {"python": platform.python_version(), "numpy": np.__version__,
              "thread_environment": {k: os.environ.get(k) for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}})
    layers = fixture["network_layers"]
    X = np.asarray(fixture["train_inputs"], dtype=float)
    probe = np.asarray(fixture["probe_inputs"], dtype=float)
    for case in protocol["cases"]:
        cid = case["id"]
        cp = out / cid
        cp.mkdir()
        first_check = len(checks)
        try:
            old_head = fixture["heads"][case["old_head"]]
            new_head = old_head if case["new_head"] == "same_old" else protocol["new_head"]
            Q = np.eye(4) if case["Q"] == "full" else np.asarray(fixture["protection_basis"], dtype=float)
            if case["Q"] == "full":
                protected = np.column_stack((np.eye(4), np.ones(4)))
            else:
                protected = Q @ np.asarray(fixture["protection_coefficients"], dtype=float)
            inputs = {"train": X, "probe": probe, "protected": protected}
            counts["guard_calls"] += 1
            geometry = timed("guard", network.guard_and_propagation, layers, old_head, True)
            guard = geometry["guard"]
            M = np.asarray(new_head["H_call"], dtype=float) @ geometry["propagation"][-1]
            baselines = {}
            for name, Xin in inputs.items():
                baselines[name] = forward(layers, Xin, old_head, True)
                save_npz(cp / ("baseline_" + name + ".npz"), X=Xin,
                         new_logits=logits(baselines[name], new_head), **flatten_forward(baselines[name]))
            stamp = time.perf_counter()
            L0 = logits(baselines["train"], new_head)
            target_kind = case["target"]
            R_explicit = np.zeros((4, 4))
            R_explicit[3] = protocol["reference_row"]
            if target_kind == "one_hot":
                Ltarget = np.eye(2)[:, protocol["one_hot_labels"]]
                Y = Ltarget - L0
            elif target_kind == "reachable_change":
                Y = M @ R_explicit @ X
                Ltarget = L0 + Y
            elif target_kind == "orthogonal_output_change":
                Y = np.outer(protocol["left_unreachable_direction"], protocol["left_unreachable_input"])
                Ltarget = L0 + Y
            elif target_kind == "protected_input_change":
                Y = np.outer(M[:, 3], protocol["protected_target_input"])
                Ltarget = L0 + Y
            elif target_kind == "unit_absolute":
                Ltarget = np.ones_like(L0)
                Y = Ltarget - L0
            else:
                raise ValueError("Unrecognized frozen target")
            reference = np.zeros((4, 4))
            if case["reference"] == "explicit_R":
                reference = R_explicit.copy()
            elif case["reference"] == "one_dimensional_normal":
                a = M[:, 3]
                reference[3, :3] = ((a @ Y @ X.T) / (2 * (a @ a) + case["ridge"]))[:3]
            phases["target_and_reference"] += time.perf_counter() - stamp
            save_json(cp / "case.json", case)
            save_json(cp / "network_and_heads.json", {"layers": layers, "old_head": old_head, "new_head": new_head})
            save_npz(cp / "solve_inputs.npz", X=X, Y=Y, L0=L0, Ltarget=Ltarget,
                     guard=guard, M=M, Q=Q, reference_R=reference)
            counts["solver_attempts"] += 1
            result = timed("solver", terminal.solve_terminal_square, X, Y, guard, M, Q,
                           case["ridge"], protocol["rcond"])
            counts["solver_successes"] += 1
            R = result["R"]
            save_npz(cp / "solve_arrays.npz", X=X, Y=Y, L0=L0, Ltarget=Ltarget,
                     guard=guard, M=M, Q=Q, reference_R=reference,
                     **{k: v for k, v in result.items() if isinstance(v, np.ndarray)})
            save_json(cp / "solve_metadata.json", {k: v for k, v in result.items() if not isinstance(v, np.ndarray)})
            equal(cid + "/reference_R", R, reference)
            equal(cid + "/original_guard", guard @ R, 0)
            equal(cid + "/input_protection", R @ Q, 0)
            equal(cid + "/normal_equation", result["reduced_normal_residual"], 0, tol["normal_atol"])
            equal(cid + "/feasible_projection", result["two_sided_projection_residual"], 0)
            equal(cid + "/orthogonal_U", result["U"].T @ result["U"], np.eye(result["left_nullity"]))
            equal(cid + "/orthogonal_V", result["V"].T @ result["V"], np.eye(result["right_nullity"]))
            equal(cid + "/ambient_reduced_prediction", M @ R @ X, result["A"] @ result["Z"] @ result["S"])
            initial_objective = float(np.sum(Y * Y))
            final_objective = result["objective"]
            check(cid + "/objective_not_increased", final_objective <= initial_objective + tol["objective_atol"],
                  initial=initial_objective, final=final_objective)
            if case["expected_nonzero"]:
                check(cid + "/nonzero_edit", maximum(R) > tol["nonzero_min"], max_abs_edit=maximum(R))
                check(cid + "/strict_objective_improvement", initial_objective - final_objective > tol["nonzero_min"],
                      decrease=initial_objective-final_objective)
            else:
                equal(cid + "/forced_zero_edit", R, 0)
            target_error = maximum(result["target_residual"])
            if case["expected_exact"]:
                check(cid + "/exact_terminal_target", target_error <= tol["network_atol"], error=target_error)
            else:
                check(cid + "/nonzero_terminal_residual_retained", target_error > tol["nonzero_min"], error=target_error)
            if case["ridge"] > 0:
                check(cid + "/ridge_norm_bound", np.linalg.norm(R) <= result["norm_bound"] + tol["matrix_atol"],
                      norm=float(np.linalg.norm(R)), bound=result["norm_bound"])
                check(cid + "/no_A_S_truncation", not result["spectral_truncation_used"])
            else:
                check(cid + "/declared_TSVD", result["spectral_truncation_used"])
            full_path = []
            for name, Xin in inputs.items():
                base = baselines[name]
                for scale_index, scale in enumerate(protocol["path_scales"]):
                    edited_layers = network.apply_first_layer_edit(layers, R, scale)
                    actual = forward(edited_layers, Xin, old_head, False)
                    new_logits = logits(actual, new_head)
                    predicted_change = scale * M @ R @ Xin
                    actual_change = new_logits - logits(base, new_head)
                    path_prefix = cid + "/" + name + "/t" + str(scale_index)
                    save_npz(cp / (name + "_path_" + str(scale_index) + ".npz"), X=Xin, edited_D0=edited_layers[0]["D"],
                             new_logits=new_logits, predicted_terminal_change=predicted_change,
                             actual_terminal_change=actual_change, **flatten_forward(actual))
                    equal(path_prefix + "/finite_terminal_identity", actual_change, predicted_change, tol["network_atol"])
                    equal(path_prefix + "/old_head_preserved", actual["old_head_logits"], base["old_head_logits"], tol["network_atol"])
                    for j in range(3):
                        equal(path_prefix + "/q_layer_" + str(j), actual["layers"][j]["log_z"], base["layers"][j]["log_z"], tol["network_atol"])
                        equal(path_prefix + "/risk_layer_" + str(j), actual["layers"][j]["risk_logit"], base["layers"][j]["risk_logit"], tol["network_atol"])
                        expected_call_change = scale * geometry["propagation"][j] @ R @ Xin
                        equal(path_prefix + "/call_layer_" + str(j), actual["layers"][j]["log_call"] - base["layers"][j]["log_call"], expected_call_change, tol["network_atol"])
                        if name == "protected":
                            equal(path_prefix + "/protected_channels_" + str(j), actual["layers"][j]["channels"], base["layers"][j]["channels"], tol["network_atol"])
                    if case["expected_nonzero"] and name in ("train", "probe") and scale > 0:
                        check(path_prefix + "/terminal_signal_nonzero", maximum(actual_change) > tol["nonzero_min"], amplitude=maximum(actual_change))
                    if name == "train":
                        actual_square = float(np.sum((new_logits - Ltarget) ** 2))
                        actual_objective = actual_square + case["ridge"] * float(np.sum((scale * R) ** 2))
                        predicted_objective = float(np.sum((scale * M @ R @ X - Y) ** 2)) + case["ridge"] * float(np.sum((scale * R) ** 2))
                        equal(path_prefix + "/actual_terminal_objective", actual_objective, predicted_objective, tol["objective_atol"])
                        full_path.append({"scale": scale, "actual_square_loss": actual_square,
                                          "actual_objective": actual_objective, "predicted_objective": predicted_objective})
            relevant = checks[first_check:]
            case_summary = {"case": cid, "passed": sum(c["pass"] for c in relevant), "failed": sum(not c["pass"] for c in relevant),
                            "initial_objective": initial_objective, "final_objective": final_objective,
                            "target_residual_max": target_error, "edit_frobenius": float(np.linalg.norm(R)),
                            "guard_rank": result["guard_retained_rank"], "left_nullity": result["left_nullity"],
                            "right_nullity": result["right_nullity"], "terminal_path": full_path}
            cases.append(case_summary)
            save_json(cp / "summary.json", case_summary)
        except Exception as exc:
            error = {"case": cid, "type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
            exceptions.append(error)
            save_json(cp / "exception.json", error)
            check(cid + "/unexpected_exception", False, exception=error)

    # Validation rejects are separate actual calls, never counted as seven successes.
    g = np.diag([1.0, 1.0, 1.0, 0.0])
    M = np.array([[0.0, 0.0, 0.0, 1.0]])
    Q = np.eye(4)[:, 3:4]
    for rejection in protocol["domain_rejections"]:
        kwargs = dict(X=X, Y=np.ones((1, 8)), guard=g, M=M, Q=Q, ridge=0.25, rcond=1e-12)
        if rejection == "negative_ridge": kwargs["ridge"] = -1
        if rejection == "nonorthogonal_Q": kwargs["Q"] = 2 * Q
        if rejection == "target_column_mismatch": kwargs["Y"] = np.ones((1, 7))
        if rejection == "nonfinite_terminal_map": kwargs["M"] = np.array([[0.0, 0.0, np.nan, 1.0]])
        if rejection == "invalid_rcond": kwargs["rcond"] = 0
        save_npz(out / ("reject_inputs_" + rejection + ".npz"),
                 **{k: v for k, v in kwargs.items() if isinstance(v, np.ndarray)})
        save_json(out / ("reject_metadata_" + rejection + ".json"),
                  {"rejection": rejection, "ridge": kwargs["ridge"], "rcond": kwargs["rcond"]})
        counts["solver_attempts"] += 1
        try:
            timed("solver", terminal.solve_terminal_square, **kwargs)
            check("reject/" + rejection, False, detail="Unexpected success")
        except terminal.DomainError as exc:
            counts["expected_solver_rejections"] += 1
            save_json(out / ("reject_outcome_" + rejection + ".json"),
                      {"rejected": True, "type": type(exc).__name__, "message": str(exc)})
            check("reject/" + rejection, True, detail=str(exc))
        except Exception as exc:
            error = {"rejection_case": rejection, "type": type(exc).__name__,
                     "message": str(exc), "traceback": traceback.format_exc()}
            exceptions.append(error)
            save_json(out / ("unexpected_rejection_" + rejection + ".json"), error)
            check("reject/" + rejection, False, exception=error)

    expected = {"guard_calls": 7, "baseline_forward_calls": 21, "path_forward_calls": 63,
                "solver_successes": 7, "solver_attempts": 12, "expected_solver_rejections": 5}
    for key, value in expected.items():
        check("global/" + key, counts[key] == value, actual=counts[key], expected=value)
    save_json(out / "all_checks.json", checks)
    summary = {"schema": "hcsn.terminal-square.results.v1", "passed": sum(c["pass"] for c in checks),
               "failed": sum(not c["pass"] for c in checks), "exceptions": exceptions, "cases": cases,
               "counts": counts, "phase_seconds_excluding_final_summary": phases.copy(),
               "wall_seconds_before_summary": time.perf_counter() - started,
               "scope": protocol["scope"]}
    save_json(out / "summary.json", summary)
    wall = time.perf_counter() - started
    print(json.dumps({"passed": summary["passed"], "failed": summary["failed"], "exceptions": len(exceptions),
                      "wall_seconds_including_summary": wall, "phase_seconds_including_summary": phases,
                      "counts": counts}, ensure_ascii=False, allow_nan=False))
    return 0 if summary["failed"] == 0 and not exceptions else 1


if __name__ == "__main__":
    raise SystemExit(main())
