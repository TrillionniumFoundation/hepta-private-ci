"""Four fixed negative effective-coordinate probes using only new free forwards."""

import time

PROCESS_STARTED = time.perf_counter()

import argparse
import json
import os
from pathlib import Path
import platform
import shutil
import sys

for _thread_variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_thread_variable] = "1"

import numpy as np

from feedback_parent import digest, load_parent, save_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", type=Path, required=True)
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--fit-inputs", type=Path, required=True)
    parser.add_argument("--parent-results", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    for name in ("worker", "fixtures", "fit_inputs", "parent_results", "protocol", "output"):
        setattr(args, name, getattr(args, name).resolve())
    if args.output.exists() and any(args.output.iterdir()):
        raise ValueError("refusing to reuse a nonempty experiment directory")
    args.output.mkdir(parents=True, exist_ok=True)
    worker = None
    probes = []
    active = None
    try:
        specification = json.loads(args.protocol.read_text())
        if specification["schema"] != "hcsn.qvi.forward-feedback-editing.protocol.v4":
            raise ValueError("wrong v4 protocol")
        if specification["direction"]["factors"] != [-1.0, -0.5, -0.25, -0.125]:
            raise ValueError("unregistered direction factors")
        shutil.copyfile(args.protocol, args.output / "PROTOCOL.json")
        source_root = Path(__file__).resolve().parent
        sealed_sources = {}
        for relative, expected in specification["sealed_sources"].items():
            path = source_root.parents[2] / relative
            observed = digest(path)
            sealed_sources[relative] = {"sha256": observed, "matches_parent": observed == expected}
            if observed != expected:
                raise ValueError(f"sealed source changed: {relative}")
        # Import the reviewed receipt class only after verifying its source.
        sys.path.insert(0, str(source_root.parent / "reachable_inverse_20261221"))
        from run_reachable_inverse import Worker
        from force_solver import effective_coefficients

        raw_model = args.fixtures / "trained_raw.hcsnq"
        development = args.fixtures / "development_inputs.bin"
        inputs = {}
        for name, path, expected in (
            ("raw_model", raw_model, specification["model"]["sha256"]),
            ("fit_inputs", args.fit_inputs, specification["data"]["fit_sha256"]),
            ("development_inputs", development, specification["data"]["development_sha256"]),
            ("parent_archive", args.parent_results, specification["parent_v3"]["archive_sha256"]),
        ):
            observed = digest(path)
            inputs[name] = {"path": str(path), "sha256": observed, "matches_protocol": observed == expected}
            if observed != expected:
                raise ValueError(f"input identity mismatch: {name}")
        parent = load_parent(args.parent_results, specification, raw_model, args.fit_inputs,
                             args.output / "parent", effective_coefficients)
        raw_parameters = np.asarray(parent["raw_parameters"], dtype=np.float64)
        raw_coefficients = np.asarray(parent["raw_coefficients"], dtype=np.float64)
        direction = np.asarray(parent["direction"], dtype=np.float64)
        raw_fit = parent["raw_fit"]
        if raw_fit["correct"] != specification["selection"]["correct_reference"]:
            raise ValueError("reused raw fit correct count differs from protocol")
        source_files = [source_root / name for name in ("run_feedback_edit.py", "feedback_parent.py")]
        receipt = {
            "inputs": inputs, "protocol_sha256": digest(args.protocol),
            "worker_sha256": digest(args.worker), "sealed_sources": sealed_sources,
            "new_source_sha256": {str(path): digest(path) for path in source_files},
            "parent_verification": parent["receipt"], "python": sys.version,
            "numpy": np.__version__, "platform": platform.platform(),
            "blas_thread_limits": {name: os.environ[name] for name in (
                "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")},
            "official_test_opened": False,
        }
        save_json(args.output / "INPUT_RECEIPT.json", receipt)
        save_json(args.output / "DIRECTION.json", {
            "coordinate": "effective32", "parent_candidate": 3, "parent_scale": 0.125,
            "raw_coefficients": raw_coefficients.tolist(), "direction": direction.tolist(),
            "definition": "sealed parent candidate3 minus original raw effective coefficients",
            "positive_one_reused_observation": parent["positive_reference"],
            "new_positive_one_evaluation": False,
        })
        save_json(args.output / "RAW_FIT_REFERENCE.json", {
            "metrics": raw_fit, "source": "verified parent saved raw fit", "new_forward_examples": 0,
        })
        # Its second binary is never used: no reachability operation is called.
        worker = Worker(args.worker, args.worker, args.output)
        gain_bound = specification["direction"]["effective_gain_lower_bound"]
        threshold = specification["selection"]["minimum_ce_decrease"]
        for index, factor in enumerate(specification["direction"]["factors"]):
            probe_started = time.perf_counter()
            probe_dir = args.output / f"probe_{index}"
            probe_dir.mkdir()
            coefficients = raw_coefficients + factor * direction
            finite = bool(np.isfinite(coefficients).all())
            active = {"index": index, "factor": factor, "acceptable": False,
                      "coefficients_finite": finite,
                      "minimum_effective_gain": float(coefficients[:, 6:].min()) if finite else None,
                      "raw_fit_reference": raw_fit}
            if not finite:
                active["status"] = "rejected_nonfinite_coefficients"
                active["nonfinite_coordinates"] = np.argwhere(~np.isfinite(coefficients)).tolist()
            elif np.any(coefficients[:, 6:] < gain_bound):
                active["status"] = "rejected_gain_bound"
                active["effective_coefficients"] = coefficients.tolist()
            else:
                coefficient_path = probe_dir / "effective_coefficients.txt"
                np.savetxt(coefficient_path, coefficients, fmt="%.17g")
                model_path = probe_dir / "candidate.hcsnq"
                active["patch"] = worker.run("patch", raw_model, coefficient_path, model_path)
                if active["patch"].get("forbidden_changes") != 0:
                    raise RuntimeError("sealed patch reported a frozen parameter change")
                feature_path = probe_dir / "fit_features.csv"
                metrics = worker.run("features", model_path, args.fit_inputs, feature_path)
                active["fit"] = metrics
                active["ce_decrease"] = raw_fit["mean_ce"] - metrics["mean_ce"]
                active["correct_change"] = metrics["correct"] - raw_fit["correct"]
                active["acceptable"] = bool(
                    metrics["mean_ce"] < raw_fit["mean_ce"] - threshold
                    and metrics["correct"] >= specification["selection"]["correct_reference"])
                active["status"] = "acceptable" if active["acceptable"] else "rejected_free_fit_metrics"
                active["model_path"] = str(model_path)
                active["model_sha256"] = digest(model_path)
                active["feature_path"] = str(feature_path)
            active["probe_owner_seconds_before_record_write"] = time.perf_counter() - probe_started
            save_json(probe_dir / "PROBE.json", active)
            probes.append(active)
            active = None
        acceptable = [probe for probe in probes if probe["acceptable"]]
        chosen = min(acceptable, key=lambda probe: probe["fit"]["mean_ce"]) if acceptable else None
        selected_model = Path(chosen["model_path"]) if chosen else raw_model
        final_fit = chosen["fit"] if chosen else raw_fit
        final_model = args.output / "final.hcsnq"
        shutil.copyfile(selected_model, final_model)
        final_parameters = np.asarray(worker.run("inspect", final_model,
                                                 args.output / "final_parameters.json")["parameters"], dtype=np.float64)
        allowed = np.zeros(166, dtype=bool)
        allowed[24:28] = True
        allowed[36:44] = True
        allowed[48:68] = True
        changed = final_parameters.view(np.uint64) != raw_parameters.view(np.uint64)
        frozen_changes = int(np.count_nonzero(changed & ~allowed))
        if frozen_changes:
            raise RuntimeError("final model changed one of 134 frozen parameters")
        selection_seconds = time.perf_counter() - PROCESS_STARTED
        development_started = time.perf_counter()
        final_development = worker.run("evaluate", final_model, development,
                                       args.output / "final_development_features.csv")
        development_seconds = time.perf_counter() - development_started
        evaluated_probes = sum("fit" in probe for probe in probes)
        expected_omitted = 256 * evaluated_probes + 1495
        counters_ok = (worker.counters["omitted_forward_examples"] == expected_omitted
                       and all(value == 0 for name, value in worker.counters.items()
                               if name != "omitted_forward_examples"))
        if not counters_ok:
            raise RuntimeError("forward-only counter invariant failed")
        result = {
            "schema": "hcsn.qvi.forward-feedback-editing.results.v4",
            "execution_completed": True, "adaptive_continuation": True,
            "parameter_coordinate": "effective32", "direction_refitted": False,
            "positive_one_reexecuted": False, "baseline_reexecuted": False,
            "original_fit_reexecuted": False, "body_bp_or_jvp_calls": 0,
            "body_bp_jvp_vjp_calls": 0, "regression_solves": 0,
            "probe_count": len(probes), "evaluated_probe_count": evaluated_probes,
            "acceptable_probe_count": len(acceptable),
            "chosen_index": chosen["index"] if chosen else None,
            "chosen_factor": chosen["factor"] if chosen else None,
            "initial_fit": raw_fit, "final_fit": final_fit,
            "final_development": final_development, "development_evaluations": 1,
            "final_model_sha256": digest(final_model), "frozen_parameter_changes": frozen_changes,
            "mutable_parameter_changes": int(np.count_nonzero(changed & allowed)),
            "worker_counters": worker.counters, "counters_ok": counters_ok,
            "worker_calls": len(worker.calls),
            "worker_owner_wall_seconds": sum(call["owner_wall_seconds"] for call in worker.calls),
            "owner_seconds_through_selection": selection_seconds,
            "final_development_owner_seconds": development_seconds,
            "whole_process_seconds_before_summary_write": time.perf_counter() - PROCESS_STARTED,
            "positive_one_parent_observation": parent["positive_reference"],
            "verified_parent_costs": parent["parent_costs"],
            "parent_cost_references": specification["parent_cost_references"],
            "probes": probes, "scope": specification["interpretation_limits"],
        }
        save_json(args.output / "RESULTS.json", result)
        save_json(args.output / "TIMING.json", {
            "whole_process_seconds": time.perf_counter() - PROCESS_STARTED,
            "includes": "validation, all new worker calls/rejections, final evaluation, artifacts and RESULTS.json write",
            "excludes": "startup before timer, this receipt write/stdout, compiler/transport/archive and separately referenced parent costs",
        })
        print(json.dumps({key: value for key, value in result.items() if key != "probes"}, allow_nan=False))
    except BaseException as error:
        if active is not None:
            active.update(status="incomplete_execution_error", acceptable=False,
                          error_type=type(error).__name__, error=str(error),
                          probe_owner_seconds=time.perf_counter() - probe_started)
            save_json(probe_dir / "PROBE.json", active)
            probes.append(active)
        calls = worker.calls if worker is not None else []
        unknown = [entry["call"] for entry in calls if not entry["counters_known"]]
        save_json(args.output / "INCOMPLETE.json", {
            "schema": "hcsn.qvi.forward-feedback-editing.incomplete.v4",
            "execution_completed": False, "automatic_retry": False,
            "error_type": type(error).__name__, "error": str(error),
            "sealed_source_checks": locals().get("sealed_sources", {}),
            "input_checks": locals().get("inputs", {}),
            "worker_calls": calls, "known_worker_counter_subtotals": worker.counters if worker else {},
            "worker_counter_totals_complete": not unknown, "unknown_worker_calls": unknown,
            "unknown_work_is_not_zero": bool(unknown), "probes": probes,
            "parent_cost_references": locals().get("specification", {}).get("parent_cost_references"),
            "whole_process_seconds_before_incomplete_write": time.perf_counter() - PROCESS_STARTED,
        })
        save_json(args.output / "TIMING.json", {
            "execution_completed": False, "whole_process_seconds": time.perf_counter() - PROCESS_STARTED,
            "includes": "known validation/work, failed waits and incomplete receipt writing",
            "excludes": "this timing write and any externally continuing unknown work",
        })
        raise


if __name__ == "__main__":
    main()
