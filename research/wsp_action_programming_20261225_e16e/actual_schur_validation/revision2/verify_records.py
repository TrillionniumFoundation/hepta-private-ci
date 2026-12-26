import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[variable] = "1"
import argparse
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import signal
import time

import numpy
from evidence import bind_inputs, check_pin, identity, member, read_bytes, read_json, require


def interrupted(signum, frame):
    raise TimeoutError("Independent saved-record reconstruction boundary")


def reconstruct(hidden, readout, bias, mask):
    logits = readout @ hidden + bias
    belief = float(1 / (1 + numpy.exp(-numpy.clip(logits[3], -700, 700))))
    scores = numpy.array([0.0, float(logits[0]), float(logits[1]), float(logits[2]), 1 - 2 * belief, 2 * belief - 1], dtype="<f8")
    selected = int(numpy.argmax(numpy.where(mask, scores, -numpy.inf)))
    return logits, scores, selected


def analyze(options, progress):
    code = Path(__file__).resolve().parent
    protocol, protocol_identity = read_json(code / "PROTOCOL.json")
    source_freeze, source_identity = read_json(code / "SOURCE_FREEZE.json")
    descriptor, originals, input_members, unused_readouts, unused_models, bindings = bind_inputs(options, numpy, protocol, source_freeze)
    validation, validation_identity = read_json(options.validation / "RESULT.private.json")
    require(validation["completed"] is True and validation["validation_only"] is True, "Validation replay incomplete")
    check_pin(validation["protocol"], protocol_identity)
    check_pin(validation["source_freeze"], source_identity)
    family, family_identity = read_json(member(options.validation, validation["family"]["file"]), validation["family"])
    manifest, manifest_identity = read_json(member(options.validation, validation["records"]["file"]), validation["records"])
    labels = protocol["labels"]
    require(family["label_order"] == ["original", *labels] and manifest["label_order"] == labels and manifest["complete"] is True, "Recorded label axes differ")
    require(len(manifest["records"]) == len(input_members["cases"]) == 32, "Recorded world family differs")
    readouts = {}
    for label, pin in family["readouts"].items():
        payload, observed = read_bytes(member(options.validation, pin["file"]), pin)
        check_pin(observed, protocol["original_readout"] if label == "original" else protocol["parameter_family"][label]["readout"])
        readouts[label] = numpy.frombuffer(payload, dtype="<f8").reshape(4, 48)
    model, unused_model_identity = read_json(descriptor["model"], protocol["base_model"])
    bias = numpy.asarray(model["network"]["b2"], dtype="<f8")
    check_pin(identity(bias.tobytes()), family["fixed_b2"])
    totals = {label: {"states": 0, "action_changes": 0, "equal_world_logit_MSE": 0.0, "maximum_logit_error": 0.0} for label in labels}
    mismatch_counts = {"raw4_words": 0, "q_words": 0, "actions": 0}
    maximum_errors = {"raw4": 0.0, "q": 0.0}
    checks, state_count = 0, 0
    record_digest = hashlib.sha256()
    progress["phase"] = "independent_H48_to_logits_to_q_to_first_index_actions"
    for entry, planned in zip(manifest["records"], input_members["cases"], strict=True):
        require(all(entry[field] == planned[field] for field in ("name", "split", "states", "world", "action")), "Recorded source member binding differs")
        world, unused_identity = read_json(member(options.fresh, entry["world"]["file"]), entry["world"])
        old_actions, unused_identity = read_json(member(options.fresh, entry["action"]["file"]), entry["action"])
        payload, record_identity = read_bytes(member(options.validation, entry["record"]["file"]), entry["record"])
        record_digest.update(bytes.fromhex(record_identity["sha256"]))
        with numpy.load(io.BytesIO(payload), allow_pickle=False) as archive:
            arrays = {name: archive[name] for name in archive.files}
        size = entry["states"]
        shapes = {"hidden48": (size, 48), "masks": (size, 6), "original_raw4": (size, 4),
                  "original_q": (size, 6), "original_actions": (size,), "edited_raw4": (6, size, 4),
                  "edited_q": (6, size, 6), "edited_actions": (6, size)}
        require(set(arrays) == set(shapes), "Private record fields differ")
        for name, shape in shapes.items():
            expected_dtype = "u1" if name in ("masks", "original_actions", "edited_actions") else "<f8"
            require(arrays[name].shape == shape and arrays[name].dtype == numpy.dtype(expected_dtype), "Private record shape or dtype differs")
            require(numpy.isfinite(arrays[name]).all(), "Nonfinite recorded value")
        require(numpy.array_equal(arrays["masks"], numpy.asarray(world["masks"], dtype="u1")), "Recorded legal masks differ from frozen world")
        hidden49 = numpy.column_stack((arrays["hidden48"], numpy.ones(size)))
        require(hashlib.sha256(hidden49.astype("<f8").tobytes()).hexdigest() == old_actions["hidden49_sha256"], "Recorded hidden features differ from original cached identity")
        require(hashlib.sha256(arrays["original_raw4"].tobytes()).hexdigest() == old_actions["parent_output_sha256"], "Recorded parent outputs differ from original cached identity")
        for position in range(size):
            for label_index, label in enumerate(["original", *labels]):
                logits, scores, selected = reconstruct(arrays["hidden48"][position], readouts[label], bias, arrays["masks"][position])
                raw_saved = arrays["original_raw4"][position] if label_index == 0 else arrays["edited_raw4"][label_index - 1, position]
                scores_saved = arrays["original_q"][position] if label_index == 0 else arrays["edited_q"][label_index - 1, position]
                selected_saved = int(arrays["original_actions"][position] if label_index == 0 else arrays["edited_actions"][label_index - 1, position])
                mismatch_counts["raw4_words"] += int(numpy.count_nonzero(logits.view("<u8") != raw_saved.view("<u8")))
                mismatch_counts["q_words"] += int(numpy.count_nonzero(scores.view("<u8") != scores_saved.view("<u8")))
                mismatch_counts["actions"] += selected != selected_saved
                maximum_errors["raw4"] = max(maximum_errors["raw4"], float(numpy.max(numpy.abs(logits - raw_saved))))
                maximum_errors["q"] = max(maximum_errors["q"], float(numpy.max(numpy.abs(scores - scores_saved))))
                checks += 1
        for label_index, label in enumerate(labels):
            differences = arrays["edited_raw4"][label_index] - arrays["original_raw4"]
            totals[label]["states"] += size
            totals[label]["action_changes"] += int(numpy.count_nonzero(arrays["edited_actions"][label_index] != arrays["original_actions"]))
            totals[label]["equal_world_logit_MSE"] += math.fsum(float(row @ row) for row in differences) / (32 * size)
            totals[label]["maximum_logit_error"] = max(totals[label]["maximum_logit_error"], float(numpy.max(numpy.abs(differences))))
        state_count += size
        progress["states_checked"] = state_count
    require(mismatch_counts["actions"] == 0 and max(maximum_errors.values()) <= 1e-12, "Saved-state reconstruction mismatch")
    comparison = {}
    for label, values in totals.items():
        old = originals["RESULT.private.json"]["probe"]["labels"][label]
        recorded = validation["summaries"][label]
        require(values["states"] == old["states"] == recorded["states"] and values["action_changes"] == old["action_changes"] == recorded["action_changes"], "Independently aggregated action counts differ")
        differences = {field: abs(values[field] - old[field]) for field in ("equal_world_logit_MSE", "maximum_logit_error")}
        require(all(value <= 1e-12 for value in differences.values()), "Independently aggregated numerical errors differ")
        require(all(abs(values[field] - recorded[field]) <= 1e-12 for field in differences), "Saved replay summary differs")
        comparison[label] = {"exact_action_count_match": True, "absolute_metric_errors_to_original": differences}
    total_output_bytes = sum(path.stat().st_size for path in options.validation.rglob("*") if path.is_file())
    require(total_output_bytes <= protocol["limits"]["output_bytes"], "Replay output allowance exceeded")
    read_bytes(options.validation / "RESULT.private.json", validation_identity)
    return {"schema": "actual-schur-independent-record-reconstruction-v1", "completed": True,
            "worlds": 32, "physical_states": state_count, "labels": labels, "models_including_original": 7,
            "state_model_checks": checks, "word_or_action_mismatches": mismatch_counts, "maximum_absolute_errors": maximum_errors,
            "summaries": totals, "comparison_to_original": comparison, "validation_output_bytes": total_output_bytes,
            "identities": {"validation_RESULT": validation_identity, "protocol": protocol_identity, "source_freeze": source_identity,
                           "family": family_identity, "records_manifest": manifest_identity, "ordered_records_sha256": record_digest.hexdigest()},
            "new_Actor_calls": 0, "new_worlds": 0, "new_fits": 0, "new_PMFS": 0,
            "original_edited_statewise_history_was_not_saved": True,
            "historical_claim": "New explicitly pinned same-input replay plus independent reconstruction; not proof that the original run had these pins or statewise records"}


def main():
    parser = argparse.ArgumentParser(description="Independent arithmetic reconstruction from saved Schur state records; never loads original Actor definitions.")
    parser.add_argument("--validation", type=Path, required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--fresh", type=Path, required=True)
    parser.add_argument("--code-root", type=Path, required=True)
    options = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (11, 12))
    resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(20)
    started, progress = time.process_time(), {"phase": "fixed_pins"}
    try:
        result = analyze(options, progress)
    except BaseException as error:
        result = {"completed": False, "error_type": type(error).__name__, "error": str(error), "progress": progress, "new_Actor_calls": 0}
    finally:
        signal.alarm(0)
    result.update(analysis_CPU_seconds=time.process_time() - started, process_CPU_seconds=time.process_time())
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
