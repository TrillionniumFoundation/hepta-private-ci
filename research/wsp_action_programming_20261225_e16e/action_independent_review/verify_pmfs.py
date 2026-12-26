"""Read frozen inputs; independently aggregate exact PMFs. Standard library only."""
import argparse
import ast
from collections import Counter, defaultdict
from fractions import Fraction
import gzip
import hashlib
import json
import math
from pathlib import Path
import resource
import signal
import struct
import time
import zipfile

LAWS = ("learned", "independent")
SCOPES = ("root", "teacher_support", "teacher_support_no_extra_features")
CANDIDATES = tuple(scope + "_" + method for scope in SCOPES for method in ("direct", "adam"))
LABELS = set(CANDIDATES) | {"e6", "teacher", "zero159", "negative_support_direct", "prior_MSE_direct", "prior_MSE_adam"}
METRICS = ("mean", "pooled_CVaR95", "calls", "J", "F_eta", "eta_gap")
WORLDS = 177


def require(condition, code):
    if not condition:
        raise ValueError(code)


def fingerprint(content):
    return {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}


def check_pin(content, expected):
    actual = fingerprint(content)
    require(actual["sha256"] == expected["sha256"], "CONTENT_PIN_MISMATCH")
    require("bytes" not in expected or actual["bytes"] == expected["bytes"], "CONTENT_SIZE_MISMATCH")
    return actual


def decode_json(content):
    return json.loads(gzip.decompress(content) if content[:2] == b"\x1f\x8b" else content)


class CheckedInputs:
    def __init__(self):
        self.digest = hashlib.sha256()
        self.count = 0
        self.byte_count = 0

    def read(self, path, expected=None, role="input"):
        content = path.read_bytes()
        pin = check_pin(content, expected) if expected is not None else fingerprint(content)
        self.digest.update(json.dumps([role, pin], sort_keys=True, separators=(",", ":")).encode() + b"\n")
        self.count += 1
        self.byte_count += len(content)
        return content

    def json(self, path, expected=None, role="input"):
        return decode_json(self.read(path, expected, role))


