"""Execute the adaptive v3 reachability continuation; all selection uses fit data."""

import time

PROCESS_STARTED = time.perf_counter()

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

for _thread_variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_thread_variable] = "1"

import numpy as np

V2_ROOT = Path(__file__).resolve().parent.parent / "inverse_force_20261221"
sys.path.insert(0, str(V2_ROOT))
from force_solver import effective_coefficients, fit_coefficients
from reachable_targets import diagnose_reachable, prepare_targets


def digest(path):
    hasher = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(block)
    return hasher.hexdigest()


def save_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + "\n")


class Worker:
    def __init__(self, executable, reachability_executable, root):
        self.executable = str(executable)
        self.reachability_executable = str(reachability_executable)
        self.root = root
        self.calls = []
        self.counters = {name: 0 for name in (
            "omitted_forward_examples", "retained_forward_examples", "forced_steps",
            "forced_law_attempts", "forced_phase_calls", "reachability_forward_attempts",
            "reachability_constraint_rows", "reachability_replay_rows")}
        (root / "calls").mkdir()

    def run(self, operation, *arguments):
        executable = self.reachability_executable if operation == "reachability" else self.executable
        command = [executable, operation, *(str(value) for value in arguments)]
        number = len(self.calls)
        prefix = self.root / "calls" / f"{number:03d}_{operation}"
        entry = {"call": number, "command": command, "returncode": None,
                 "owner_wall_seconds": None, "status": "started",
                 "counters_known": False, "stdout": str(prefix.with_suffix(".stdout")),
                 "stderr": str(prefix.with_suffix(".stderr"))}
        self.calls.append(entry)
        save_json(prefix.with_suffix(".json"), entry)
        started = time.perf_counter()
        report = None
        try:
            process = subprocess.run(command, capture_output=True, text=True, check=False)
            entry.update(returncode=process.returncode,
                         owner_wall_seconds=time.perf_counter() - started,
                         status="returned_unparsed")
            prefix.with_suffix(".stdout").write_text(process.stdout)
            prefix.with_suffix(".stderr").write_text(process.stderr)
            # This durable receipt precedes all stdout parsing and type checks.
            save_json(prefix.with_suffix(".json"), entry)
            if process.returncode != 0:
                raise RuntimeError("worker returned nonzero status")
            parsed = json.loads(process.stdout)
            if not isinstance(parsed, dict):
                raise ValueError("worker response must be a JSON object")
            json.dumps(parsed, allow_nan=False)
            expected_operation = "features" if operation == "evaluate" else operation
            if parsed.get("operation") != expected_operation:
                raise ValueError("worker response operation differs from request")
            base_counters = {name for name in self.counters if not name.startswith("reachability_")}
            required = base_counters if operation == "collocate" else set()
            if operation == "reachability":
                required = set(self.counters)
            elif operation in ("features", "evaluate"):
                required = base_counters - {"forced_law_attempts"}
            for name in required:
                if name not in parsed or type(parsed[name]) is not int or parsed[name] < 0:
                    raise ValueError(f"missing or invalid worker counter: {name}")
            increments = {name: parsed.get(name, 0) for name in self.counters}
            if any(type(value) is not int or value < 0 for value in increments.values()):
                raise ValueError("invalid optional worker counter")
            for name, increment in increments.items():
                self.counters[name] += increment
            entry.update(report=parsed, counters_known=True, status="completed")
            report = parsed
        except BaseException as error:
            if entry["owner_wall_seconds"] is None:
                entry["owner_wall_seconds"] = time.perf_counter() - started
                prefix.with_suffix(".stdout").write_text("")
                prefix.with_suffix(".stderr").write_text(str(error))
            entry.update(status="failed_or_unknown", error_type=type(error).__name__,
                         error=str(error), counters_known=False)
            raise
        finally:
            save_json(prefix.with_suffix(".json"), entry)
            with (self.root / "WORKER_CALLS.jsonl").open("a") as stream:
                stream.write(json.dumps(entry, allow_nan=False) + "\n")
        return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", type=Path, required=True)
    parser.add_argument("--reachability-worker", type=Path, required=True)
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--fit-inputs", type=Path, required=True)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.worker = args.worker.resolve()
    args.reachability_worker = args.reachability_worker.resolve()
    args.fixtures = args.fixtures.resolve()
    args.fit_inputs = args.fit_inputs.resolve()
    args.output = args.output.resolve()
    specification = json.loads(args.protocol.read_text())
    if specification["schema"] != "hcsn.qvi.reachable-inverse-editing.protocol.v3":
        raise ValueError("wrong inverse-force protocol")
    if specification["selection"]["target_scales"] != [1.0, 0.5, 0.25, 0.125]:
        raise ValueError("worker and registered scales differ")
    raw_model = args.fixtures / "trained_raw.hcsnq"
    development = args.fixtures / "development_inputs.bin"
    expected = {
        "raw_model": (raw_model, specification["model"]["sha256"]),
        "fit_inputs": (args.fit_inputs, specification["data"]["fit_sha256"]),
        "development_inputs": (development, specification["data"]["development_sha256"]),
    }
    identities = {}
    for name, (path, wanted) in expected.items():
        observed = digest(path)
        identities[name] = {"path": str(path), "sha256": observed, "matches_protocol": observed == wanted}
        if observed != wanted:
            raise ValueError(f"input identity differs from preregistration: {name}")
    if args.output.exists() and any(args.output.iterdir()):
        raise ValueError("refusing to reuse a nonempty experiment directory")
    args.output.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(args.protocol, args.output / "PROTOCOL.json")
    source_root = Path(__file__).resolve().parent
    source_files = [source_root / name for name in (
        "reachability.rs", "reachable_targets.py", "run_reachable_inverse.py")]
    sealed_sources = {}
    for relative, wanted in specification["v2_sources"].items():
        path = source_root.parents[2] / relative
        observed = digest(path)
        sealed_sources[relative] = {"sha256": observed, "matches_v2": observed == wanted}
        if observed != wanted:
            raise ValueError(f"sealed v2 source changed: {relative}")
        source_files.append(path)
    receipt = {
        "inputs": identities, "protocol_sha256": digest(args.protocol),
        "worker_sha256": digest(args.worker),
        "reachability_worker_sha256": digest(args.reachability_worker),
        "sealed_v2_sources": sealed_sources, "adaptive_continuation": specification["continuation"],
        "baseline_reference": specification["baseline_reverse"],
        "source_sha256": {str(path): digest(path) for path in source_files},
        "python": sys.version, "numpy": np.__version__, "platform": platform.platform(),
        "blas_thread_limits": {name: os.environ[name] for name in (
            "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")},
        "official_test_opened": False,
    }
    save_json(args.output / "INPUT_RECEIPT.json", receipt)
    worker = Worker(args.worker, args.reachability_worker, args.output)
    try:
        raw_inspection = worker.run("inspect", raw_model, args.output / "raw_parameters.json")
        raw_parameters = np.array(raw_inspection["parameters"], dtype=np.float64)
        head = raw_parameters[76:156].reshape(8, 10)
        raw_anchor = effective_coefficients(raw_parameters)
        current_model = raw_model
        current_features = args.output / "initial_fit_features.csv"
        current_metrics = worker.run("features", current_model, args.fit_inputs, current_features)
        initial_metrics = current_metrics.copy()
        rounds = []
        candidates = []
        active_candidate = None
        target_seconds = 0.0
        regression_seconds = 0.0
        reachability_seconds = 0.0
        accepted_rounds = 0
        stop_reason = "maximum_rounds"
        selection = specification["selection"]
        for round_index in range(selection["maximum_rounds"]):
            round_dir = args.output / f"round_{round_index}"
            round_dir.mkdir()
            baseline_metrics = current_metrics.copy()
            target_started = time.perf_counter()
            table = np.loadtxt(current_features, delimiter=",", skiprows=1)
            indices, delta, head_state, target_record = prepare_targets(table, head, specification["feature_target"])
            raw_target_path = round_dir / "capped_feature_displacements.csv"
            with raw_target_path.open("w") as stream:
                for sample, row in zip(indices, delta):
                    stream.write(str(int(sample)) + "," + ",".join(format(value, ".17g") for value in row) + "\n")
            target_record["construction_seconds_including_raw_target_file"] = time.perf_counter() - target_started
            target_seconds += target_record["construction_seconds_including_raw_target_file"]
            save_json(round_dir / "HEAD_TARGETS.json", target_record)
            target_path = round_dir / "reachable_feature_displacements.csv"
            reachability_path = round_dir / "REACHABILITY.json"
            reachability_started = time.perf_counter()
            reachability = worker.run("reachability", current_model, args.fit_inputs,
                                      raw_target_path, target_path, reachability_path)
            reachability["stage_owner_seconds"] = time.perf_counter() - reachability_started
            reachability_seconds += reachability["stage_owner_seconds"]
            if not reachability["feasible"]:
                round_record = {"round": round_index, "baseline_fit": baseline_metrics,
                                "targets": target_record, "reachability": reachability,
                                "candidates": [], "chosen_candidate": None}
                rounds.append(round_record)
                save_json(round_dir / "ROUND.json", round_record)
                stop_reason = "reachability_round_rejected"
                break
            diagnostic_started = time.perf_counter()
            reachability_details = json.loads(reachability_path.read_text())
            adjusted_table = np.loadtxt(target_path, delimiter=",")
            target_record.update(diagnose_reachable(
                head_state, reachability_details, adjusted_table,
                specification["feature_target"], selection["target_scales"]))
            target_record["reachable_diagnostic_seconds"] = time.perf_counter() - diagnostic_started
            target_seconds += target_record["reachable_diagnostic_seconds"]
            save_json(round_dir / "FEATURE_TARGETS.json", target_record)
            round_candidates = []
            for scale_index, scale in enumerate(selection["target_scales"]):
                candidate_started = time.perf_counter()
                candidate_dir = round_dir / f"candidate_{scale_index}"
                candidate_dir.mkdir()
                record = {"round": round_index, "scale": scale, "index": scale_index,
                          "acceptable": False, "baseline_fit": baseline_metrics}
                active_candidate = record
                statistics_path = candidate_dir / "COLLOCATION.json"
                collocation = worker.run("collocate", current_model, args.fit_inputs,
                                         target_path, scale, statistics_path)
                record["collocation"] = collocation
                if not collocation["feasible"]:
                    record["status"] = "rejected_infeasible_target"
                else:
                    solve_started = time.perf_counter()
                    try:
                        regression = fit_coefficients(json.loads(statistics_path.read_text()),
                                                      raw_anchor, specification["drive_regression"])
                    except (ValueError, np.linalg.LinAlgError, ArithmeticError) as error:
                        regression = {"success": False, "failure_type": type(error).__name__,
                                      "failure_reason": str(error)}
                    solve_seconds = time.perf_counter() - solve_started
                    regression_seconds += solve_seconds
                    regression["owner_solver_seconds"] = solve_seconds
                    save_json(candidate_dir / "REGRESSION.json", regression)
                    record["regression_seconds"] = solve_seconds
                    if not regression["success"]:
                        record["status"] = "rejected_regression_failure"
                        record["regression_failure"] = regression.get("failure_reason", "no KKT-valid solution")
                    else:
                        coefficients_path = candidate_dir / "effective_coefficients.txt"
                        np.savetxt(coefficients_path, np.asarray(regression["coefficients"]), fmt="%.17g")
                        model_path = candidate_dir / "candidate.hcsnq"
                        record["patch"] = worker.run("patch", current_model, coefficients_path, model_path)
                        feature_path = candidate_dir / "fit_features.csv"
                        metrics = worker.run("features", model_path, args.fit_inputs, feature_path)
                        record["fit"] = metrics
                        record["ce_decrease"] = baseline_metrics["mean_ce"] - metrics["mean_ce"]
                        record["correct_change"] = metrics["correct"] - baseline_metrics["correct"]
                        record["acceptable"] = bool(
                            metrics["mean_ce"] < baseline_metrics["mean_ce"] - selection["minimum_ce_decrease"]
                            and metrics["correct"] >= baseline_metrics["correct"])
                        record["status"] = "acceptable" if record["acceptable"] else "rejected_free_fit_metrics"
                        record["model_path"] = str(model_path)
                        record["feature_path"] = str(feature_path)
                record["candidate_owner_seconds_before_record_write"] = time.perf_counter() - candidate_started
                save_json(candidate_dir / "CANDIDATE.json", record)
                candidates.append(record)
                round_candidates.append(record)
                active_candidate = None
            acceptable = [record for record in round_candidates if record["acceptable"]]
            chosen = min(acceptable, key=lambda record: record["fit"]["mean_ce"]) if acceptable else None
            round_record = {"round": round_index, "baseline_fit": baseline_metrics,
                            "targets": target_record, "reachability": reachability,
                            "candidates": round_candidates,
                            "chosen_candidate": chosen["index"] if chosen else None}
            rounds.append(round_record)
            save_json(round_dir / "ROUND.json", round_record)
            if chosen is None:
                stop_reason = "no_acceptable_candidate"
                break
            current_model = Path(chosen["model_path"])
            current_features = Path(chosen["feature_path"])
            current_metrics = chosen["fit"]
            accepted_rounds += 1
        selection_seconds = time.perf_counter() - PROCESS_STARTED
        final_model = args.output / "final.hcsnq"
        shutil.copyfile(current_model, final_model)
        final_parameters = np.asarray(worker.run("inspect", final_model,
                                                 args.output / "final_parameters.json")["parameters"])
        allowed = np.zeros(166, dtype=bool)
        allowed[24:28] = True
        allowed[36:44] = True
        allowed[48:68] = True
        changed = final_parameters.view(np.uint64) != raw_parameters.view(np.uint64)
        frozen_changes = int(np.count_nonzero(changed & ~allowed))
        if frozen_changes:
            raise RuntimeError("inverse editing changed frozen parameters")
        development_started = time.perf_counter()
        final_development = worker.run("evaluate", final_model, development,
                                       args.output / "final_development_features.csv")
        development_seconds = time.perf_counter() - development_started
        result = {
            "schema": "hcsn.qvi.reachable-inverse-editing.results.v3", "execution_completed": True,
            "adaptive_continuation": True, "baseline_reexecuted": False,
            "body_bp_or_jvp_calls": 0, "accepted_rounds": accepted_rounds,
            "candidate_count": len(candidates), "stop_reason": stop_reason,
            "initial_fit": initial_metrics, "final_fit": current_metrics,
            "final_development": final_development, "development_evaluations": 1,
            "frozen_parameter_changes": frozen_changes,
            "mutable_parameter_changes": int(np.count_nonzero(changed & allowed)),
            "final_model_sha256": digest(final_model), "worker_counters": worker.counters,
            "worker_calls": len(worker.calls), "worker_owner_wall_seconds": sum(call["owner_wall_seconds"] for call in worker.calls),
            "target_and_diagnostic_seconds": target_seconds, "regression_solver_seconds": regression_seconds,
            "reachability_stage_owner_seconds": reachability_seconds,
            "owner_seconds_through_selection": selection_seconds,
            "final_development_owner_seconds": development_seconds,
            "whole_process_seconds_before_summary_write": time.perf_counter() - PROCESS_STARTED,
            "rounds": rounds, "scope": specification["interpretation_limits"],
        }
        save_json(args.output / "RESULTS.json", result)
        save_json(args.output / "TIMING.json", {
            "whole_process_seconds": time.perf_counter() - PROCESS_STARTED,
            "includes": "input/source verification, all worker calls and rejected candidates, solves, final evaluation, artifacts and RESULTS.json write",
            "excludes": "Python startup before PROCESS_STARTED, this timing receipt write, final stdout, compiler/transfer/orchestration",
        })
        print(json.dumps({key: value for key, value in result.items() if key != "rounds"}, allow_nan=False))
    except BaseException as error:
        active = locals().get("active_candidate")
        partial_candidates = list(locals().get("candidates", []))
        if active is not None:
            active.update(status="incomplete_execution_error", acceptable=False,
                          error_type=type(error).__name__, error=str(error),
                          candidate_owner_seconds=time.perf_counter() - locals().get("candidate_started", PROCESS_STARTED))
            save_json(locals()["candidate_dir"] / "CANDIDATE.json", active)
            if not any(item is active for item in partial_candidates):
                partial_candidates.append(active)
        unknown_calls = [entry["call"] for entry in worker.calls if not entry["counters_known"]]
        incomplete = {
            "schema": "hcsn.qvi.reachable-inverse-editing.incomplete.v3",
            "execution_completed": False, "status": "incomplete; no automatic retry",
            "error_type": type(error).__name__, "error": str(error),
            "current_model": str(locals().get("current_model", raw_model)),
            "known_worker_counter_subtotals": worker.counters,
            "worker_counter_totals_complete": not unknown_calls,
            "unknown_worker_calls": unknown_calls,
            "unknown_work_is_not_zero": bool(unknown_calls),
            "worker_calls": worker.calls,
            "rounds": locals().get("rounds", []), "candidates": partial_candidates,
            "whole_process_seconds_before_incomplete_write": time.perf_counter() - PROCESS_STARTED,
        }
        save_json(args.output / "INCOMPLETE.json", incomplete)
        save_json(args.output / "TIMING.json", {
            "execution_completed": False,
            "whole_process_seconds": time.perf_counter() - PROCESS_STARTED,
            "includes": "completed owner work, failed worker waits, failure logs and INCOMPLETE.json write",
            "excludes": "this final timing receipt write and externally continuing unknown work",
        })
        raise


if __name__ == "__main__":
    main()
