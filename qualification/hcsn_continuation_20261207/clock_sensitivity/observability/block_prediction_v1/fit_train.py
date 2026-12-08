"""Run exactly three paired block cycles on the existing TRAIN, never future."""
import argparse
from contextlib import ExitStack
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np

spec = importlib.util.spec_from_file_location("frozen_block_math_v1", Path(__file__).with_name("block_math.py"))
math = importlib.util.module_from_spec(spec)
spec.loader.exec_module(math)
BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
PINS = {
    "train": ("observability_train_controlled_v2/results", "95588bed00dcd3b54ec8bb4a9832e85a068cc4e7a22c76bc3093023d51d1c37e", "TRAIN.npz"),
    "heads": ("supervised_coefficient_basis_fit_v1/results", "514b2cafbbba0769d1623c50495d914e8ef1f1da77ce73be60d495331e830f5d", "BASIS_HEADS.npz"),
    "old_cv": ("conditional_cv_readout_fit_v1/results", "bd547e7f06f3602e97669cd7cdfe7f5d8d2fcbda2149131a544800d2b1bf35f1", "CV_HEADS.npz"),
    "old_basis": ("learned_observation_basis_v1/results", "8c70c07354d36a526f93fedfcb3051bd829494817de13be1b5c36d8e02f18e33", "BASES.npz"),
}
MODELS = ("860201__hcsn", "860201__ordinary_linear", "860203__hcsn", "860203__ordinary_linear")
SEQUENCE = ("A", "B", "A", "B", "A", "B", "A")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    encoded = json.dumps(value, indent=2, allow_nan=False) + "\n"
    with path.open("x") as target:
        target.write(encoded)
        target.flush()
        os.fsync(target.fileno())


def checked():
    roots = {}
    for name, (relative, expected, _) in PINS.items():
        root = BASE / relative
        if digest(root / "MANIFEST.json") != expected:
            raise ValueError("pinned_input_manifest")
        for member, sha in json.loads((root / "MANIFEST.json").read_text()).items():
            p = root / member
            if not p.resolve().is_relative_to(root.resolve()) or digest(p) != sha:
                raise ValueError("complete_original_input_bytes")
        roots[name] = root
    return roots


def close(actual, expected, label):
    error = float(abs(actual - expected).max())
    if error > 2e-10 * (1 + float(abs(expected).max())):
        raise ArithmeticError(label)
    return error


