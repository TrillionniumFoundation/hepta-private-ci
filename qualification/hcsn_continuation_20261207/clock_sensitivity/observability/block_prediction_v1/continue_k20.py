"""Fixed new17 B/QR/A cycles from immutable K3, with durable step readback."""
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

spec = importlib.util.spec_from_file_location("k20_frozen_inputs", Path(__file__).with_name("k20_inputs.py"))
inputs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inputs)
math = inputs.module("k20_math", "block_math.py")
journal = inputs.module("k20_journal", "step_journal.py")
diagnostics = inputs.module("k20_diagnostics", "k20_diagnostics.py")
gradient = inputs.module("k20_gradient", "diagnose_final_gradient.py")


def difference(after, before):
    return {key: after[key] - before[key] for key in after}


def one_step(g, model, current, current_saved, cycle, block, cost, arrays):
    began = time.perf_counter()
    captures = {name: {} for name in ("solver", "proposal", "qr", "after_qr")}
    event = {"cycle": cycle, "block": block, "before_J": current["J"], "accepted": False, "status": "FINITE_PROPOSAL"}
    selected_model, selected_record, selected_saved = model, current, current_saved
    stationarity = None
    try:
        proposal, solver, solver_arrays = math.solve(g, model, block, current["J"], cost, captures["solver"])
        event["solver"] = solver
        inputs.retain(arrays, "solver", solver_arrays, cost)
        inputs.retain(arrays, "proposal_parameters", proposal, cost)
        if not solver["numerically_full_rank"]:
            raise ArithmeticError("STOP_NUMERICAL_BLOCK_RANK")
        proposed, proposed_saved = math.evaluate(g, math.products(proposal, cost), proposal["slow"], cost, captures["proposal"])
        event["proposal"] = proposed
        inputs.retain(arrays, "proposal", {**proposal, **proposed_saved}, cost)
        event["proposal_identity_linf"] = inputs.compare(proposed["J"], solver["after_augmented_J"], "proposal_same_objective")
        accepted_model, accepted_record, accepted_saved = proposal, proposed, proposed_saved
        if block == "B":
            transported, qr, qr_arrays = math.qr_transport(proposal, cost, captures["qr"])
            event["qr"] = qr
            inputs.retain(arrays, "qr_transport", qr_arrays, cost)
            if transported is None:
                raise ArithmeticError(qr["status"])
            transported_record, transported_saved = math.evaluate(g, math.products(transported, cost), transported["slow"], cost, captures["after_qr"])
            event["after_qr"] = transported_record
            inputs.retain(arrays, "after_qr", {**transported, **transported_saved}, cost)
            event["qr_prediction_linf"] = inputs.compare(transported_saved["prediction_q"], proposed_saved["prediction_q"], "QR_same_prediction")
            event["qr_measured_J_difference"] = transported_record["J"] - proposed["J"]
            accepted_model, accepted_record, accepted_saved = transported, transported_record, transported_saved
        if proposed["J"] <= current["J"] and accepted_record["J"] <= current["J"]:
            selected_model, selected_record, selected_saved = accepted_model, accepted_record, accepted_saved
            event["accepted"] = True
            cost["accepted_" + block] += 1
            if block == "A":
                stationarity = solver_arrays["stationarity"].copy()
        else:
            event["status"] = "REJECTED_INCREASING_PROPOSAL"
            cost["rejected_increasing_proposals"] += 1
    except (ArithmeticError, np.linalg.LinAlgError) as error:
        event["status"] = "STOP_NUMERICAL_FAILURE"
        event["numeric_failure"] = repr(error)
        cost["numeric_stops"] += 1
    finally:
        for name, values in captures.items():
            inputs.retain(arrays, "raw_return_" + name, values, cost)
    inputs.retain(arrays, "accepted_state", {**selected_model, **selected_saved}, cost)
    event["accepted_objective"] = selected_record
    event["compute_seconds_including_capture"] = time.perf_counter() - began
    return selected_model, selected_record, selected_saved, event, stationarity


