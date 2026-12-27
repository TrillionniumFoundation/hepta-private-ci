"""Frozen sequential memory study: complete data and updates, commit, then assess."""
import json
from pathlib import Path
import resource
import sys
import time
import traceback

from memory_assessment import assess
from memory_data import write_data
from memory_fit import fit_stream
from native_journal import JournaledNativeUpdates
from t7_contract import (ARMS, ORDER, append, digest, file_identity, native_protocol,
                         save, sync, validate_protocol)

ROOT = Path(__file__).resolve().parent


def verify_update_journal(path, protocol):
    completed, native_last, pending, identities = 0, 0, None, set()
    fields = ("seed", "arm", "block", "task", "visit", "update_phase", "step", "target_bank")
    with path.open("r") as stream:
        for line in stream:
            row = json.loads(line)
            key = tuple(row[field] for field in fields)
            if row["phase"] == "intent":
                if (pending is not None or key in identities or row["native_expected_count"] != 4
                        or row["native_sequence_first"] != native_last + 1):
                    raise AssertionError("Repeated, overlapping or noncontiguous update intent")
                pending = key
            elif row["phase"] == "returned":
                if pending != key or row["native_sequence_last"] != native_last + 4 or len(row["delta_q32"]) != 4:
                    raise AssertionError("Update return does not bind its four native operations")
                identities.add(key)
                pending, native_last, completed = None, native_last + 4, completed + 1
            else:
                raise AssertionError("Unexpected update journal phase")
    if pending is not None or completed != protocol["expected_gradient_updates"] or native_last != protocol["expected_native_calls"]:
        raise AssertionError("Incomplete actual update journal")
    expected = {(seed, arm, number, task, ORDER[:number + 1].count(task), "current", step,
                 1 if arm.startswith("fast_") else step % 2)
                for seed in protocol["replicate_seeds"] for arm in ARMS
                for number, task in enumerate(ORDER) for step in range(4)}
    expected |= {(seed, arm, number, task, ORDER[:number + 1].count(task),
                  "consolidation" if arm.startswith("fast_") else "replay", step,
                  "candidate_slow" if arm.startswith("fast_") else step)
                 for seed in protocol["replicate_seeds"] for arm in ARMS
                 for number, task in enumerate(ORDER) for step in range(2)}
    if identities != expected:
        raise AssertionError("Actual update identities differ from the complete five-arm schedule")
    return {"completed_gradient_updates": completed, "bound_native_calls": native_last,
            "all_expected_update_identities_present_once": True}


def verify_frozen_source():
    lock_path = ROOT / "SOURCE_LOCK.json"
    lock = json.loads(lock_path.read_text())
    if lock["schema"] != "hepta.cell.T7.source-lock.v1" or lock["training_or_native_run_before_freeze"]:
        raise ValueError("A reviewed T7 source lock is required before scientific execution")
    for name, identity in lock["files"].items():
        if Path(name).is_absolute() or ".." in Path(name).parts or file_identity(ROOT / name) != identity:
            raise ValueError("Frozen source differs: " + name)
    return file_identity(lock_path)


def verify_fit_budget(fits, receipt, protocol):
    expected = {(seed, arm) for seed in protocol["replicate_seeds"] for arm in ARMS}
    if len(fits) != 120 or {(fit["seed"], fit["arm"]) for fit in fits} != expected:
        raise AssertionError("Missing or repeated complete stream identity")
    counts = {"native_calls": 0, "gradient_updates": 0, "gradient_example_visits": 0,
              "new_train_presentations": 0, "selector_example_predictions": 0}
    schedule, family_inputs = {}, {}
    for fit in fits:
        if fit["seed"] in family_inputs and family_inputs[fit["seed"]] != fit["training_input_sha256"]:
            raise AssertionError("Arms did not receive identical successive Train/Select inputs")
        family_inputs[fit["seed"]] = fit["training_input_sha256"]
        if fit["native_calls"] != 192 or len(fit["blocks"]) != 8:
            raise AssertionError("A stream must complete eight blocks and 192 native returns")
        if fit["accepted_consolidations"] + fit["rejected_consolidations"] != 8:
            raise AssertionError("Every consolidation decision must remain in the record")
        for number, block in enumerate(fit["blocks"]):
            if block["task"] != ORDER[number] or block["block"] != number or block["native_calls"] != 24:
                raise AssertionError("Incomplete block identity or native budget")
            for key in counts:
                counts[key] += block[key]
            signature = digest({"buffer_ids": block["buffer_after_ids"], "select_ids": block["select_ids"],
                                "replay_ids": [row["ids"] for row in block["consolidation"]["replay_batches"]]})
            key = (fit["seed"], number)
            if key in schedule and schedule[key] != signature:
                raise AssertionError("Arms did not consume identical buffer/Select/replay queries")
            schedule[key] = signature
    expected_counts = {"native_calls": protocol["expected_native_calls"],
                       "gradient_updates": protocol["expected_gradient_updates"],
                       "gradient_example_visits": protocol["expected_gradient_example_visits"],
                       "new_train_presentations": protocol["expected_train_example_presentations"],
                       "selector_example_predictions": protocol["expected_selector_example_predictions"]}
    if counts != expected_counts:
        raise AssertionError("Executed work differs from the equal-budget contract")
    if (receipt["calls"] != counts["native_calls"] or not receipt["journal"]["all_intents_completed"]
            or receipt["journal"]["intent_sequences"] != receipt["calls"]
            or receipt["journal"]["validated_return_sequences"] != receipt["calls"]):
        raise AssertionError("Native intent/validated-return accounting is incomplete")
    return counts


