import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[variable] = "1"
import argparse
from collections import Counter
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import resource
import signal
import time
import traceback

import numpy
from evidence import Evidence, bind_inputs, identity, member, read_json, require


def interrupted(signum, frame):
    raise TimeoutError("Frozen validation-only resource boundary")


def main():
    parser = argparse.ArgumentParser(description="Same32world/six-label original-Actor validation only; no refit, reselection or new worlds.")
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--fresh", type=Path, required=True)
    parser.add_argument("--code-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    options = parser.parse_args()
    code = Path(__file__).resolve().parent
    protocol, protocol_identity = read_json(code / "PROTOCOL.json")
    source_freeze, source_freeze_identity = read_json(code / "SOURCE_FREEZE.json")
    options.output.mkdir(parents=True, exist_ok=False, mode=0o700)
    evidence = Evidence(options.output, protocol["limits"]["output_bytes"])
    resource.setrlimit(resource.RLIMIT_CPU, (42, 44))
    resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(70)
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    started = time.process_time()
    counts, progress, entries = Counter(), {"phase": "all_dependencies_before_forward"}, []
    try:
        descriptor, originals, members, readouts, models, bindings = bind_inputs(options, numpy, protocol, source_freeze)
        labels = protocol["labels"]
        evidence.save("INTENT.private.json", {"protocol": protocol_identity, "source_freeze": source_freeze_identity,
                      "bindings": bindings, "Actor_calls_before_intent": 0, "new_experiment_selection": False,
                      "historical_sources_unchanged": True})
        family = {label: evidence.save("readouts/" + ("%02d" % index) + ".f64le", readouts[label].astype("<f8").tobytes(), binary=True)
                  for index, label in enumerate(["original", *labels])}
        family_pin = evidence.save("FAMILY_BEFORE_FORWARD.private.json", {"label_order": ["original", *labels], "readouts": family,
                                  "base_model": protocol["base_model"], "fixed_b2": identity(numpy.asarray(models["original"]["network"]["b2"], dtype="<f8").tobytes())})
        wrapper_path = descriptor["materials"] / "fresh_interfaces_4304.py"
        specification = importlib.util.spec_from_file_location("schur_validation_original_interfaces", wrapper_path)
        wrapper = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(wrapper)
        interfaces = wrapper.load_interfaces(numpy, descriptor["materials"] / "source_closure")
        original_actor = interfaces.Actor(models["original"])
        actors = {label: interfaces.Actor(models[label]) for label in labels}
        summaries = {label: {"states": 0, "action_changes": 0, "equal_world_logit_MSE": 0.0, "maximum_logit_error": 0.0} for label in labels}
        progress["phase"] = "fixed_original_Actor_replay"
        for case in members["cases"]:
            world, unused_identity = read_json(member(options.fresh, case["world"]["file"]), case["world"])
            old_actions, unused_identity = read_json(member(options.fresh, case["action"]["file"]), case["action"])
            require(len(world["states"]) == len(world["masks"]) == case["states"], "Pinned world state count differs")
            size = case["states"]
            hidden_rows = numpy.empty((size, 48), dtype="<f8")
            masks = numpy.asarray(world["masks"], dtype="u1")
            original_raw = numpy.empty((size, 4), dtype="<f8")
            original_scores = numpy.empty((size, 6), dtype="<f8")
            original_choices = numpy.empty(size, dtype="u1")
            edited_raw = numpy.empty((6, size, 4), dtype="<f8")
            edited_scores = numpy.empty((6, size, 6), dtype="<f8")
            edited_choices = numpy.empty((6, size), dtype="u1")
            world_errors = Counter()
            for position, state in enumerate(world["states"]):
                mass, bank, public = original_actor.represent(world["public"], state)
                hidden = numpy.tanh(original_actor.network["w1"] @ numpy.r_[public, mass, bank] + original_actor.network["b1"])
                hidden_rows[position] = hidden
                prediction = original_actor.predict(world["public"], state)
                counts["original_Actor_predict_calls"] += 1
                original_raw[position] = [*prediction["q"][1:4], prediction["logit"]]
                original_scores[position] = prediction["q"]
                original_choices[position] = int(numpy.argmax(numpy.where(masks[position], original_scores[position], -numpy.inf)))
                require(original_raw[position].tobytes() == (original_actor.network["w2"] @ hidden + original_actor.network["b2"]).astype("<f8").tobytes(), "Original Actor raw-logit qualification differs")
                for label_index, (label, actor) in enumerate(actors.items()):
                    candidate = actor.predict(world["public"], state)
                    counts["modified_Actor_predict_calls"] += 1
                    edited_raw[label_index, position] = [*candidate["q"][1:4], candidate["logit"]]
                    edited_scores[label_index, position] = candidate["q"]
                    require(edited_raw[label_index, position].tobytes() == (actor.network["w2"] @ hidden + actor.network["b2"]).astype("<f8").tobytes(), "Edited Actor raw-logit qualification differs")
                    selected = int(numpy.argmax(numpy.where(masks[position], edited_scores[label_index, position], -numpy.inf)))
                    edited_choices[label_index, position] = selected
                    difference = edited_raw[label_index, position] - original_raw[position]
                    summaries[label]["action_changes"] += selected != int(original_choices[position])
                    summaries[label]["states"] += 1
                    summaries[label]["maximum_logit_error"] = max(summaries[label]["maximum_logit_error"], float(numpy.max(numpy.abs(difference))))
                    world_errors[label] += float(difference @ difference)
            hidden49 = numpy.column_stack((hidden_rows, numpy.ones(size)))
            require(hashlib.sha256(hidden49.astype("<f8").tobytes()).hexdigest() == old_actions["hidden49_sha256"], "Preexisting hidden features differ")
            require(hashlib.sha256(original_raw.tobytes()).hexdigest() == old_actions["parent_output_sha256"], "Preexisting parent raw outputs differ")
            original_e6 = bytes.fromhex(old_actions["actions"]["e6"])
            require(all(original_e6[index] == int(original_choices[physical]) for index, (physical, unused_fee) in enumerate(old_actions["keys"])), "Preexisting E6 action mapping differs")
            for label in labels:
                summaries[label]["equal_world_logit_MSE"] += world_errors[label] / (32 * size)
            buffer = io.BytesIO()
            numpy.savez_compressed(buffer, hidden48=hidden_rows, masks=masks, original_raw4=original_raw,
                                   original_q=original_scores, original_actions=original_choices,
                                   edited_raw4=edited_raw, edited_q=edited_scores, edited_actions=edited_choices)
            pin = evidence.save("records/" + case["name"] + ".private.npz", buffer.getvalue(), binary=True)
            entries.append({"name": case["name"], "split": case["split"], "states": size, "world": case["world"], "action": case["action"], "record": pin})
            counts["worlds_replayed"] += 1
            progress["worlds_completed"] = len(entries)
        original_result = originals["RESULT.private.json"]
        comparisons = {}
        for label, observed in summaries.items():
            expected = original_result["probe"]["labels"][label]
            require(observed["states"] == expected["states"] and observed["action_changes"] == expected["action_changes"], "Original aggregate action counts differ")
            differences = {field: abs(observed[field] - expected[field]) for field in ("equal_world_logit_MSE", "maximum_logit_error")}
            require(all(value <= protocol["absolute_float_tolerance"] for value in differences.values()), "Original aggregate errors differ")
            comparisons[label] = {"exact_action_count_match": True, "absolute_metric_differences": differences}
        records_pin = evidence.save("ALL_RECORDS.private.json", {"complete": True, "label_order": labels, "records": entries})
        result = {"completed": True, "validation_only": True, "family": family_pin, "records": records_pin,
                  "protocol": protocol_identity, "source_freeze": source_freeze_identity,
                  "summaries": summaries, "comparison_to_original": comparisons,
                  "original_statewise_edited_outputs_existed": False, "new_worlds": 0, "new_fits": 0,
                  "candidate_reselection": False, "new_gradient_steps": 0, "new_PMFS": 0, "production_adoption": False}
    except BaseException as error:
        result = {"completed": False, "validation_only": True, "error": repr(error), "traceback": traceback.format_exc(),
                  "progress": progress, "partial_record_pins": entries, "automatic_retry": False}
    finally:
        signal.alarm(0)
    result.update(CPU_seconds=time.process_time() - started, process_CPU_seconds=time.process_time(),
                  counts=dict(counts), bytes_before_result=evidence.used)
    evidence.save("RESULT.private.json", result, final=True)
    print(json.dumps({key: result[key] for key in ("completed", "CPU_seconds", "process_CPU_seconds", "counts")}))
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
