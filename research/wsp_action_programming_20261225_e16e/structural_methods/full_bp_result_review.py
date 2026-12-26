import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[variable] = "1"
import argparse
from collections import Counter, defaultdict
from datetime import datetime
from fractions import Fraction
import gzip
import importlib.util
import io
import json
import math
from pathlib import Path
import resource
import signal
import sys
import time

import numpy


LABEL = "full_bp_4287_adam4096"
CORE_SHA256 = "b8ff22cb6afc30e41c29ea8a5fb1149ec4c201f7439d1a6121a045a4b296008d"
LAWS = ("learned", "independent")
SCALE = 1 << 80


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_core():
    source = Path(__file__).resolve().with_name("regret_result_review.py")
    import hashlib
    require(hashlib.sha256(source.read_bytes()).hexdigest() == CORE_SHA256, "Independent CDF dependency differs")
    specification = importlib.util.spec_from_file_location("independent_full_bp_cdf", source)
    core = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(core)
    core.CPU_DEADLINE = 26
    return core


def member_json(core, root, pin):
    return core.read_json(core.member_path(root, pin["file"]), pin)


def verify_scalar(core, value, saved):
    if "exact_rational_identity_sha256" in saved:
        core.verify_scalar(value, saved)
    else:
        require(value == Fraction(saved["exact"]), "Exact scalar differs")
    require(float(value) == saved["display"], "Scalar display differs")


def inspect_freezes(options, core, plan):
    evaluation = options.run.parent
    frozen, frozen_identity = core.read_json(evaluation / "SOURCE_FREEZE.json", plan["evaluation_source_freeze"])
    for name, pin in frozen["sources"].items():
        core.read_bytes(evaluation / name, pin)
    descriptor, unused_identity = core.read_json(evaluation / "INPUTS.private.json", frozen["input_descriptor"])
    for name, pin in frozen["external"].items():
        core.read_bytes(Path(descriptor["external"][name]), pin)
    protocol, unused_identity = core.read_json(evaluation / "PROTOCOL.json", frozen["sources"]["PROTOCOL.json"])
    release, release_identity = core.read_json(evaluation / "ACCESS_RELEASE.json", frozen["sources"]["ACCESS_RELEASE.json"])
    for relative, pin in release["pins"].items():
        core.read_bytes(evaluation.parent / relative, pin)
    fit_freeze, fit_freeze_identity = core.read_json(options.fit / "SOURCE_FREEZE.json", plan["fit_source_freeze"])
    for name, pin in fit_freeze["source_pins"].items():
        core.read_bytes(options.fit / name, pin)
    fit_inputs, unused_identity = core.read_json(options.fit / "INPUTS.private.json", fit_freeze["input_manifest"])
    parameters_frozen, parameters_identity = core.read_json(options.fit / "run1/PARAMETERS_FROZEN.json", frozen["candidate"])
    require(parameters_frozen["completed_updates"] == parameters_frozen["encoder_backward_calls"] == 4096, "Frozen update count differs")
    require(parameters_frozen["fresh2_accessed"] is False and parameters_frozen["secondary_comparison_only"] is True, "Candidate role differs")
    require(datetime.fromisoformat(parameters_frozen["frozen_at_UTC"]) <= datetime.fromisoformat(release["released_at_UTC"]), "Candidate release ordering differs")
    artifacts = {name: core.read_bytes(options.fit / "run1" / name, pin)[0] for name, pin in parameters_frozen["artifacts"].items()}
    checkpoint = json.loads(gzip.decompress(artifacts["CHECKPOINT.private.json.gz"]))
    model_path = options.model if options.model is not None else Path(fit_inputs["files"]["e6"]["path"])
    parent, parent_identity = core.read_json(model_path, fit_inputs["files"]["e6"]["pin"])
    require({name: value for name, value in parent.items() if name != "network"} == {name: value for name, value in checkpoint.items() if name != "network"}, "Nonnetwork checkpoint fields differ")
    for name in ("w2", "b2"):
        require(checkpoint["network"][name][3] == parent["network"][name][3], "Frozen belief-head words changed")
    def flatten_model(model):
        network = model["network"]
        arrays = [numpy.asarray(value, dtype="<f8") for value in (network["w1"], network["b1"], network["w2"][:3], network["b2"][:3])]
        require(tuple(array.shape for array in arrays) == ((48, 85), (48,), (3, 48), (3,)), "Encoder/head layout differs")
        return numpy.concatenate([*[array.ravel() for array in arrays], numpy.zeros(12)])
    baseline = flatten_model(parent)
    reconstructed = flatten_model(checkpoint)
    risk = numpy.frombuffer(artifacts["RISK_COEFFICIENTS.f64le"], dtype="<f8")
    require(len(risk) == 12, "Risk coefficient shape differs")
    reconstructed[-12:] = risk
    parameters = numpy.frombuffer(artifacts["PARAMETERS.f64le"], dtype="<f8")
    require(parameters.shape == (4287,) and numpy.isfinite(parameters).all(), "Parameter shape or values differ")
    require(reconstructed.tobytes() == parameters.tobytes(), "Checkpoint and complete parameter vector differ")
    require((parameters - baseline).astype("<f8").tobytes() == artifacts["DELTA.f64le"], "Saved rounded delta differs")
    norm_squared = core.exact_sum((Fraction(float(after)) - Fraction(float(before))) ** 2 for after, before in zip(parameters, baseline, strict=True))
    fit_protocol, unused_identity = core.read_json(options.fit / "PROTOCOL.json", fit_freeze["source_pins"]["PROTOCOL.json"])
    radius_squared = Fraction(fit_protocol["radius"]) ** 2
    require(norm_squared <= radius_squared and norm_squared == Fraction(parameters_frozen["exact_checkpoint_radius"]["norm_squared"]), "Exact installed joint norm differs")
    admission, admission_identity = core.read_json(options.run / "CHECKPOINT_ADMISSION.json", plan["checkpoint_admission"])
    require(norm_squared == Fraction(admission["exact_norm_squared"]) and admission["editable_words"] == 4287, "Admission audit differs")
    require(protocol["inference"]["family_size"] == 60 and Fraction(protocol["inference"]["family_alpha"]) == Fraction(1, 20), "Secondary family differs")
    return protocol, {"evaluation_source_freeze": frozen_identity, "release": release_identity, "fit_source_freeze": fit_freeze_identity,
                      "parameters_frozen": parameters_identity, "parent_model": parent_identity, "checkpoint_admission": admission_identity}, {
        "editable_words": 4287, "changed_words": int(numpy.count_nonzero(parameters != baseline)),
        "exact_joint_norm_squared": core.scalar(norm_squared), "exact_radius_squared": core.scalar(radius_squared),
        "artifacts": parameters_frozen["artifacts"], "checkpoint_reconstruction_exact": True, "radius_pass": True,
        "parameters_frozen_at_UTC": parameters_frozen["frozen_at_UTC"], "release_at_UTC": release["released_at_UTC"],
        "ordering_is_recorded_metadata_not_independent_access_log": True}