def main(args, cost, gradient_cost, state):
    began = time.perf_counter()
    args.output.mkdir(parents=True, exist_ok=False)
    inputs.check_sources(cost)
    recovered = json.loads(inputs.RECOVERED.read_text())
    original_rows = {(r["seed"], r["model"]): r for r in recovered["rows"]}
    old_gradients = json.loads(inputs.GRADIENT.read_text())
    upstream_path = Path(__file__).with_name("UPSTREAM_COST_LEDGER.json")
    upstream = json.loads(upstream_path.read_text())
    journal.write_new(args.output / "RUN_INTENT.json", journal.encode({"source_commit": args.source_commit,
        "cycles": list(range(4, 21)), "blocks": ["B", "A"], "source_pins": inputs.PINS,
        "upstream_cost_ledger_sha256": hashlib.sha256(upstream_path.read_bytes()).hexdigest(),
        "old_K3_state": "FAILED_METADATA_WITH_COMPLETE_NUMERICAL_ARRAYS", "new_future": 0}), cost)
    rows, reads = [], []
    state["rows"] = rows
    with ExitStack() as stack:
        train = stack.enter_context(np.load(inputs.TRAIN / "TRAIN.npz", allow_pickle=False))
        old = stack.enter_context(np.load(inputs.ORIGINAL, allow_pickle=False))
        for seed in (930823, 930827):
            target = inputs.read_array(train, "TRAIN", f"{seed}__target_10", cost, reads)
            for name in inputs.MODELS:
                started, before_cost, before_grad = time.perf_counter(), dict(cost), dict(gradient_cost)
                prefix = f"{seed}__{name}"
                directory = args.output / prefix
                directory.mkdir()
                original = original_rows[(seed, name)]
                model, original_saved, units, original_stationarity = inputs.initial(old, prefix, cost, reads)
                native = np.asarray([inputs.read_array(train, "TRAIN", prefix + f"__{dt}__aligned", cost, reads)
                    for dt in ("0.025", "0.0125")])
                g = math.geometry(native, target, units["channel"], units["full_scale"], units["target_scale"], units["output_scale"])
                initial_journal = journal.StepJournal(directory / "initial", {"prefix": prefix, "phase": "exact_K3_restore",
                    "source_npz": inputs.PINS[str(inputs.ORIGINAL)], "source_commit": args.source_commit}, cost)
                arrays = {}
                state["active"] = {"directory": str(initial_journal.path), "arrays": arrays}
                current, current_saved = math.evaluate(g, math.products(model, cost), model["slow"], cost)
                checks = {key: inputs.compare(current_saved[key], original_saved[key], "exact_K3_initial_" + key)
                    for key in inputs.EVAL_KEYS}
                checks["J"] = inputs.compare(current["J"], original["final"]["J"], "exact_K3_initial_J")
                inputs.retain(arrays, "initial", {**model, **current_saved}, cost)
                inputs.retain(arrays, "frozen_units", units, cost)
                inputs.retain(arrays, "original_A", {"stationarity": original_stationarity}, cost)
                initial_receipt = initial_journal.seal({"initial": current, "checks": checks,
                    "original_references": original["references"], "cost_before_seal": dict(cost)}, arrays)
                state["active"] = None
                prior = initial_receipt["manifest_sha256"]
                row = {"seed": seed, "model": name, "original_K3": original["final"], "initial": current,
                    "original_references": original["references"], "initial_checks": checks, "initial_checkpoint": initial_receipt,
                    "status": "COMPLETED_FIXED_17_CYCLES", "steps": []}
                rows.append(row)
                last_a = {"tag": "original_K3_step6_A", "stationarity": original_stationarity}
                stopped = False
                for cycle in range(4, 21):
                    for block in ("B", "A"):
                        step_before = dict(cost)
                        step = journal.StepJournal(directory / f"cycle{cycle:02d}_{block}",
                            {"prefix": prefix, "cycle": cycle, "block": block, "previous_checkpoint_sha256": prior,
                            "before_J": current["J"], "source_commit": args.source_commit, "cost_before": step_before}, cost)
                        arrays = {}
                        state["active"] = {"directory": str(step.path), "arrays": arrays}
                        chosen, record, values, event, stationarity = one_step(g, model, current, current_saved, cycle, block, cost, arrays)
                        event["previous_checkpoint_sha256"] = prior
                        event["cost_delta_before_seal"] = difference(cost, step_before)
                        receipt = step.seal(event, arrays)
                        # Advance only after complete metadata/arrays/manifest fsync and fresh readback.
                        model, current, current_saved = chosen, record, values
                        prior = receipt["manifest_sha256"]
                        if event["accepted"]:
                            last_a = None if block == "B" else {"tag": step.path.name, "stationarity": stationarity}
                        event["checkpoint"], event["cost_delta_with_seal"] = receipt, difference(cost, step_before)
                        row["steps"].append(event)
                        state["active"] = None
                        if event["status"] == "STOP_NUMERICAL_FAILURE":
                            row["status"], stopped = event["status"], True
                            break
                    if stopped:
                        break
                final_journal = journal.StepJournal(directory / "final", {"prefix": prefix, "phase": "final_TRAIN_diagnostics",
                    "previous_checkpoint_sha256": prior, "source_commit": args.source_commit}, cost)
                arrays = {}
                state["active"] = {"directory": str(final_journal.path), "arrays": arrays}
                final_gradient, gradient_arrays = diagnostics.final_gradient(gradient, g, model, current_saved, last_a, gradient_cost)
                inputs.retain(arrays, "final", {**model, **current_saved}, cost)
                inputs.retain(arrays, "frozen_units", units, cost)
                inputs.retain(arrays, "gradient", gradient_arrays, cost)
                row.update({"final": current, "reference_comparisons": diagnostics.reference_comparisons(current, original),
                    "rounds": diagnostics.rounds(row["steps"], row["initial"]["J"]), "final_gradient": final_gradient,
                    "gradient_cost": difference(gradient_cost, before_grad), "seconds_before_final_checkpoint": time.perf_counter() - started})
                row["final_checkpoint"] = final_journal.seal({key: value for key, value in row.items() if key != "steps"}, arrays)
                state["active"] = None
                row["cost"] = difference(cost, before_cost)
                row["seconds_including_all_checkpoints"] = time.perf_counter() - started
    if len(rows) != 8 or cost["attempted_solves"] > 272 or cost["attempted_A"] > 136 or cost["attempted_B"] > 136:
        raise ValueError("fixed_K20_roster_and_budget")
    if cost["attempted_rank_svd"] > 136 or cost["attempted_qr"] > 136 or gradient_cost["gradient_points"] != 8:
        raise ValueError("fixed_K20_structure_and_diagnostic_cap")
    inputs.check_sources(cost)
    result = {"schema": "hepta.fixed-K3-to-K20-TRAIN-continuation.v1", "rows": rows, "cost_before_summary_io": dict(cost),
        "gradient_cost": gradient_cost, "array_reads": reads, "source_commit": args.source_commit, "source_pins": inputs.PINS,
        "original_K3_complete_cost": recovered["original_complete_cost"], "original_K3_status": "FAILED_EXIT_1_METADATA",
        "original_K3_timings_missing": ["complete_per_configuration", "complete_per_step", "internal_final_wall", "RSS", "input_decode_trace"],
        "metadata_recovery_cost": recovered["recovery_cost"], "original_final_gradient_cost": old_gradients["cost"],
        "upstream_cost_ledger": upstream, "parameter_coefficients": {"basis": 84, "heads": 96, "slow": 8, "stored_total": 188,
            "stored_total_is_strict_statistical_df": False, "fixed_basis_head": 104, "full_head": 904},
        "future_arrays_read": 0, "new_encoder_steps": 0, "new_teacher_calls": 0, "new_scientific_cohorts": 0,
        "authority": "UNANCHORED", "utility": "HOLD", "adoption": "HOLD", "retention": "NOT_ASSESSED",
        "old_clock_observed": 5, "old_clock_unknown": 1, "original_unknown_execution_cost": "UNKNOWN",
        "pid": os.getpid(), "python": sys.version, "numpy": np.__version__, "seconds_before_summary_io": time.perf_counter() - began,
        "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    journal.write_new(args.output / "RESULTS.json", journal.encode(result), cost)
    files = {str(p.relative_to(args.output)): {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
        for p in args.output.rglob("*") if p.is_file()}
    journal.write_new(args.output / "MANIFEST.json", journal.encode(files), cost)
    journal.sync_directory(args.output)
    print(json.dumps({"cost_including_summary_io": cost, "gradient_cost": gradient_cost,
        "cumulative_K3_plus_K20_solves": recovered["original_complete_cost"]["completed_solves"] + cost["completed_solves"],
        "seconds_including_summary_io": time.perf_counter() - began, "pid": os.getpid(),
        "maxrss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, "rows": [
            {"seed": r["seed"], "model": r["model"], "status": r["status"], "final": r["final"],
                "reference_comparisons": r["reference_comparisons"], "final_gradient_norms": r["final_gradient"]["norms"],
                "seconds": r["seconds_including_all_checkpoints"]} for r in rows]}, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    cost = inputs.new_cost()
    gradient_cost = {key: 0 for key in diagnostics.GRADIENT_COST_KEYS}
    state = {"active": None, "rows": []}
    try:
        main(args, cost, gradient_cost, state)
    except BaseException as error:
        if args.output.exists():
            active = state["active"]
            if active is not None:
                with (args.output / "PARTIAL_LAST_RETURN.npz").open("xb") as out:
                    np.savez_compressed(out, **active["arrays"])
                    out.flush()
                    os.fsync(out.fileno())
            journal.write_new(args.output / "FAILURE.json", journal.encode({"error": repr(error), "cost": cost,
                "gradient_cost": gradient_cost, "rows": state["rows"], "active_directory": None if active is None else active["directory"],
                "new_future": 0, "no_automatic_reexecution": True, "pid": os.getpid()}), cost)
            journal.sync_directory(args.output)
        raise