def execute(output, protocol):
    total_cpu, total_wall = time.process_time(), time.perf_counter()
    data_receipt = write_data(output, protocol)
    fit_cpu, fit_wall = time.process_time(), time.perf_counter()
    fits = []
    native = JournaledNativeUpdates(native_protocol(protocol), output / "NATIVE_CALLS.jsonl")
    try:
        with (output / "TRAIN_SELECT.jsonl").open("r") as training, (output / "UPDATES.jsonl").open("xb") as updates, \
                (output / "BLOCKS.jsonl").open("xb") as blocks, (output / "STREAMS.jsonl").open("xb") as streams:
            for expected_seed, line in zip(protocol["replicate_seeds"], training, strict=True):
                family = json.loads(line)
                if family["seed"] != expected_seed:
                    raise ValueError("Training family order differs")
                for arm in ARMS:
                    fit = fit_stream(family, arm, protocol, native, updates, blocks)
                    fits.append(fit)
                    append(streams, fit, durable=True)
            for stream in (updates, blocks, streams):
                sync(stream)
        receipt = native.receipt()
        counts = verify_fit_budget(fits, receipt, protocol)
        update_verification = verify_update_journal(output / "UPDATES.jsonl", protocol)
        if file_identity(output / "NATIVE_CALLS.jsonl") != {
                "bytes": receipt["journal"]["bytes"], "sha256": receipt["journal"]["sha256"]}:
            raise AssertionError("Actual native journal differs from the receipt")
        save(output / "FIT_RESULTS.json", fits)
        save(output / "NATIVE_RECEIPT.json", receipt)
    finally:
        native.close()
    fitting = {"cpu_seconds": time.process_time() - fit_cpu, "wall_seconds": time.perf_counter() - fit_wall,
               "executed_counts": counts, "streams": len(fits), "native_instance_closed": True,
               "update_journal_verification": update_verification}
    save(output / "FITTING_COST.json", fitting)
    for name, identity in data_receipt["files"].items():
        if file_identity(output / name) != identity:
            raise AssertionError("Raw data changed during training")
    committed_names = ["TRAIN_SELECT.jsonl", "EVALUATION.jsonl", "GENERATOR_PROVENANCE.jsonl",
                       "DATA_RECEIPT.json", "UPDATES.jsonl", "BLOCKS.jsonl", "STREAMS.jsonl",
                       "FIT_RESULTS.json", "NATIVE_CALLS.jsonl", "NATIVE_RECEIPT.json", "FITTING_COST.json"]
    save(output / "FIT_COMMIT.json", {"schema": "hepta.cell.T7.fit-commit.v1", "all_streams_complete": True,
         "native_closed": True, "held_out_assessment_has_started": False,
         "files": {name: file_identity(output / name) for name in committed_names},
         "sequence_scope": "Same-operator software order, not an independent custody attestation"})
    result = assess(output, fits, protocol)
    summary = {"schema": "hepta.cell.T7.result.v1", "expected_execution_budget_complete": True,
               "scientific_superiority_or_production_qualification": False,
               "counts": counts, "data_generation": data_receipt, "fitting": fitting,
               "primary_comparison": result["comparisons"]["primary_final_durable_guarded_minus_fixed"],
               "guard_diagnostics": result["guard_diagnostics"],
               "total_cpu_seconds": time.process_time() - total_cpu,
               "total_wall_seconds": time.perf_counter() - total_wall,
               "peak_process_rss_kib_linux": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               "all_results_kept_including_failures_of_learning_hypotheses": True,
               "production_owner_or_adoption_authority": False}
    save(output / "SUMMARY.json", summary)
    return summary


def main():
    output = ROOT / "results"
    # A prior incomplete or completed run is never overwritten or resumed here.
    output.mkdir(exist_ok=False)
    try:
        identity = verify_frozen_source()
        protocol = validate_protocol(json.loads((ROOT / "PROTOCOL.json").read_text()))
        save(output / "START.json", {"schema": "hepta.cell.T7.start.v1", "source_lock": identity,
             "protocol": file_identity(ROOT / "PROTOCOL.json"), "python": sys.version,
             "started_unix": time.time(), "learning_or_native_started": False})
        result = execute(output, protocol)
        print(json.dumps({"expected_execution_budget_complete": result["expected_execution_budget_complete"],
                          "primary_comparison": result["primary_comparison"],
                          "guard_diagnostics": result["guard_diagnostics"]}, sort_keys=True))
    except BaseException:
        failure = {"schema": "hepta.cell.T7.failure.v1", "exception": traceback.format_exc(),
                   "partial_native_intents_may_have_executed": True,
                   "resume_or_retry_authorized": False, "retain_all_partial_results": True}
        if not (output / "FAILURE.json").exists():
            save(output / "FAILURE.json", failure)
        raise


if __name__ == "__main__":
    main()