def run(args, cost, arrays, rows):
    began = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    if (BASE / "observability_train_v1").exists():
        raise RuntimeError("original_unknown_artifact_appeared")
    roots = checked()
    reads = []
    with ExitStack() as stack:
        data = {name: stack.enter_context(np.load(root / PINS[name][2], allow_pickle=False)) for name, root in roots.items()}

        def read(name, key):
            started = time.perf_counter()
            value = data[name][key]
            reads.append({"archive": name, "key": key, "shape": list(value.shape), "dtype": str(value.dtype),
                "bytes": value.nbytes, "seconds": time.perf_counter() - started})
            if value.dtype != np.dtype("float64"):
                raise ValueError("original_FP64_required")
            return value

        for seed in (930823, 930827):
            target = read("train", f"{seed}__target_10")
            for name in MODELS:
                started = time.perf_counter()
                before_cost = dict(cost)
                prefix = f"{seed}__{name}"

                def retain(tag, saved):
                    copied = time.perf_counter()
                    for key, value in saved.items():
                        arrays[prefix + "__" + tag + "__" + key] = value.copy()
                        cost["retained_array_bytes"] += value.nbytes
                    cost["retained_array_seconds"] += time.perf_counter() - copied

                def evaluate(tag, model):
                    record, saved = math.evaluate(g, math.products(model, cost), model["slow"], cost)
                    retain(tag, {**model, **saved})
                    return record, saved

                native = np.asarray([read("train", prefix + f"__{dt}__aligned") for dt in ("0.025", "0.0125")])
                keys = ("channel_scale", "provisional_scale", "provisional_target_scale", "output_scale", "orthogonal_basis",
                    "weights", "scale", "train_prediction", "provisional_weights", "provisional_train_prediction")
                saved = {key: read("heads", prefix + "__" + key) for key in keys}
                c, d, q, u = (saved[key] for key in ("channel_scale", "provisional_scale", "provisional_target_scale", "output_scale"))
                g = math.geometry(native, target, c, d, q, u)
                model = math.initialize(saved["orthogonal_basis"], saved["weights"], saved["scale"], u, q)
                initial, current_saved = evaluate("initial_refit", model)
                original_error = close(current_saved["prediction_q"] * q, saved["train_prediction"].reshape(512, 4), "exact_initial_refit_function")
                full_w = saved["provisional_weights"] / d[:, None]
                full_coeff = full_w[:224].reshape(8, 28, 4) * c[None, :, None]
                full, full_saved = math.evaluate(g, full_coeff, full_w[-2:], cost)
                retain("full_reference", full_saved)
                full_error = close(full_saved["prediction_q"] * q, saved["provisional_train_prediction"].reshape(512, 4), "full_reference_function")
                old_u = read("old_cv", prefix + "__output_scale")
                if not np.array_equal(old_u, u):
                    raise ValueError("unchanged_report_units")
                old_model = math.initialize(c[:, None] * read("old_basis", prefix + "__basis"),
                    read("old_cv", prefix + "__weights"), read("old_cv", prefix + "__scale"), u, q)
                old, old_saved = evaluate("old_cv_reference", old_model)
                old_error = close(old_saved["prediction_q"] * q, read("old_cv", prefix + "__train_prediction").reshape(512, 4), "old_cv_reference_function")
                retain("frozen_units", {"channel": c, "full_scale": d, "target_scale": q, "output_scale": u,
                    "initial_original_prediction": saved["train_prediction"], "full_original_prediction": saved["provisional_train_prediction"]})
                row = {"seed": seed, "model": name, "references": {"initial_refit": initial, "full": full, "old_cv": old},
                    "initial_function_linf": original_error, "full_function_linf": full_error, "old_cv_function_linf": old_error,
                    "steps": [], "status": "COMPLETED_FIXED_7_BLOCKS"}
                rows.append(row)
                current = initial
                for index, block in enumerate(SEQUENCE):
                    tag = f"step{index}_{block}"
                    event = {"index": index, "block": block, "before_J": current["J"], "accepted": False}
                    row["steps"].append(event)
                    try:
                        proposal, solver, solver_saved = math.solve(g, model, block, current["J"], cost)
                        event["solver"] = solver
                        retain(tag + "_solver", solver_saved)
                        retain(tag + "_proposal_parameters", proposal)
                        if not solver["numerically_full_rank"]:
                            row["status"] = "STOP_NUMERICAL_BLOCK_RANK"
                            break
                        proposal_record, proposal_saved = evaluate(tag + "_proposal", proposal)
                        event["proposal"] = proposal_record
                        event["proposal_objective_identity_error"] = close(np.asarray(proposal_record["J"]),
                            np.asarray(solver["after_augmented_J"]), "proposal_augmented_objective_identity")
                        accepted_model, accepted_record, accepted_saved = proposal, proposal_record, proposal_saved
                        if block == "B":
                            transported, qr_record, qr_saved = math.qr_transport(proposal, cost)
                            event["qr"] = qr_record
                            retain(tag + "_qr_transport", qr_saved)
                            if transported is None:
                                row["status"] = qr_record["status"]
                                break
                            qr_objective, qr_values = evaluate(tag + "_after_qr", transported)
                            event["after_qr"] = qr_objective
                            event["qr_prediction_linf"] = close(qr_values["prediction_q"], proposal_saved["prediction_q"], "QR_prediction_transport")
                            event["qr_measured_J_difference"] = qr_objective["J"] - proposal_record["J"]
                            accepted_model, accepted_record, accepted_saved = transported, qr_objective, qr_values
                        if proposal_record["J"] <= current["J"] and accepted_record["J"] <= current["J"]:
                            model, current, current_saved = accepted_model, accepted_record, accepted_saved
                            event["accepted"] = True
                            cost["accepted_" + block] += 1
                        else:
                            cost["rejected_increasing_proposals"] += 1
                    except (ArithmeticError, np.linalg.LinAlgError) as error:
                        event["numeric_failure"] = repr(error)
                        row["status"] = "STOP_NUMERICAL_FAILURE"
                        cost["numeric_stops"] += 1
                        break
                retain("final", {**model, **current_saved})
                row["final"] = current
                row["final_to_initial_J"] = current["J"] / initial["J"]
                row["final_to_full_J"] = current["J"] / full["J"]
                row["final_to_old_cv_J"] = current["J"] / old["J"]
                row["final_to_old_cv_risk"] = (np.asarray(current["risk_per_family"]) / np.asarray(old["risk_per_family"])).tolist()
                row["actual_cost"] = {key: cost[key] - before_cost[key] for key in cost}
                row["seconds"] = time.perf_counter() - started
    if len(rows) != 8 or cost["attempted_solves"] > 56 or cost["attempted_A"] > 32 or cost["attempted_B"] > 24:
        raise ValueError("fixed_complete_eight_configuration_cap")
    checked()
    if (BASE / "observability_train_v1").exists():
        raise RuntimeError("original_unknown_artifact_appeared_after")
    np.savez_compressed(args.output / "ALL_PARAMETERS_AND_RESIDUALS.npz", **arrays)
    result = {"schema": "hepta.frozen-metric-K3-TRAIN-block-diagnostic.v1", "rows": rows, "cost": cost,
        "array_reads": reads, "source_pins": PINS, "source_commit": args.source_commit, "ridge": math.RIDGE, "mesh": math.MESH,
        "fixed_block_sequence": SEQUENCE, "solver_cap": 56, "future_arrays_read": 0, "new_encoder_steps": 0,
        "new_teacher_calls": 0, "new_future_cohorts": 0, "authority": "UNANCHORED", "utility": "HOLD", "adoption": "HOLD",
        "retention": "NOT_ASSESSED", "old_clock_observed": 5, "old_clock_unknown": 1, "original_unknown_execution_cost": "UNKNOWN",
        "pid": os.getpid(), "python": sys.version, "numpy": np.__version__, "seconds": time.perf_counter() - began,
        "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    write(args.output / "RESULTS.json", result)
    write(args.output / "MANIFEST.json", {p.name: digest(p) for p in args.output.iterdir() if p.is_file()})
    print(json.dumps({"cost": cost, "seconds": result["seconds"], "pid": os.getpid(), "rows": [
        {key: row[key] for key in ("seed", "model", "status", "references", "final", "actual_cost",
            "final_to_initial_J", "final_to_full_J", "final_to_old_cv_J", "final_to_old_cv_risk", "seconds")} for row in rows]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    cost = {key: 0 for key in ("attempted_solves", "attempted_A", "attempted_B", "completed_solves", "lstsq_invocations",
        "solver_rhs_label_equations", "solver_residual_label_terms", "design_identity_label_terms",
        "objective_evaluations", "objective_label_residual_terms", "objective_prediction_scalar_multiplies",
        "product_scalar_multiplies", "attempted_rank_svd", "attempted_qr", "accepted_A", "accepted_B",
        "rejected_increasing_proposals", "numeric_stops", "retained_array_bytes", "design_seconds", "lstsq_seconds",
        "solve_total_seconds", "rank_svd_seconds", "qr_seconds", "objective_seconds", "product_seconds", "retained_array_seconds")}
    arrays, rows = {}, []
    try:
        run(args, cost, arrays, rows)
    except BaseException as error:
        if args.output.exists():
            np.savez_compressed(args.output / "PARTIAL_ARRAYS.npz", **arrays)
            write(args.output / "FAILURE_COST.json", {"error": repr(error), "cost": cost, "rows": rows,
                "new_encoder_steps": 0, "future_arrays_read": 0, "pid": os.getpid()})
        raise

