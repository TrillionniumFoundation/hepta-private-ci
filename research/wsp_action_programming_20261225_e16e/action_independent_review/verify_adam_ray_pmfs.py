"""Reuse the frozen independent CDF/variational verifier on matched Adam rays."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import resource
import signal
import struct
import time
import zipfile

import verify_pmfs as independent

LAWS = independent.LAWS
METRICS = independent.METRICS
WORLDS = independent.WORLDS
CONTROLS = {"e6", "zero159", "teacher_support_adam"}
DIRECTIONS = {"root_adam", "teacher_support_adam", "teacher_support_no_extra_features_adam"}
require = independent.require
check_pin = independent.check_pin
fingerprint = independent.fingerprint
scalar = independent.scalar
decode_json = independent.decode_json


def verify(options):
    started = time.process_time()
    checked = independent.CheckedInputs()
    first_freeze = decode_json((options.first_review / "FIRST_REVIEW_FREEZE.json").read_bytes())
    for filename, expected in first_freeze["files"].items():
        checked.read(options.first_review / filename, expected, "frozen_first_review")
    require(Path(independent.__file__).read_bytes() == (options.first_review / "verify_pmfs.py").read_bytes(), "COMMON_VERIFIER_IDENTITY_MISMATCH")
    previous_review = decode_json((options.first_review / "AGGREGATE.public.json").read_bytes())
    require(previous_review["completed"] is True and previous_review["all_checks_passed"] is True, "FIRST_REVIEW_NOT_COMPLETE")
    first_pins = decode_json((options.first_review / "REVIEW_PINS.json").read_bytes())
    previous_frozen = checked.json(options.previous_evaluation / "PARAMETERS_FROZEN.json", first_pins["parameter_freeze"], "previous_parameter_freeze")
    previous_actions = checked.json(options.previous_evaluation / "ALL_ACTIONS_FROZEN.json", first_pins["action_freeze"], "previous_action_freeze")
    pins = decode_json(options.pins.read_bytes())
    result_bytes = checked.read(options.evaluation / "RESULT.json", pins["evaluation_result"], "completed_result")
    reported = decode_json(result_bytes)
    require(reported.get("completed") is True, "EVALUATION_NOT_COMPLETED")  # Before reading any ray PMF.
    labels = reported["labels"]
    require(len(labels) == 11 and len(set(labels)) == 11, "LABEL_COUNT_MISMATCH")
    require(set(reported["metrics"]) == set(LAWS), "LAW_SET_MISMATCH")
    intent = checked.json(options.evaluation / "INTENT.json", pins["evaluation_intent"], "evaluation_intent")
    frozen = checked.json(options.evaluation / "PARAMETERS_FROZEN.json", pins["parameter_freeze"], "parameter_freeze")
    action_freeze = checked.json(options.evaluation / "ALL_ACTIONS_FROZEN.json", pins["action_freeze"], "action_freeze")
    evaluator_bytes = checked.read(options.source / "evaluate.py", frozen["source"], "evaluator_source")
    check_pin(evaluator_bytes, intent["sources"]["evaluate.py"])
    for filename, expected in intent["sources"].items():
        checked.read(options.source / filename, expected, "matched_evaluation_source")
    contract = checked.json(options.source / "EVALUATION_PROTOCOL.json", frozen["evaluation_protocol"], "evaluation_protocol")
    require(contract == intent["contract"], "EVALUATION_CONTRACT_MISMATCH")
    require(set(contract["controls"]) == CONTROLS and set(contract["baselines"]) == {"e6", "zero159"}, "CONTROL_BASELINE_MISMATCH")
    protocol_bytes = checked.read(options.source / "MATCHED_ADAM_PROTOCOL.json", intent["sources"]["MATCHED_ADAM_PROTOCOL.json"], "ray_protocol")
    protocol = decode_json(protocol_bytes)
    require(protocol == intent["protocol"], "MATCHED_PROTOCOL_MISMATCH")
    require(set(protocol["directions"]) == DIRECTIONS, "DIRECTION_SET_MISMATCH")
    search_result = checked.json(options.search / "RESULT.private.json", frozen["source_search"], "completed_search_result")
    require(search_result["completed"] is True, "SEARCH_NOT_COMPLETE")
    require(reported["source_search"] == frozen["source_search"], "SEARCH_RESULT_BINDING_MISMATCH")
    search_manifest_bytes = checked.read(options.search / "FROZEN_PARAMETERS.private.json", frozen["search_manifest"], "search_parameter_freeze")
    check_pin(search_manifest_bytes, search_result["frozen_candidates"])
    search_manifest = decode_json(search_manifest_bytes)
    check_pin(protocol_bytes, search_manifest["protocol"])
    search_intent = checked.json(options.search / "INTENT.json", pins["search_intent"], "search_intent")
    require(search_intent["protocol"] == protocol, "SEARCH_PROTOCOL_MISMATCH")
    for filename, expected in search_intent["sources"].items():
        content = checked.read(options.source / filename, expected, "search_source")
        if filename == "matched_control.py":
            check_pin(content, search_manifest["source"])
    selected = search_manifest["candidates"]
    require(len(selected) == search_manifest["candidate_count"] == 8, "SELECTED_CANDIDATE_COUNT_MISMATCH")
    require(set(labels) == set(selected) | CONTROLS, "LABEL_SET_MISMATCH")
    require(set(frozen["parameters"]) == set(selected) | {"teacher_support_adam"}, "PARAMETER_SET_MISMATCH")
    require(frozen["parameters"] == action_freeze["parameter_pins"], "ACTION_PARAMETER_BINDING_MISMATCH")
    require(frozen["independent_law_used_for_parameter_selection"] is False, "PARAMETER_SELECTION_DECLARATION_MISMATCH")
    require(action_freeze["independent_law_used_to_choose_actions"] is False, "ACTION_SELECTION_DECLARATION_MISMATCH")
    archive_bytes = checked.read(options.fit, search_manifest["fit_archive"], "fit_archive")
    check_pin(archive_bytes, previous_frozen["fit_archive"])
    check_pin(archive_bytes, search_intent["input_fit"])
    with zipfile.ZipFile(options.fit) as archive:
        fit_result = decode_json(archive.read("RESULT.json"))
        fit_protocol = decode_json(archive.read("PROTOCOL.json"))
        require(fit_result["completed"] is True and fit_result["source_sha256"] == protocol["source_action_fit_sha256"], "FIT_SOURCE_BINDING_MISMATCH")
        require(fit_protocol["input_sha256"] == protocol["source_constraint_sha256"], "FIT_INPUT_BINDING_MISMATCH")
        directions = {name: archive.read(name + ".f64le") for name in DIRECTIONS}
        adam_bytes = archive.read("teacher_support_adam.f64le")
    for name, content in {**directions, "teacher_support_adam": adam_bytes}.items():
        check_pin(content, previous_frozen["parameters"][name])
        check_pin(content, {"sha256": fit_result["arms"][name]["sha256"]})
    check_pin(adam_bytes, frozen["parameters"]["teacher_support_adam"])
    radius = Fraction(protocol["radius"])
    expected_actions, positions, duplicate_groups = {}, {}, defaultdict(list)
    for name, entry in selected.items():
        direction, rule = name.split("__")
        require(direction in DIRECTIONS and rule in protocol["candidate_rules"], "CANDIDATE_RULE_INVALID")
        position = Fraction(entry["position"])
        require(0 <= position <= 1 and entry["kind"] in ("open_cell", "endpoint"), "RAY_POSITION_INVALID")
        content = checked.read(options.search / (name + ".f64le"), entry["parameters"], "selected_parameter")
        check_pin(content, frozen["parameters"][name])
        direction_values = struct.unpack("<159d", directions[direction])
        reconstructed = struct.pack("<159d", *(float(Fraction(value) * position) for value in direction_values))
        require(content == reconstructed, "ROUNDED_RAY_PARAMETER_MISMATCH")
        values = struct.unpack("<159d", content)
        require(all(math.isfinite(value) for value in values), "NONFINITE_PARAMETER")
        norm_squared = sum((Fraction(value) ** 2 for value in values), Fraction())
        require(norm_squared == Fraction(entry["exact_norm_squared"]) <= radius ** 2, "EXACT_RADIUS_FAILURE")
        expected_actions[name] = checked.read(options.search / (name + ".actions.private.bin"), entry["real_affine_actions"], "frozen_real_affine_actions")
        require(len(expected_actions[name]) == 80425, "EXPECTED_ACTION_COUNT_MISMATCH")
        positions[name] = {"t": scalar(position), "kind": entry["kind"], "parameter_identity": entry["parameters"]}
        duplicate_groups[entry["parameters"]["sha256"]].append(name)
    require(len(duplicate_groups) == 4, "UNIQUE_SELECTED_PARAMETER_COUNT_MISMATCH")
    scientific = checked.json(options.reference / "PROTOCOL.json", {"sha256": protocol["scientific_protocol_sha256"]}, "scientific_protocol")
    prior_protocol = checked.json(options.reference / "EVALUATION_PROTOCOL.json", {"sha256": protocol["prior_evaluation_protocol_sha256"]}, "prior_evaluation_protocol")
    for filename, expected in scientific["source_files"].items():
        checked.read(options.reference / filename, expected, "scientific_source")
    for filename, expected in scientific["shared_files"].items():
        checked.read(options.reference.parent / filename, expected, "shared_source")
    core_path = options.value_core or Path(scientific["original_value_core"]["file"])
    checked.read(core_path, scientific["original_value_core"], "value_core_source")
    eta = Fraction(scientific["risk"]["eta"])
    require(Fraction(scientific["fit"]["radius"]) == radius, "RADIUS_PROTOCOL_MISMATCH")
    for key, expected in (("alpha", Fraction(19, 20)), ("gamma", Fraction(1, 4)), ("cost_per_decision", Fraction(1, 100)), ("lambda_hinge", Fraction(5))):
        require(Fraction(scientific["risk"][key]) == expected, "RISK_COEFFICIENT_MISMATCH")
    dataset_root = options.dataset or Path(scientific["dataset_root"])
    prepared_root = options.prepared or Path(scientific["preparation_output"])
    dataset = checked.json(dataset_root / "DATASET.json", scientific["dataset"], "dataset_manifest")
    preparation = checked.json(options.reference / "PREPARATION_RESULT.json", prior_protocol["preparation"], "preparation_manifest")
    require(preparation["completed"] is True, "PREPARATION_NOT_COMPLETE")
    require(len(dataset["cases"]) == len(preparation["cases"]) == action_freeze["worlds"] == WORLDS, "WORLD_COUNT_MISMATCH")
    require(len(action_freeze["action_pins"]) == len(previous_actions["action_pins"]) == WORLDS, "ACTION_PIN_COUNT_MISMATCH")
    case_names = [case["name"] for case in dataset["cases"]]
    require(case_names == search_manifest["world_order"] and len(set(case_names)) == WORLDS, "SEARCH_WORLD_ORDER_MISMATCH")
    require(all(Path(name).name == name for name in case_names), "CASE_NAMES_INVALID")
    expected_filenames = {name + ".json.gz" for name in case_names}
    for directory in ("pmfs", "actions"):
        require({path.name for path in (options.evaluation / directory).iterdir()} == expected_filenames, "OUTPUT_FILE_SET_MISMATCH")
    for entry in dataset["global_arrays"].values():
        checked.read(dataset_root / entry["file"], entry, "global_array")
    terms = {law: {label: [] for label in labels} for law in LAWS}
    totals = {law: {label: {field: Fraction() for field in ("mean", "calls", "fees", "completion")} for label in labels} for law in LAWS}
    root_changes = {law: {baseline: {label: Counter(positive=0, negative=0, equal=0) for label in labels} for baseline in ("e6", "zero159")} for law in LAWS}
    mismatches = {name: Counter(all_states=0, roots=0, worlds=0) for name in selected}
    pmf_digest = hashlib.sha256()
    state_offset = local_pmfs = 0
    for ordinal, (case, prepared) in enumerate(zip(dataset["cases"], preparation["cases"], strict=True)):
        world = checked.json(dataset_root / case["world"]["file"], case["world"], "world")
        checked.read(dataset_root / case["features"]["file"], case["features"], "features")
        saved = checked.json(prepared_root / prepared["case"]["file"], prepared["case"], "prepared_case")
        require(case["name"] == prepared["name"] == saved["name"], "PREPARED_CASE_IDENTITY_MISMATCH")
        require(case["world"] == saved["world"] and case["features"] == saved["features"], "PREPARED_INPUT_IDENTITY_MISMATCH")
        keys = [(position, Fraction(fee)) for position, fee in saved["keys"]]
        require(keys and keys[0] == (0, 0) and keys == sorted(set(keys)), "FEE_STATE_KEYS_INVALID")
        require(len(keys) == search_manifest["world_states"][ordinal], "SEARCH_STATE_ORDER_MISMATCH")
        filename = case["name"] + ".json.gz"
        action_record = checked.json(options.evaluation / "actions" / filename, action_freeze["action_pins"][ordinal], "frozen_actions")
        previous_record = checked.json(options.previous_evaluation / "actions" / filename, previous_actions["action_pins"][ordinal], "previous_control_actions")
        require(set(action_record) == set(labels), "ACTION_LABEL_SET_MISMATCH")
        for control in CONTROLS:
            require(action_record[control] == previous_record[control], "CONTROL_ACTION_IDENTITY_MISMATCH")
        vectors = {label: bytes.fromhex(encoded) for label, encoded in action_record.items()}
        for label, vector in vectors.items():
            require(len(vector) == len(keys), "ACTION_STATE_COUNT_MISMATCH")
            require(all(0 <= selected_action < len(world["masks"][position]) and world["masks"][position][selected_action] for selected_action, (position, fee) in zip(vector, keys)), "ILLEGAL_FROZEN_ACTION")
            if label in selected:
                wanted = expected_actions[label][state_offset:state_offset + len(keys)]
                differences = [actual != expected for actual, expected in zip(vector, wanted, strict=True)]
                mismatches[label]["all_states"] += sum(differences)
                mismatches[label]["roots"] += differences[0]
                mismatches[label]["worlds"] += any(differences)
        for group in duplicate_groups.values():
            require(all(vectors[label] == vectors[group[0]] for label in group), "DUPLICATE_PARAMETER_ACTION_MISMATCH")
        state_offset += len(keys)
        pmf_bytes = checked.read(options.evaluation / "pmfs" / filename, role="review_time_pmf")
        pmf_digest.update(json.dumps([ordinal, fingerprint(pmf_bytes)], sort_keys=True, separators=(",", ":")).encode() + b"\n")
        pmfs = decode_json(pmf_bytes)
        require(set(pmfs) == set(LAWS), "PMF_LAW_SET_MISMATCH")
        for law in LAWS:
            require(set(pmfs[law]) == set(labels), "PMF_LABEL_SET_MISMATCH")
            for label in labels:
                record = pmfs[law][label]
                distribution = [(Fraction(reward), Fraction(probability)) for reward, probability in record["payoff"]]
                require(all(probability >= 0 for reward, probability in distribution), "NEGATIVE_PMF_MASS")
                require(sum((probability for reward, probability in distribution), Fraction()) == 1, "LOCAL_PMF_MASS_NOT_ONE")
                local_mean = sum((reward * probability for reward, probability in distribution), Fraction())
                require(local_mean == Fraction(record["mean"]), "LOCAL_PMF_MEAN_MISMATCH")
                local_calls, local_fees, local_completion = (Fraction(record[field]) for field in ("calls", "fees", "completion"))
                require(1 <= local_calls <= 7 and local_fees >= 0 and 0 <= local_completion <= 1, "LOCAL_EXPECTATION_RANGE_FAILURE")
                terms[law][label].extend(distribution)
                for field, value in (("mean", local_mean), ("calls", local_calls), ("fees", local_fees), ("completion", local_completion)):
                    totals[law][label][field] += value
                for baseline in ("e6", "zero159"):
                    delta = local_mean - Fraction(pmfs[law][baseline]["mean"])
                    root_changes[law][baseline][label]["positive" if delta > 0 else "negative" if delta < 0 else "equal"] += 1
                local_pmfs += 1
    require(state_offset == sum(search_manifest["world_states"]) == 80425, "AUGMENTED_STATE_COUNT_MISMATCH")
    require(local_pmfs == WORLDS * 22, "LOCAL_PMF_COUNT_MISMATCH")
    require(mismatches == reported["real_affine_action_mismatches"], "REPORTED_ACTION_MISMATCH_COUNT_WRONG")
    require(root_changes == reported["root_mean_changes"], "ROOT_MEAN_CHANGE_MISMATCH")
    unique_parameters = len({entry["sha256"] for entry in frozen["parameters"].values()})
    require(reported["counts"]["single_state_residual_forwards"] == unique_parameters * state_offset, "FORWARD_COUNT_IDENTITY_MISMATCH")
    require(reported["counts"]["identical_parameter_action_reuses"] == (len(frozen["parameters"]) - unique_parameters) * state_offset, "REUSE_COUNT_IDENTITY_MISMATCH")
    exact, metrics, certificates, auxiliary = {}, {}, {}, {}
    learned_search_hashes = previous_control_hashes = 0
    for law in LAWS:
        require(set(reported["metrics"][law]) == set(labels), "METRIC_LABEL_SET_MISMATCH")
        exact[law], metrics[law], certificates[law], auxiliary[law] = {}, {}, {}, {}
        for label in labels:
            means = {field: value / WORLDS for field, value in totals[law][label].items()}
            values, certificate = independent.variational_metrics(terms[law][label], means["calls"], eta)
            require(values["mean"] == means["mean"], "POOLED_MEAN_IDENTITY_MISMATCH")
            require(set(reported["metrics"][law][label]) == set(METRICS), "METRIC_SET_MISMATCH")
            for metric in METRICS:
                independent.compare_scalar(values[metric], reported["metrics"][law][label][metric])
                if label in CONTROLS:
                    require(scalar(values[metric]) == previous_review["metrics"][law][label][metric], "PREVIOUS_CONTROL_METRIC_MISMATCH")
                    previous_control_hashes += 1
            if law == "learned" and label in selected:
                require(set(selected[label]["metrics"]) <= set(METRICS), "SEARCH_METRIC_SET_MISMATCH")
                for metric, reported_value in selected[label]["metrics"].items():
                    independent.compare_scalar(values[metric], reported_value)
                    learned_search_hashes += 1
            exact[law][label] = values
            metrics[law][label] = {metric: scalar(value) for metric, value in values.items()}
            certificates[law][label] = certificate
            auxiliary[law][label] = {field: scalar(means[field]) for field in ("fees", "completion")}
    comparisons = {}
    for baseline in ("e6", "zero159"):
        comparisons[baseline] = {}
        for law in LAWS:
            comparisons[baseline][law] = {}
            require(set(reported["budgets"][law][baseline]) == set(labels), "BUDGET_LABEL_SET_MISMATCH")
            for label in labels:
                checks = independent.budget_checks(exact[law][label], exact[law][baseline])
                require(checks == reported["budgets"][law][baseline][label], "BUDGET_FLAG_MISMATCH")
                comparisons[baseline][law][label] = {"checks": checks, "all_four_pass": all(checks.values()),
                    "candidate_minus_baseline": {metric: scalar(exact[law][label][metric] - exact[law][baseline][metric]) for metric in METRICS[:4]}}
    outcomes = {label: all(comparisons[baseline][law][label]["all_four_pass"] for baseline in comparisons for law in LAWS) for label in selected}
    require((options.evaluation / "RESULT.json").read_bytes() == result_bytes, "RESULT_CHANGED_DURING_REVIEW")
    return {"schema": "matched-adam-ray-independent-pmf-review-v1", "completed": True, "all_checks_passed": True,
            "algorithm": "Unchanged frozen independent full-CDF quantile + exact Fraction variational CVaR formula; no reward-tail slicing",
            "labels": labels, "metrics": metrics, "budget_comparisons": comparisons, "variational_certificates": certificates,
            "all_two_laws_two_baselines_for_each_frozen_program": outcomes,
            "positions": positions, "duplicate_parameter_groups_all_labels_retained": dict(duplicate_groups),
            "saved_actual_vs_frozen_real_affine_action_mismatches": mismatches, "auxiliary_saved_expectations": auxiliary,
            "counts": {"worlds": WORLDS, "augmented_states": state_offset, "labels": 11, "selected_program_labels": 8,
                       "controls": 3, "unique_selected_parameter_vectors": len(duplicate_groups), "groups": 22,
                       "saved_local_PMF_records": local_pmfs, "pooled_mass_one_checks": 22, "exact_metric_hash_matches": 132,
                       "both_baselines_budget_boolean_matches": 176, "learned_search_metric_hash_matches": learned_search_hashes,
                       "previous_control_metric_hash_matches": previous_control_hashes, "parameter_action_labels_retained": 11},
            "provenance": {"review_anchors": pins, "reviewer": fingerprint(Path(__file__).read_bytes()),
                           "common_verifier": first_freeze["files"]["verify_pmfs.py"], "first_review": first_freeze["files"]["AGGREGATE.public.json"],
                           "checked_input_reads": checked.count, "checked_input_bytes": checked.byte_count,
                           "ordered_checked_content_digest_sha256": checked.digest.hexdigest(), "ordered_review_time_PMF_digest_sha256": pmf_digest.hexdigest(),
                           "PMF_prefreeze_hashes_available": False, "search_and_evaluation_source_parameter_action_input_pins_checked": True},
            "scope": {"finite_previously_exposed_development_only": True, "calls_validation": "exact aggregation of saved per-world expected calls; no independent state-graph rollout",
                      "action_comparison": "saved actual F64 actions versus pinned search expected actions; no new F64 forwards or ray sweep",
                      "independent_consumption_order": "frozen declarations and source structure, not runtime trace",
                      "search_optimality": "not independently rerun; no claim beyond the three frozen real-affine rays or all 159 parameters",
                      "PMF_binding_limit": "review-time PMF digest and original exact scalar identities; no original prefreeze PMF pins",
                      "previous_fit_negative_result_preserved": True, "new_fits": 0, "new_worlds": 0, "new_model_forwards": 0,
                      "ray_search_repetitions": 0, "candidate_selected": None, "production_adoption": False},
            "resources": {"CPU_seconds": time.process_time() - started, "CPU_hard_limit_seconds": 25, "wall_limit_seconds": 60,
                          "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("evaluation", "reference", "source", "search", "fit", "previous-evaluation", "first-review", "output"):
        parser.add_argument("--" + argument, type=Path, required=True)
    parser.add_argument("--pins", type=Path, default=Path(__file__).with_name("ADAM_RAY_REVIEW_PINS.json"))
    for argument in ("dataset", "prepared", "value-core"):
        parser.add_argument("--" + argument, type=Path)
    options = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (24, 25))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
    signal.signal(signal.SIGXCPU, independent.interrupted)
    signal.signal(signal.SIGALRM, independent.interrupted)
    signal.alarm(60)
    started_wall = time.monotonic()
    try:
        result = verify(options)
    except Exception as error:
        code = str(error) if type(error) in (ValueError, TimeoutError) and str(error).replace("_", "").isalnum() else type(error).__name__
        result = {"completed": False, "all_checks_passed": False, "error_code": code, "production_adoption": False}
    finally:
        signal.alarm(0)
    result["wall_seconds"] = time.monotonic() - started_wall
    options.output.mkdir(parents=True, exist_ok=True)
    with (options.output / "ADAM_RAY_AGGREGATE.public.json").open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: result[key] for key in ("completed", "all_checks_passed", "counts", "resources", "error_code") if key in result}, sort_keys=True))
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