def verify_forward_record(core, root, action, count_totals):
    pin = action["complete_forward_evidence"]
    payload, unused_identity = core.read_bytes(core.member_path(root, pin["file"]), pin)
    with numpy.load(io.BytesIO(payload), allow_pickle=False) as archive:
        values = {name: archive[name] for name in archive.files}
    required = {"actor_continuation", "core_continuation", "actor_scores", "core_scores", "actor_actions", "core_actions"}
    require(set(values) == required, "Saved forward evidence fields differ")
    for name, array in values.items():
        require(array.dtype == numpy.dtype("u1" if name.endswith("actions") else "<f8") and numpy.isfinite(array).all(), "Saved forward dtype or values differ")
    require(values["actor_scores"].shape == values["core_scores"].shape == (len(action["keys"]), 6), "Saved score shapes differ")
    require(values["actor_continuation"].shape == values["core_continuation"].shape and values["actor_continuation"].shape[1] == 3, "Continuation shapes differ")
    require(values["actor_actions"].tobytes() == bytes.fromhex(action["actions"][LABEL]), "Authoritative action evidence differs")
    require(values["actor_actions"].shape == values["core_actions"].shape == (len(action["keys"]),), "Saved action shapes differ")
    differences = {"raw_continuation_word_mismatches": int(numpy.count_nonzero(values["actor_continuation"].view("u8") != values["core_continuation"].view("u8"))),
                   "raw_continuation_max_absolute_error": float(numpy.max(numpy.abs(values["actor_continuation"] - values["core_continuation"]))),
                   "score_word_mismatches": int(numpy.count_nonzero(values["actor_scores"].view("u8") != values["core_scores"].view("u8"))),
                   "score_max_absolute_error": float(numpy.max(numpy.abs(values["actor_scores"] - values["core_scores"]))),
                   "action_mismatches": int(numpy.count_nonzero(values["actor_actions"] != values["core_actions"]))}
    require(differences == action["comparisons"], "Stored forward discrepancy summary differs")
    for name, value in differences.items():
        count_totals[name] = max(count_totals[name], value) if name.endswith("error") else count_totals[name] + value


