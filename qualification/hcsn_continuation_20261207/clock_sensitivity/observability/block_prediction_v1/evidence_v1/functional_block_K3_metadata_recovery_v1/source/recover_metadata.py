"""Recover metadata from immutable original residuals; no numerical fitting."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np

BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
ORIGINAL = BASE / "functional_block_K3_TRAIN_v1"
PINS = {
    "results/ALL_PARAMETERS_AND_RESIDUALS.npz": "3a84c35e67d0441bed3a209701056c4dee833c8462db5de70809fb06f1c569d9",
    "results/FAILURE_COST.json": "756566acd0ec9b9ff23e51902d889584a527eaa9c1e57d2d5168d5b1a6f24d82",
    "results/RESULTS.json": "0ce0d3449d05cf17a9a0cfe1275dc442e45758929d6e9fbb04d86df6b0d71e7a",
    "EXECUTION.json": "6bf7f760cb20ad21748d6a96596b710b73ee58e1ac7af300731d77e11deb55d1",
    "SOURCE.json": "ed726d415b6c4c8e6401112026b0d0130ef336ef585a7db99bd0920c16514dbf",
}
MODEL_KEYS = ("basis", "heads", "slow")
EVAL_KEYS = ("coefficients", "slow_head", "prediction_q", "data_residual_q", "mesh_prediction_q", "penalty_parameters")
SOLVER_KEYS = ("solution", "before_augmented_residual", "augmented_residual", "stationarity", "singular_values", "returned_lstsq_residual")
QR_KEYS = ("basis_singular_values", "Q", "R", "before_products", "after_products")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    encoded = json.dumps(value, indent=2, allow_nan=False) + "\n"
    with path.open("x") as output:
        output.write(encoded)
        output.flush()
        os.fsync(output.fileno())


def check_sources():
    for name, expected in PINS.items():
        if digest(ORIGINAL / name) != expected:
            raise ValueError("immutable_failed_execution_bytes")
    if (BASE / "observability_train_v1").exists():
        raise RuntimeError("original_unknown_artifact_appeared")


def prefix_value(text, key):
    marker = json.dumps(key) + ": "
    start = text.index(marker) + len(marker)
    return json.JSONDecoder().raw_decode(text[start:])[0]


def near(actual, expected):
    error = float(abs(actual - expected).max())
    if error > 2e-10 * (1 + float(abs(expected).max())):
        raise ArithmeticError("recovered_original_identity")
    return error


def main(args, recovery_cost):
    began = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    check_sources()
    original_cost = prefix_value((ORIGINAL / "results/FAILURE_COST.json").read_text(), "cost")
    first_references = prefix_value((ORIGINAL / "results/RESULTS.json").read_text(), "references")
    if any(original_cost[key] != value for key, value in {"completed_solves": 56, "lstsq_invocations": 56,
            "accepted_A": 32, "accepted_B": 24, "rejected_increasing_proposals": 0, "numeric_stops": 0}.items()):
        raise ValueError("complete_original_execution_not_established")
    arrays, array_index = {}, []
    with np.load(ORIGINAL / "results/ALL_PARAMETERS_AND_RESIDUALS.npz", allow_pickle=False) as data:
        for key in data.files:
            value = data[key]
            if value.dtype != np.dtype("float64") or not np.isfinite(value).all():
                raise ValueError("finite_original_FP64")
            arrays[key] = value
            array_index.append({"key": key, "shape": list(value.shape), "dtype": str(value.dtype),
                "bytes": value.nbytes, "raw_sha256": hashlib.sha256(value.tobytes()).hexdigest()})
            recovery_cost["decoded_arrays"] += 1
            recovery_cost["decoded_bytes"] += value.nbytes
    if len(arrays) != 1656 or recovery_cost["decoded_bytes"] != original_cost["retained_array_bytes"]:
        raise ValueError("complete_original_array_count_and_bytes")
    expected, rows = set(), []
    for seed in (930823, 930827):
        for name in ("860201__hcsn", "860201__ordinary_linear", "860203__hcsn", "860203__ordinary_linear"):
            prefix = f"{seed}__{name}"

            def group(tag, names):
                result = {}
                for key in names:
                    full_key = prefix + "__" + tag + "__" + key
                    expected.add(full_key)
                    result[key] = arrays[full_key]
                return result

            units = group("frozen_units", ("channel", "full_scale", "target_scale", "output_scale",
                "initial_original_prediction", "full_original_prediction"))

            def evaluation(tag, model=True):
                value = group(tag, EVAL_KEYS + MODEL_KEYS if model else EVAL_KEYS)
                residual = value["data_residual_q"]
                data = float(np.sum(residual ** 2) / 512)
                mesh = float(10.0 * np.sum(value["mesh_prediction_q"] ** 2) / 256)
                ridge = float(1e-4 * np.sum(value["penalty_parameters"] ** 2))
                risk = np.mean((residual.reshape(2, 64, 4, 4) *
                    (units["target_scale"] / units["output_scale"])) ** 2, axis=(1, 2))
                recovery_cost["saved_residual_objectives"] += 1
                recovery_cost["label_derived_residual_terms"] += residual.size
                return {"J": data + mesh + ridge, "data": data, "mesh": mesh, "ridge": ridge,
                    "risk_per_view_output": risk.tolist(), "risk_per_view_family": risk.reshape(2, 2, 2).mean(-1).tolist(),
                    "risk_per_family": risk.reshape(2, 2, 2).mean((0, 2)).tolist()}, value

            initial, initial_values = evaluation("initial_refit")
            full, full_values = evaluation("full_reference", model=False)
            old_cv, _ = evaluation("old_cv_reference")
            references = {"initial_refit": initial, "full": full, "old_cv": old_cv}
            if not rows:
                for arm, value in references.items():
                    for key, actual in value.items():
                        if actual != first_references[arm][key]:
                            raise ArithmeticError("available_original_reference_not_exact")
            function_checks = {}
            for label, saved, original_key in (("initial", initial_values, "initial_original_prediction"),
                    ("full", full_values, "full_original_prediction")):
                function_checks[label] = near(saved["prediction_q"] * units["target_scale"],
                    units[original_key].reshape(512, 4))
                recovery_cost["saved_prediction_unit_checks"] += 1
                recovery_cost["prediction_unit_scalar_values"] += 2048
            row = {"seed": seed, "model": name, "references": references, "steps": [],
                "metadata_status": "RECOVERED_FROM_ORIGINAL_ARRAYS", "function_checks": function_checks}
            current, current_values = initial, initial_values
            for index, block in enumerate(("A", "B", "A", "B", "A", "B", "A")):
                tag = f"step{index}_{block}"
                solver = group(tag + "_solver", SOLVER_KEYS)
                parameters = group(tag + "_proposal_parameters", MODEL_KEYS)
                proposal, proposal_values = evaluation(tag + "_proposal")
                for key in MODEL_KEYS:
                    if not np.array_equal(parameters[key], proposal_values[key]):
                        raise ArithmeticError("same_original_proposal_parameters")
                solution = solver["solution"]
                if block == "A":
                    pairs = ((parameters["basis"], current_values["basis"]),
                        (parameters["heads"], solution[:24].reshape(8, 3, 4)), (parameters["slow"], solution[-2:]))
                    design_shape = (994, 26)
                else:
                    pairs = ((parameters["heads"], current_values["heads"]),
                        (parameters["basis"], solution[:84].reshape(28, 3)), (parameters["slow"], solution[84:].reshape(2, 4)))
                    design_shape = (3976, 92)
                if any(not np.array_equal(left, right) for left, right in pairs):
                    raise ArithmeticError("exact_original_block_parameter_transition")
                spectrum = solver["singular_values"]
                threshold = max(design_shape) * np.finfo(np.float64).eps * spectrum[0]
                numerical_rank = int(np.count_nonzero(spectrum > threshold))
                if numerical_rank != design_shape[1]:
                    raise ArithmeticError("recovered_default_cutoff_full_rank")
                before_j = float(np.sum(solver["before_augmented_residual"] ** 2))
                after_j = float(np.sum(solver["augmented_residual"] ** 2))
                recovery_cost["augmented_residual_scalar_terms"] += solver["before_augmented_residual"].size + solver["augmented_residual"].size
                recovery_cost["augmented_target_position_terms"] += 4096
                event = {"index": index, "block": block, "before_J": current["J"], "proposal": proposal,
                    "design_shape": design_shape, "recomputed_numerical_rank": numerical_rank,
                    "singular_values": spectrum.tolist(), "default_rcond_threshold": float(threshold),
                    "stationarity_linf": float(abs(solver["stationarity"]).max()),
                    "original_augmented_before_J": before_j, "original_augmented_after_J": after_j,
                    "before_identity_error": near(np.asarray(before_j), np.asarray(current["J"])),
                    "after_identity_error": near(np.asarray(after_j), np.asarray(proposal["J"])),
                    "individual_original_timing": "MISSING_IN_COMPLETE_FORM"}
                selected, selected_values = proposal, proposal_values
                if block == "B":
                    qr = group(tag + "_qr_transport", QR_KEYS)
                    transported, transported_values = evaluation(tag + "_after_qr")
                    if not np.array_equal(qr["Q"], transported_values["basis"]):
                        raise ArithmeticError("exact_original_Q")
                    if not np.array_equal(qr["before_products"], proposal_values["coefficients"]) or not np.array_equal(
                            qr["after_products"], transported_values["coefficients"]):
                        raise ArithmeticError("exact_original_QR_products")
                    event["after_qr"] = transported
                    event["qr_measured_J_difference"] = transported["J"] - proposal["J"]
                    event["qr_prediction_linf"] = near(transported_values["prediction_q"], proposal_values["prediction_q"])
                    event["qr_saved_basis_spectrum"] = qr["basis_singular_values"].tolist()
                    selected, selected_values = transported, transported_values
                if not (proposal["J"] <= current["J"] and selected["J"] <= current["J"]):
                    raise ArithmeticError("original_strict_acceptance_not_reproduced")
                event["strict_acceptance_reproduced"] = True
                recovery_cost["reproduced_accepted_" + block] += 1
                current, current_values = selected, selected_values
                row["steps"].append(event)
            final = group("final", MODEL_KEYS + EVAL_KEYS)
            if any(not np.array_equal(final[key], current_values[key]) for key in final):
                raise ArithmeticError("final_original_parameters_and_residuals_differ")
            row["final"] = current
            row["final_to_initial_J"] = current["J"] / initial["J"]
            row["final_to_full_J"] = current["J"] / full["J"]
            row["final_to_old_cv_J"] = current["J"] / old_cv["J"]
            row["final_to_old_cv_risk"] = (np.asarray(current["risk_per_family"]) / np.asarray(old_cv["risk_per_family"])).tolist()
            row["original_configuration_time"] = "MISSING"
            rows.append(row)
    if expected != set(arrays) or recovery_cost["saved_residual_objectives"] != 104:
        raise ValueError("exact_complete_original_roster")
    check_sources()
    result = {"schema": "hepta.K3-original-array-metadata-recovery.v1", "rows": rows, "original_array_index": array_index,
        "original_complete_cost": original_cost, "recovery_cost": recovery_cost, "original_job_state": "FAILED_EXIT_1",
        "original_execution": json.loads((ORIGINAL / "EXECUTION.json").read_text()), "source_pins": PINS,
        "source_commit": args.source_commit, "original_numerical_source_commit": "4e40ef61a87e0a1f76560cdcf2f6561c0e57b51a",
        "new_fits": 0, "new_svd": 0, "new_qr": 0, "new_encoder_steps": 0, "new_future_arrays_read": 0,
        "original_internal_final_wall": "MISSING", "original_per_configuration_wall": "MISSING",
        "authority": "UNANCHORED", "utility": "HOLD", "adoption": "HOLD", "retention": "NOT_ASSESSED",
        "old_clock_observed": 5, "old_clock_unknown": 1, "original_unknown_execution_cost": "UNKNOWN",
        "pid": os.getpid(), "python": sys.version, "numpy": np.__version__, "seconds": time.perf_counter() - began,
        "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    write(args.output / "RECOVERED_RESULTS.json", result)
    write(args.output / "MANIFEST.json", {p.name: digest(p) for p in args.output.iterdir() if p.is_file()})
    print(json.dumps({"recovery_cost": recovery_cost, "seconds": result["seconds"], "pid": os.getpid(), "rows": [
        {key: row[key] for key in ("seed", "model", "references", "final", "final_to_initial_J",
            "final_to_full_J", "final_to_old_cv_J", "final_to_old_cv_risk")} for row in rows]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    recovery_cost = {key: 0 for key in ("decoded_arrays", "decoded_bytes", "saved_residual_objectives", "label_derived_residual_terms",
        "saved_prediction_unit_checks", "prediction_unit_scalar_values", "augmented_residual_scalar_terms",
        "augmented_target_position_terms", "reproduced_accepted_A", "reproduced_accepted_B")}
    try:
        main(args, recovery_cost)
    except BaseException as error:
        if args.output.exists():
            write(args.output / "RECOVERY_FAILURE.json", {"error": repr(error), "recovery_cost": recovery_cost,
                "new_fits": 0, "future_arrays_read": 0, "pid": os.getpid()})
        raise