def scalar(value):
    # Encoding matches the original scalar identity format, not its risk algorithm.
    absolute_numerator = abs(value.numerator)
    numerator_bytes = absolute_numerator.to_bytes((absolute_numerator.bit_length() + 7) // 8, "big")
    denominator_bytes = value.denominator.to_bytes((value.denominator.bit_length() + 7) // 8, "big")
    encoding = (bytes([value < 0]) + len(numerator_bytes).to_bytes(8, "big") + numerator_bytes
                + len(denominator_bytes).to_bytes(8, "big") + denominator_bytes)
    return {"display": float(value), "exact_rational_identity_sha256": hashlib.sha256(encoding).hexdigest()}


def compare_scalar(value, reported):
    require(scalar(value)["exact_rational_identity_sha256"] == reported["exact_rational_identity_sha256"], "EXACT_SCALAR_HASH_MISMATCH")
    require(float(value) == reported["display"], "DISPLAY_MISMATCH")
    require(Fraction(reported["lower"]) <= value <= Fraction(reported["upper"]), "DISPLAY_INTERVAL_MISMATCH")
    if "exact" in reported:
        require(value == Fraction(reported["exact"]), "REPORTED_RATIONAL_MISMATCH")


def variational_metrics(terms, calls, eta):
    """Full loss CDF quantile, then t + 20 E[(loss-t)+]; no tail-mass slicing.

    Exact integer common denominators accelerate Fraction arithmetic. Terms are
    unweighted per-world masses; the common mixture denominator includes 177.
    All equal loss atoms are coalesced before forming the complete CDF.
    """
    probability_denominator, loss_denominator = 1, eta.denominator
    for reward, probability in terms:
        probability_denominator = math.lcm(probability_denominator, probability.denominator)
        loss_denominator = math.lcm(loss_denominator, reward.denominator)
    mixture_denominator = WORLDS * probability_denominator
    atom_units = defaultdict(int)
    for reward, probability in terms:
        loss_units = -reward.numerator * (loss_denominator // reward.denominator)
        atom_units[loss_units] += probability.numerator * (probability_denominator // probability.denominator)
    atom_units = {loss: mass for loss, mass in atom_units.items() if mass}
    cumulative_units = 0
    threshold_units = None
    for loss_units, mass_units in sorted(atom_units.items()):
        previous_units = cumulative_units
        cumulative_units += mass_units
        if threshold_units is None and 20 * cumulative_units >= 19 * mixture_denominator:
            threshold_units = loss_units
            below_units, at_units = previous_units, mass_units
    require(cumulative_units == mixture_denominator, "POOLED_MASS_NOT_ONE")
    require(threshold_units is not None, "CDF_QUANTILE_MISSING")
    require(20 * below_units < 19 * mixture_denominator <= 20 * (below_units + at_units), "CDF_ATOM_TIE_FAILURE")
    greater_units = mixture_denominator - below_units - at_units
    require(20 * greater_units <= mixture_denominator <= 20 * (greater_units + at_units), "VARIATIONAL_SUBGRADIENT_FAILURE")
    product_denominator = mixture_denominator * loss_denominator
    quantile = Fraction(threshold_units, loss_denominator)
    excess = Fraction(sum(mass * max(loss - threshold_units, 0) for loss, mass in atom_units.items()), product_denominator)
    cvar = quantile + 20 * excess
    mean = -Fraction(sum(loss * mass for loss, mass in atom_units.items()), product_denominator)
    eta_units = eta.numerator * (loss_denominator // eta.denominator)
    hinge = Fraction(sum(mass * max(loss - eta_units, 0) for loss, mass in atom_units.items()), product_denominator)
    support = mean - 5 * hinge - calls / 100 - eta / 4
    objective = mean - cvar / 4 - calls / 100
    require(objective >= support, "NEGATIVE_ETA_GAP")
    metrics = dict(mean=mean, pooled_CVaR95=cvar, calls=calls, J=objective, F_eta=support, eta_gap=objective - support)
    certificate = {"distinct_loss_atoms": len(atom_units), "mass": scalar(Fraction(cumulative_units, mixture_denominator)),
                   "VaR95": scalar(quantile), "CDF_below": scalar(Fraction(below_units, mixture_denominator)),
                   "CDF_at": scalar(Fraction(below_units + at_units, mixture_denominator)),
                   "atom_mass": scalar(Fraction(at_units, mixture_denominator)),
                   "positive_part_expectation": scalar(excess), "quantile_and_subgradient_conditions": True}
    return metrics, certificate


def budget_checks(values, baseline):
    return {"mean": values["mean"] >= baseline["mean"], "risk": values["pooled_CVaR95"] <= baseline["pooled_CVaR95"],
            "calls": values["calls"] <= baseline["calls"], "NDU_strict": values["J"] > baseline["J"]}


def review(options):
    started = time.process_time()
    checked = CheckedInputs()
    pins = json.loads(options.pins.read_bytes())
    evaluation = options.evaluation
    result_bytes = checked.read(evaluation / "RESULT.json", pins["evaluation_result"], "completed_result")
    reported = decode_json(result_bytes)
    require(reported.get("completed") is True, "EVALUATION_NOT_COMPLETED")  # Before any PMF read.
    labels = reported["labels"]
    require(len(labels) == 12 and set(labels) == LABELS, "LABEL_SET_MISMATCH")
    require(set(reported["metrics"]) == set(LAWS), "LAW_SET_MISMATCH")
    intent = checked.json(evaluation / "INTENT.json", pins["evaluation_intent"], "evaluation_intent")
    frozen = checked.json(evaluation / "PARAMETERS_FROZEN.json", pins["parameter_freeze"], "parameter_freeze")
    actions_frozen = checked.json(evaluation / "ALL_ACTIONS_FROZEN.json", pins["action_freeze"], "action_freeze")
    contract_bytes = checked.read(options.source / "EVALUATION_CONTRACT.json", pins["evaluation_contract"], "evaluation_contract")
    contract = decode_json(contract_bytes)
    require(intent["contract"] == contract and intent["contract_sha256"] == fingerprint(contract_bytes)["sha256"], "INTENT_CONTRACT_MISMATCH")
    check_pin(contract_bytes, frozen["evaluation_contract"])
    evaluator_bytes = checked.read(options.source / "evaluate_actions.py", pins["evaluator_source"], "evaluator_source")
    check_pin(evaluator_bytes, frozen["source"])
    require(intent["evaluator_sha256"] == fingerprint(evaluator_bytes)["sha256"], "INTENT_SOURCE_MISMATCH")
    scientific = checked.json(options.reference / "PROTOCOL.json", {"sha256": contract["scientific_protocol_sha256"]}, "scientific_protocol")
    prior_protocol = checked.json(options.reference / "EVALUATION_PROTOCOL.json", {"sha256": contract["prior_evaluation_protocol_sha256"]}, "prior_evaluation_protocol")
    for filename, expected in scientific["source_files"].items():
        source_bytes = checked.read(options.reference / filename, expected, "scientific_source")
        if filename in frozen["original_sources"]:
            check_pin(source_bytes, frozen["original_sources"][filename])
    for filename, expected in scientific["shared_files"].items():
        checked.read(options.reference.parent / filename, expected, "shared_source")
    checked.read(Path(scientific["original_value_core"]["file"]), scientific["original_value_core"], "value_core_source")
    action_protocol_bytes = checked.read(options.source / "PROTOCOL.json", {"sha256": contract["action_protocol_sha256"]}, "action_protocol")
    action_protocol = decode_json(action_protocol_bytes)
    require(tuple(action_protocol["candidate_scopes"]) == SCOPES, "CANDIDATE_SCOPE_MISMATCH")
    eta, radius = Fraction(scientific["risk"]["eta"]), Fraction(scientific["fit"]["radius"])
    require(Fraction(scientific["risk"]["alpha"]) == Fraction(19, 20), "RISK_ALPHA_MISMATCH")
    require(Fraction(scientific["risk"]["gamma"]) == Fraction(1, 4), "RISK_GAMMA_MISMATCH")
    require(Fraction(scientific["risk"]["cost_per_decision"]) == Fraction(1, 100), "CALL_PRICE_MISMATCH")
    require(Fraction(scientific["risk"]["lambda_hinge"]) == 5, "HINGE_PRICE_MISMATCH")
    checked.read(options.fit_input, {"sha256": contract["fit_input_sha256"]}, "fit_input")
    fitted_source = checked.read(options.fit_directory / "SOURCE.py", {"sha256": contract["fit_source_sha256"]}, "frozen_fit_source")
    solver_bytes = checked.read(options.source / "fit_actions.py", {"sha256": contract["fit_solver_sha256"]}, "fit_solver")
    runner_bytes = checked.read(options.source / "cloud_entry.py", {"sha256": contract["fit_runner_sha256"]}, "fit_runner")
    archive_path = options.fit_directory / "ACTION_FIT.zip"
    checked.read(archive_path, frozen["fit_archive"], "fit_archive")
    with zipfile.ZipFile(archive_path) as archive:
        require(len(archive.namelist()) == len(set(archive.namelist())), "DUPLICATE_ARCHIVE_MEMBER")
        fit_result = decode_json(archive.read("RESULT.json"))
        lineage = decode_json(archive.read("PROTOCOL.json"))
        require(fit_result["completed"] is True and set(fit_result["arms"]) == set(CANDIDATES), "FIT_NOT_COMPLETE")
        require(fit_result["source_sha256"] == contract["fit_source_sha256"], "FIT_SOURCE_MISMATCH")
        require(lineage["input_sha256"] == contract["fit_input_sha256"], "FIT_INPUT_MISMATCH")
        for field, content in (("protocol", action_protocol_bytes), ("solver", solver_bytes), ("runner", runner_bytes)):
            check_pin(content, lineage[field])
        require({key: value for key, value in lineage.items() if key not in ("input_sha256", "protocol", "solver", "runner")} == action_protocol, "FIT_PROTOCOL_MISMATCH")
        first_statement = ast.parse(fitted_source).body[0]
        require(isinstance(first_statement, ast.Assign) and ast.literal_eval(first_statement.value) == lineage, "FROZEN_SOURCE_CONTRACT_MISMATCH")
        parameter_bytes = {label: archive.read(label + ".f64le") for label in CANDIDATES}
    for label in CANDIDATES:
        check_pin(parameter_bytes[label], {"sha256": fit_result["arms"][label]["sha256"]})
    parameter_bytes["zero159"] = bytes(159 * 8)
    parameter_bytes["negative_support_direct"] = struct.pack("<159d", *(-value for value in struct.unpack("<159d", parameter_bytes["teacher_support_direct"])))
    prior_root = options.prior_fit or Path(prior_protocol["fit_root"])
    prior_parameters = checked.json(prior_root / "FITTED_PARAMETERS_FROZEN.json", prior_protocol["parameters_frozen"], "prior_parameter_freeze")
    for method in ("direct", "adam"):
        entry = prior_parameters[method]
        parameter_bytes["prior_MSE_" + method] = checked.read(prior_root / entry["file"], entry, "prior_parameters")
    require(set(parameter_bytes) == set(frozen["parameters"]), "PARAMETER_SET_MISMATCH")
    require(actions_frozen["parameter_pins"] == frozen["parameters"], "ACTION_PARAMETER_BINDING_MISMATCH")
    for label, content in parameter_bytes.items():
        check_pin(content, frozen["parameters"][label])
        require(len(content) == 159 * 8, "PARAMETER_DIMENSION_MISMATCH")
        values = struct.unpack("<159d", content)
        require(all(math.isfinite(value) for value in values), "NONFINITE_PARAMETER")
        require(sum((Fraction(value) ** 2 for value in values), Fraction()) <= radius ** 2, "PARAMETER_RADIUS_FAILURE")
    require(frozen["independent_law_used_for_parameter_selection"] is False, "PARAMETER_SELECTION_DECLARATION_MISMATCH")
    require(actions_frozen["independent_law_used_to_choose_actions"] is False, "ACTION_SELECTION_DECLARATION_MISMATCH")
    dataset_root = options.dataset or Path(scientific["dataset_root"])
    prepared_root = options.prepared or Path(scientific["preparation_output"])
    dataset = checked.json(dataset_root / "DATASET.json", scientific["dataset"], "dataset_manifest")
    preparation = checked.json(options.reference / "PREPARATION_RESULT.json", prior_protocol["preparation"], "preparation_manifest")
    require(preparation["completed"] is True, "PREPARATION_NOT_COMPLETE")
    require(len(dataset["cases"]) == len(preparation["cases"]) == contract["worlds"] == actions_frozen["worlds"] == WORLDS, "WORLD_COUNT_MISMATCH")
    require(len(actions_frozen["action_pins"]) == WORLDS, "ACTION_PIN_COUNT_MISMATCH")
    global_actions = None
    for array_name, entry in dataset["global_arrays"].items():
        content = checked.read(dataset_root / entry["file"], entry, "global_array")
        if array_name == "actions":
            global_actions = content
    require(global_actions is not None, "E6_ACTION_CACHE_MISSING")
    case_names = [entry["name"] for entry in dataset["cases"]]
    require(len(set(case_names)) == WORLDS and all(Path(name).name == name for name in case_names), "CASE_NAMES_INVALID")
    expected_filenames = {name + ".json.gz" for name in case_names}
    for directory in ("pmfs", "actions"):
        require({path.name for path in (evaluation / directory).iterdir()} == expected_filenames, "OUTPUT_FILE_SET_MISMATCH")
    terms = {law: {label: [] for label in labels} for law in LAWS}
    totals = {law: {label: {field: Fraction() for field in ("mean", "calls", "fees", "completion")} for label in labels} for law in LAWS}
    root_changes = {law: {label: Counter(positive=0, negative=0, equal=0) for label in labels} for law in LAWS}
    agreements = {label: Counter(all_states=0, roots=0) for label in labels}
    pmf_digest = hashlib.sha256()
    augmented_states = local_pmfs = 0
    for ordinal, (case, prepared) in enumerate(zip(dataset["cases"], preparation["cases"], strict=True)):
        world = checked.json(dataset_root / case["world"]["file"], case["world"], "world")
        checked.read(dataset_root / case["features"]["file"], case["features"], "features")
        saved = checked.json(prepared_root / prepared["case"]["file"], prepared["case"], "prepared_case")
        require(case["name"] == prepared["name"] == saved["name"], "PREPARED_CASE_IDENTITY_MISMATCH")
        require(case["world"] == saved["world"] and case["features"] == saved["features"], "PREPARED_INPUT_IDENTITY_MISMATCH")
        keys = [(position, Fraction(fee)) for position, fee in saved["keys"]]
        require(keys and keys[0] == (0, 0) and keys == sorted(set(keys)), "FEE_STATE_KEYS_INVALID")
        actions = checked.json(evaluation / "actions" / (case["name"] + ".json.gz"), actions_frozen["action_pins"][ordinal], "frozen_actions")
        require(set(actions) == LABELS, "ACTION_LABEL_SET_MISMATCH")
        action_vectors = {label: bytes.fromhex(encoded) for label, encoded in actions.items()}
        teacher_actions = bytes.fromhex(saved["teacher_actions_hex"])
        require(action_vectors["teacher"] == teacher_actions and len(teacher_actions) == len(keys), "TEACHER_ACTION_BINDING_MISMATCH")
        expected_e6 = bytes(global_actions[case["start"] + position] for position, fee in keys)
        require(action_vectors["e6"] == expected_e6, "E6_ACTION_BINDING_MISMATCH")
        for label, vector in action_vectors.items():
            require(len(vector) == len(keys), "ACTION_STATE_COUNT_MISMATCH")
            require(all(0 <= selected < len(world["masks"][position]) and world["masks"][position][selected] for selected, (position, fee) in zip(vector, keys)), "ILLEGAL_FROZEN_ACTION")
            agreements[label]["all_states"] += sum(left == right for left, right in zip(vector, teacher_actions))
            agreements[label]["roots"] += vector[0] == teacher_actions[0]
        augmented_states += len(keys)
        pmf_bytes = checked.read(evaluation / "pmfs" / (case["name"] + ".json.gz"), role="review_time_pmf")
        pmf_digest.update(json.dumps([ordinal, fingerprint(pmf_bytes)], sort_keys=True, separators=(",", ":")).encode() + b"\n")
        pmfs = decode_json(pmf_bytes)
        require(set(pmfs) == set(LAWS), "PMF_LAW_SET_MISMATCH")
        for law in LAWS:
            require(set(pmfs[law]) == LABELS, "PMF_LABEL_SET_MISMATCH")
            baseline_mean = Fraction(pmfs[law]["e6"]["mean"])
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
                delta = local_mean - baseline_mean
                root_changes[law][label]["positive" if delta > 0 else "negative" if delta < 0 else "equal"] += 1
                local_pmfs += 1
    require(augmented_states == contract["augmented_states"] == reported["counts"]["all_states"] == 80425, "AUGMENTED_STATE_COUNT_MISMATCH")
    require(local_pmfs == WORLDS * 24, "LOCAL_PMF_COUNT_MISMATCH")
    require(root_changes == reported["root_mean_changes"], "ROOT_MEAN_CHANGE_MISMATCH")
    for label in labels:
        for field in ("all_states", "roots"):
            require(agreements[label][field] == reported["teacher_action_agreement"][label][field], "SAVED_ACTION_AGREEMENT_MISMATCH")
    exact, metrics, certificates, auxiliary = {}, {}, {}, {}
    for law in LAWS:
        require(set(reported["metrics"][law]) == LABELS, "REPORTED_METRIC_LABEL_MISMATCH")
        exact[law], metrics[law], certificates[law], auxiliary[law] = {}, {}, {}, {}
        for label in labels:
            means = {field: value / WORLDS for field, value in totals[law][label].items()}
            values, certificate = variational_metrics(terms[law][label], means["calls"], eta)
            require(values["mean"] == means["mean"], "POOLED_MEAN_IDENTITY_MISMATCH")
            require(set(reported["metrics"][law][label]) == set(METRICS), "REPORTED_METRIC_SET_MISMATCH")
            for metric in METRICS:
                compare_scalar(values[metric], reported["metrics"][law][label][metric])
            exact[law][label] = values
            metrics[law][label] = {metric: scalar(value) for metric, value in values.items()}
            certificates[law][label] = certificate
            auxiliary[law][label] = {field: scalar(means[field]) for field in ("fees", "completion")}
    comparisons = {}
    for baseline in ("e6", "zero159"):
        comparisons[baseline] = {}
        for law in LAWS:
            comparisons[baseline][law] = {}
            for label in labels:
                checks = budget_checks(exact[law][label], exact[law][baseline])
                if baseline == "e6":
                    require(checks == reported["budgets"][law][label], "E6_BUDGET_FLAG_MISMATCH")
                comparisons[baseline][law][label] = {"checks": checks, "all_four_pass": all(checks.values()),
                    "candidate_minus_baseline": {metric: scalar(exact[law][label][metric] - exact[law][baseline][metric]) for metric in METRICS[:4]}}
    candidate_outcomes = {baseline: {label: all(comparisons[baseline][law][label]["all_four_pass"] for law in LAWS) for label in CANDIDATES} for baseline in comparisons}
    require((evaluation / "RESULT.json").read_bytes() == result_bytes, "RESULT_CHANGED_DURING_REVIEW")
    fit_metadata = {label: {key: details[key] for key in ("CPU_seconds", "model_backward_calls", "optimizer_gradient_steps", "projected_gradient_fallbacks", "gap") if key in details} for label, details in fit_result["arms"].items()}
    return {"schema": "action-independent-pmf-review-v1", "completed": True, "all_checks_passed": True,
            "algorithm": "Exact Fraction; complete coalesced loss CDF quantile; t + 20*E[max(loss-t,0)]; common integer denominators; no reward-tail slicing",
            "counts": {"worlds": WORLDS, "labels": 12, "laws": 2, "groups": 24, "saved_local_PMF_records": local_pmfs,
                       "pooled_mass_one_checks": 24, "exact_metric_hash_matches": 144, "E6_budget_boolean_matches": 96,
                       "zero159_budget_booleans_computed": 96, "augmented_states": augmented_states, "parameter_vectors_checked": len(parameter_bytes)},
            "labels": labels, "metrics": metrics, "variational_certificates": certificates, "budget_comparisons": comparisons,
            "six_frozen_arms_all_four_both_laws": candidate_outcomes, "auxiliary_saved_expectations": auxiliary,
            "fit_metadata_from_frozen_record_not_refitted": fit_metadata,
            "provenance": {"review_anchors": pins, "reviewer": fingerprint(Path(__file__).read_bytes()),
                           "checked_input_reads": checked.count, "checked_input_bytes": checked.byte_count,
                           "ordered_checked_content_digest_sha256": checked.digest.hexdigest(),
                           "ordered_review_time_PMF_digest_sha256": pmf_digest.hexdigest(), "PMF_prefreeze_hashes_available": False,
                           "parameter_action_source_dataset_and_prepared_bindings_checked": True},
            "scope": {"finite_previously_exposed_development_only": True, "calls_validation": "exact equal-world aggregation of saved expected calls; no independent state-graph rollout",
                      "fees_completion_validation": "range checks and aggregation of saved expectations; not reconstructed from payoff atoms",
                      "independent_consumption_order": "frozen artifact declarations and source structure checked; not a runtime trace",
                      "F64_argmax": "saved action pins, lengths, legality and teacher/E6 identities checked; no residual forward rerun",
                      "PMF_binding_limit": "review-time PMF digest plus 144 matching original rational hashes; original PMF files have no separate prefreeze pins",
                      "helper_binding_limit": "evaluator helper build_constraints is not separately pinned in original frozen evaluator metadata",
                      "gradient_qualification": "recorded model backprop is zero; direct uses analytic surrogate derivatives; fallback counts preserved",
                      "large_checkpoint_rehashes": 0, "new_fits": 0, "new_worlds": 0, "new_model_forwards": 0, "candidate_selected": None, "production_adoption": False},
            "resources": {"CPU_seconds": time.process_time() - started, "CPU_hard_limit_seconds": 25, "wall_limit_seconds": 60,
                          "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}


def interrupted(signum, frame):
    raise TimeoutError("REVIEW_RESOURCE_LIMIT")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("evaluation", "reference", "source", "fit-directory", "fit-input", "output"):
        parser.add_argument("--" + argument, type=Path, required=True)
    parser.add_argument("--pins", type=Path, default=Path(__file__).with_name("REVIEW_PINS.json"))
    for argument in ("dataset", "prepared", "prior-fit"):
        parser.add_argument("--" + argument, type=Path)
    options = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (24, 25))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(60)
    start_wall = time.monotonic()
    try:
        output = review(options)
    except Exception as error:
        code = str(error) if type(error) in (ValueError, TimeoutError) and str(error).replace("_", "").isalnum() else type(error).__name__
        output = {"completed": False, "all_checks_passed": False, "error_code": code, "production_adoption": False}
    finally:
        signal.alarm(0)
    output["wall_seconds"] = time.monotonic() - start_wall
    options.output.mkdir(parents=True, exist_ok=True)
    with (options.output / "AGGREGATE.public.json").open("x") as stream:
        json.dump(output, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: output[key] for key in ("completed", "all_checks_passed", "counts", "resources", "error_code") if key in output}, sort_keys=True))
    return 0 if output["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