def verify_bounds(core, specifications, columns, saved):
    require(saved["completed"] is True and saved["family_size"] == 60 and saved["per_comparison_failure"] == "1/1200", "Secondary bound contract differs")
    require(saved["log_upper"] == 8 and saved["log_argument"] == 2400 and saved["rounding_bits"] == 80, "Secondary constants differ")
    require(core.exact_sum(Fraction(8 ** degree, math.factorial(degree)) for degree in range(33)) > 2400, "Conservative log bound fails")
    records, positive_counts = [], Counter()
    for specification, observations, recorded in zip(specifications, columns, saved["comparisons"], strict=True):
        require(tuple(recorded[field] for field in ("law", "baseline", "label", "metric")) == specification, "Secondary comparison order differs")
        width = 8 if specification[3] == "mean" else 12
        integers, rounded = [], 0
        for value in observations:
            require(-Fraction(width, 2) <= value <= Fraction(width, 2), "Paired range differs")
            quotient, remainder = divmod(value.numerator * SCALE, value.denominator)
            integers.append(quotient)
            rounded += remainder != 0
        integer_sum = sum(integers)
        squared_sum = sum(value * value for value in integers)
        lower = Fraction(integer_sum, 512 * SCALE)
        upper = lower + Fraction(rounded, 512 * SCALE)
        variance = Fraction(512 * squared_sum - integer_sum * integer_sum, 512 * 511 * SCALE * SCALE) + Fraction(width, SCALE)
        squared_radius = 16 * variance / 512
        radius_integer = math.isqrt((squared_radius.numerator * SCALE * SCALE) // squared_radius.denominator)
        root_upper = Fraction(radius_integer + 1, SCALE)
        require(root_upper ** 2 >= squared_radius, "Secondary upward square root fails")
        radius = root_upper + Fraction(56 * width, 3 * 511)
        computed = {"empirical_lower": lower, "empirical_upper": upper, "sample_variance_upper": variance,
                    "bernstein_radius_upper": radius, "bernstein_lower": lower - radius}
        for name, value in computed.items():
            verify_scalar(core, value, recorded[name])
        require(recorded["simultaneous_positive"] == (lower > radius), "Secondary positive decision differs")
        positive_counts[specification[3]] += lower > radius
        records.append({"law": specification[0], "comparator": specification[1], "metric": specification[3],
                        **{name: core.scalar(value) for name, value in computed.items()}, "simultaneous_positive": lower > radius})
    require(len(records) == len(saved["comparisons"]) == 60 and sum(positive_counts.values()) == saved["positive_count"], "Secondary family total differs")
    return {"family_size": 60, "family_alpha": "1/20", "positive_counts": dict(positive_counts), "comparisons": records,
            "simultaneous_scope": "Separate secondary pooled mean/call family only; no combined primary-secondary95percent claim",
            "population_CVaR_or_J_claim": False, "bootstrap_recomputed": False}


def analyze(options, core, progress):
    plan, plan_identity = core.read_json(options.preflight)
    core.check_pin(core.identity(Path(__file__).read_bytes()), plan["verifier_source"])
    protocol, provenance, checkpoint = inspect_freezes(options, core, plan)
    result, result_identity = core.read_json(options.run / "RESULT.private.json")
    require(result["completed"] is True and result["completed_worlds"] == {"confirmation": 512, "development": 177}, "BP evaluation incomplete")
    require(result["new_gradients"] == result["new_worlds"] == result["new_entropy_calls"] == 0, "Evaluation scope differs")
    require(result["primary_family_changed"] is False and result["candidate_reselection"] is False, "Primary family or candidate selection changed")
    core.check_pin(result["source_freeze"], provenance["evaluation_source_freeze"])
    inputs, inputs_identity = member_json(core, options.run, result["inputs_frozen"])
    actions, actions_identity = member_json(core, options.run, result["all_actions_frozen"])
    pmfs, pmfs_identity = member_json(core, options.run, result["all_PMFS"])
    require(len(inputs["cases"]) == len(actions["cases"]) == len(pmfs["records"]) == 689, "BP member count differs")
    require(actions["complete"] is True and pmfs["complete"] is True and actions["candidate"] == LABEL, "Action or PMF family differs")
    cohorts = {"development": 177, "confirmation_pooled": 512, "confirmation_iid": 256, "confirmation_ood": 256}
    all_labels = {cohort: [label for label in protocol["confirmation_comparators"] if cohort != "development" or label != "exact_fixed_eta_teacher"] + [LABEL] for cohort in cohorts}
    pools = {cohort: {law: {label: defaultdict(Fraction) for label in all_labels[cohort]} for law in LAWS} for cohort in cohorts}
    calls = {cohort: {law: {label: [] for label in all_labels[cohort]} for law in LAWS} for cohort in cohorts}
    specifications = [(law, label, LABEL, metric) for law in LAWS for label in protocol["confirmation_comparators"] for metric in ("mean", "calls")]
    columns = [[] for specification in specifications]
    forward_counts, allocation = Counter(), Counter()
    source_cases = {"confirmation": set(), "development": set()}
    progress["phase"] = "pinned_689world_PMFS_and_saved_forward_discrepancies"
    for input_case, action_case, pmf_pin in zip(inputs["cases"], actions["cases"], pmfs["records"], strict=True):
        core.budget_check()
        action, unused_identity = member_json(core, options.run, action_case["action"])
        record, unused_identity = member_json(core, options.run, pmf_pin)
        require(all(action[field] == record[field] == input_case[field] == action_case[field] for field in ("name", "dataset", "split")), "BP world mapping differs")
        require(action["world"] == input_case["world"] and set(action["actions"]) == {LABEL}, "Action world or candidate differs")
        dataset = record["dataset"]
        require(dataset in source_cases and record["name"] not in source_cases[dataset], "Unknown or duplicate BP world")
        source_cases[dataset].add(record["name"])
        allocation[dataset + ":" + record["split"]] += 1
        comparator_root = options.fresh if dataset == "confirmation" else options.development
        previous, unused_identity = member_json(core, comparator_root, input_case["comparator_pmf"])
        require(previous["name"] == record["name"], "Comparator world differs")
        verify_forward_record(core, options.run, action, forward_counts)
        selected_cohorts = ["development"] if dataset == "development" else ["confirmation_pooled", "confirmation_" + record["split"]]
        parsed = {}
        require(set(record["laws"]) == set(LAWS), "Saved law family differs")
        for law in LAWS:
            require(set(record["laws"][law]) == set(all_labels[selected_cohorts[0]]), "Saved policy family differs")
            require({label: value for label, value in record["laws"][law].items() if label != LABEL} == previous["laws"][law], "A frozen comparator PMF changed")
            for label, saved in record["laws"][law].items():
                distribution = {Fraction(value): Fraction(mass) for value, mass in saved["payoff"]}
                require(len(distribution) == len(saved["payoff"]) and all(-3 <= value <= 1 and mass > 0 for value, mass in distribution.items()), "Invalid payoff support or masses")
                require(core.exact_sum(distribution.values()) == 1, "Incomplete payoff PMF")
                mean = core.exact_sum(value * mass for value, mass in distribution.items())
                expected_calls = Fraction(saved["calls"])
                require(mean == Fraction(saved["mean"]) and 1 <= expected_calls <= 7, "Saved expected mean/calls differ")
                parsed[law, label, "mean"], parsed[law, label, "calls"] = mean, expected_calls
                for cohort in selected_cohorts:
                    calls[cohort][law][label].append(expected_calls)
                    for value, mass in distribution.items():
                        pools[cohort][law][label][value] += mass / cohorts[cohort]
        if dataset == "confirmation":
            for column, (law, comparator, unused_label, metric) in zip(columns, specifications, strict=True):
                difference = parsed[law, LABEL, metric] - parsed[law, comparator, metric]
                column.append(difference if metric == "mean" else -difference)
        progress["worlds_checked"] = sum(allocation.values())
    require(allocation == {"development:development": 177, "confirmation:iid": 256, "confirmation:ood": 256}, "Cohort allocations differ")
    for name, value in forward_counts.items():
        require(result["counts"][name] == value, "Global forward mismatch audit differs")
    progress["phase"] = "complete_loss_CDF_all_four_cohorts_and_secondary60"
    cohort_reports, scalar_checks = {}, 0
    eta = Fraction(plan["eta"])
    for cohort in cohorts:
        saved, unused_identity = member_json(core, options.run, result["statistics"]["cohort_files"][cohort])
        require(saved["worlds"] == cohorts[cohort] and saved["labels"] == all_labels[cohort], "Cohort report scope differs")
        measured, details, admissions, differences = {}, {}, {}, {}
        for law in LAWS:
            measured[law], details[law], differences[law] = {}, {}, {}
            for label in all_labels[cohort]:
                core.budget_check()
                values, cdf = core.cdf_metrics(pools[cohort][law][label], core.exact_sum(calls[cohort][law][label]) / cohorts[cohort], eta)
                for metric in core.METRICS:
                    verify_scalar(core, values[metric], saved["metrics"][law][label][metric]); scalar_checks += 1
                measured[law][label], details[law][label] = values, cdf
            admissions[law] = {baseline: core.budgets(measured[law][LABEL], measured[law][baseline]) for baseline in ("e6", "zero159")}
            require(admissions[law] == saved["empirical_admission"][law], "BP empirical budget gates differ")
            for comparator in all_labels[cohort][:-1]:
                delta = {metric: measured[law][LABEL][metric] - measured[law][comparator][metric] for metric in core.METRICS}
                for metric, value in delta.items():
                    verify_scalar(core, value, saved["BP_minus_comparator"][law][comparator][metric]); scalar_checks += 1
                differences[law][comparator] = {metric: core.scalar(value) for metric, value in delta.items()}
        cohort_reports[cohort] = {"worlds": cohorts[cohort], "candidate_metrics": {law: {metric: core.scalar(value) for metric, value in measured[law][LABEL].items()} for law in LAWS},
                                  "empirical_admission": admissions, "BP_minus_comparator": differences,
                                  "candidate_CDF": {law: details[law][LABEL] for law in LAWS}}
    secondary, secondary_identity = member_json(core, options.run, result["statistics"]["inference"])
    bounds = verify_bounds(core, specifications, columns, secondary)
    core.read_bytes(options.run / "RESULT.private.json", result_identity)
    return {"schema": "full-bp-independent-outcome-review-v1", "completed": True, "checkpoint": checkpoint,
            "cohorts": cohort_reports, "scalar_checks": scalar_checks, "secondary_bounds": bounds,
            "saved_forward_discrepancies_recomputed": dict(forward_counts), "world_members": 689, "frozen_comparator_PMFS_unchanged": True,
            "identities": {"preflight": plan_identity, "RESULT": result_identity, "inputs": inputs_identity, "actions": actions_identity,
                           "PMFs": pmfs_identity, "secondary": secondary_identity, **provenance},
            "new_Actor_calls": 0, "new_fits": 0, "new_worlds": 0, "new_PMFS": 0, "new_bootstrap_runs": 0,
            "primary_96_unchanged": True, "original_files_modified": False,
            "limitations": ["Calls are exactly aggregated pinned per-world summaries; no independent graph/path replay",
                            "Saved Actor/core discrepancy arrays are rechecked; original neural forwards are not rerun",
                            "Recorded candidate freeze precedes access release; access-history claims are not independently authenticated",
                            "4287 nonlinear parameters are a wider real-arithmetic class, not an equal-parameter-count comparison or global optimizer proof",
                            "Separate60-comparison secondary family only; no combined95percent or population CVaR/J claim"]}


def main():
    parser = argparse.ArgumentParser(description="Independent full-BP checkpoint/complete-CDF/secondary60 review; no Actor, fit or root math imports.")
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--fit", type=Path, required=True)
    parser.add_argument("--fresh", type=Path, required=True)
    parser.add_argument("--development", type=Path, required=True)
    parser.add_argument("--preflight", type=Path, required=True)
    parser.add_argument("--model", type=Path)
    options = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (28, 30))
    resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))
    sys.set_int_max_str_digits(200000)
    progress = {"phase": "source_and_checkpoint_freeze"}
    started = time.process_time()
    try:
        core = load_core()
        signal.signal(signal.SIGXCPU, core.interrupted); signal.signal(signal.SIGALRM, core.interrupted); signal.alarm(90)
        output = analyze(options, core, progress)
    except Exception as error:
        output = {"completed": False, "error_type": type(error).__name__, "error": str(error), "progress": progress, "new_Actor_calls": 0, "original_files_modified": False}
    finally:
        signal.alarm(0)
    output.update(analysis_CPU_seconds=time.process_time() - started, process_CPU_seconds=time.process_time())
    print(json.dumps(output, sort_keys=True, indent=2))
    return 0 if output["completed"] else 1


if __name__ == "__main__":
    sys.exit(main())
