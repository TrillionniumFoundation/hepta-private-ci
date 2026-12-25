import argparse
from collections import Counter, defaultdict
from fractions import Fraction
import gzip
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import resource
import signal
import struct
import sys
import time


CORE_SHA256 = "b8ff22cb6afc30e41c29ea8a5fb1149ec4c201f7439d1a6121a045a4b296008d"
WORLD_COUNT = 512
DOMAIN_COUNT = 256
LAWS = ("learned", "independent")
BASELINES = ("e6", "zero159")
CONTROLS = (*BASELINES, "exact_fixed_eta_teacher")
MANIFESTS = ("ALL_PUBLICS_BEFORE_GRAPHS.json", "ALL_GRAPHS_BEFORE_EDITED_POLICY.json",
             "ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json", "ALL_PMFS.json")
QUANTILE_ROUNDING_ALLOWANCE = Fraction(1, 1 << 36)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identity(payload):
    return {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}


def load_core():
    source_path = Path(__file__).resolve().with_name("regret_result_review.py")
    require(identity(source_path.read_bytes())["sha256"] == CORE_SHA256, "Independent CDF source identity changed")
    specification = importlib.util.spec_from_file_location("independent_fresh_cdf_core", source_path)
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module


def verify_scalar(core, exact_value, saved):
    require("exact" in saved or "exact_rational_identity_sha256" in saved, "Missing exact scalar identity")
    if "exact" in saved:
        require(exact_value == Fraction(saved["exact"]), "Reported exact scalar differs")
    if "exact_rational_identity_sha256" in saved:
        require(hashlib.sha256(core.rational_encoding(exact_value)).hexdigest() == saved["exact_rational_identity_sha256"], "Reported scalar digest differs")
    if "lower" in saved or "upper" in saved:
        require(Fraction(saved["lower"]) <= exact_value <= Fraction(saved["upper"]), "Reported scalar enclosure differs")
    require(float(exact_value) == saved["display"], "Reported scalar display differs")


def member_json(core, root, pin):
    return core.read_json(core.member_path(root, pin["file"]), pin)


def check_contract(core, root, plan, progress):
    progress["phase"] = "completed_run_and_frozen_contract"
    completed, completed_identity = core.read_json(root / "RESULT.json")
    require(completed["completed"] is True and completed["new_worlds"] == WORLD_COUNT, "Primary run incomplete")
    require(completed["candidate_reselection"] is False and completed["production_adoption"] is False, "Primary scope changed")
    require(completed["new_gradient_steps"] == 0, "Unexpected fresh fitting")
    intent, intent_identity = core.read_json(root / "INTENT.json")
    core.check_pin(intent["protocol_identity"], plan["primary_protocol_identity"])
    require(intent["protocol"] == plan["primary_protocol"], "Frozen protocol contents differ")
    require(intent["source_identities"] == plan["executed_source_identities"], "Executed source identities differ")
    require(intent["entropy_acquired"] is False, "INTENT scope changed")
    protocol = intent["protocol"]
    require(protocol["worlds"] == WORLD_COUNT and protocol["per_domain"] == DOMAIN_COUNT, "Incorrect fixed allocation")
    require(protocol["domains"] == ["iid", "ood"] and protocol["laws"] == list(LAWS), "Domain or law changed")
    require(protocol["baselines"] == list(BASELINES) and protocol["parameter_family"]["controls"] == list(CONTROLS), "Baseline or control changed")
    edited = sorted(protocol["parameter_family"]["labels"])
    labels = sorted([*edited, *CONTROLS])
    require(len(set(edited)) == 12 and len(set(labels)) == 15, "Wrong primary family")
    family, family_identity = member_json(core, root, completed["family"])
    require(set(family["parameters"]) == set(edited), "Frozen parameter labels differ")
    require(family["entropy_acquired"] is False and family["candidate_reselection_permitted"] is False, "Family selection changed")
    require(family["history"] == protocol["historical_signatures"] and family["base_model"] == protocol["base_model"], "Family input identities differ")
    core.check_pin(family["sources"]["program_result"], protocol["program_result"])
    core.check_pin(family["sources"]["program_family"], plan["source_program_family_identity"])
    parameter_report = {}
    radius = Fraction(protocol["radius"])
    for label in edited:
        pin = family["parameters"][label]
        payload, observed = core.read_bytes(core.member_path(root, pin["file"]), pin)
        core.check_pin(observed, plan["parameter_identities"][label])
        require(len(payload) == 1272, "Parameter shape changed")
        coefficients = struct.unpack("<159d", payload)
        require(all(math.isfinite(value) for value in coefficients), "Nonfinite parameter")
        squared_norm = core.exact_sum(Fraction(value) ** 2 for value in coefficients)
        require(squared_norm <= radius ** 2, "Exact parameter norm exceeds radius")
        parameter_report[label] = dict(observed, norm_squared=core.scalar(squared_norm), exact_radius_pass=True)
    require(parameter_report["original_support_adam__base"]["sha256"] == parameter_report["original_support_adam__budget_bias"]["sha256"], "Declared unchanged Adam alias differs")
    history_payload, history_identity = core.read_bytes(root / "HISTORY_FROZEN.sha256.bin", protocol["historical_signatures"])
    history = {history_payload[position:position + 32] for position in range(0, len(history_payload), 32)}
    require(len(history_payload) == 32 * 6992 and len(history) == 6992, "Historical exclusion count differs")
    support, support_identity = core.read_json(root / "GENERATOR_SUPPORT_BOUND.json")
    require(support["maximum_ticks"] == 6 and support["maximum_reads"] == 3, "Support horizon changed")
    require(support["source"] == protocol["original_source_identity"], "Support source changed")
    for domain in protocol["domains"]:
        bound = support["domains"][domain]
        require(bound["payoff_range"] == [-3, 1] and bound["calls_range"] == [1, 7], "Support range changed")
        require(Fraction(bound["rounding_allowance"]) == Fraction(1, 1 << 40), "Fee allowance changed")
        require(Fraction(bound["fee_bound_before_rounding"]) + Fraction(bound["rounding_allowance"]) < 2, "Declared fee bound fails")
    qualification, qualification_identity = member_json(core, root, completed["original_Actor_qualification"])
    require(qualification["completed"] is True and qualification["states"] == 76984, "Saved original Actor qualification incomplete")
    require(set(completed["saved_manifests"]) == set(MANIFESTS), "Missing top-level manifest pins")
    manifests, manifest_identities = {}, {}
    for name in MANIFESTS:
        manifests[name], manifest_identities[name] = core.read_json(root / name, completed["saved_manifests"][name])
    statistics, statistics_identity = member_json(core, root, completed["statistics"])
    require(statistics["completed"] is True and statistics["worlds"] == WORLD_COUNT, "Primary statistics incomplete")
    require(statistics["labels"] == labels and statistics["candidate_reselection"] is False, "Statistics family changed")
    identities = {"RESULT.json": completed_identity, "INTENT.json": intent_identity,
                  completed["family"]["file"]: family_identity, completed["statistics"]["file"]: statistics_identity,
                  completed["original_Actor_qualification"]["file"]: qualification_identity,
                  "HISTORY_FROZEN.sha256.bin": history_identity, "GENERATOR_SUPPORT_BOUND.json": support_identity,
                  **manifest_identities}
    return completed, protocol, labels, edited, history, manifests, statistics, identities, parameter_report


def verify_members(core, root, protocol, labels, edited, history, manifests, progress):
    progress["phase"] = "pinned_members_and_complete_saved_PMFS"
    publics = manifests[MANIFESTS[0]]
    graphs, actions, pmfs = (manifests[name] for name in MANIFESTS[1:])
    require(graphs["complete"] is True and graphs["fresh_Actor_predict_calls"] == 0, "Graph manifest scope differs")
    require(actions["complete"] is True and actions["parameter_reselection"] is False, "Action manifest incomplete")
    require(actions["independent_law_used_for_actions"] is False and pmfs["complete"] is True, "Action or PMF scope differs")
    require(len(publics) == len(graphs["cases"]) == len(actions["cases"]) == len(pmfs["records"]) == WORLD_COUNT, "World-manifest lengths differ")
    require(Counter(public["split"] for public in publics) == {"iid": DOMAIN_COUNT, "ood": DOMAIN_COUNT}, "Stratum allocation differs")
    cohort_sizes = {"pooled": WORLD_COUNT, "iid": DOMAIN_COUNT, "ood": DOMAIN_COUNT}
    pools = {cohort: {law: {label: defaultdict(Fraction) for label in labels} for law in LAWS} for cohort in cohort_sizes}
    call_values = {cohort: {law: {label: [] for label in labels} for law in LAWS} for cohort in cohort_sizes}
    specifications = [(law, baseline, label, metric) for law in LAWS for baseline in BASELINES for label in edited for metric in ("mean", "calls")]
    columns = [[] for specification in specifications]
    action_digests = {label: hashlib.sha256() for label in labels}
    member_digests = {kind: hashlib.sha256() for kind in ("worlds", "actions", "PMFs")}
    augmented_total, physical_total = 0, 0
    previous_slots = {domain: -1 for domain in protocol["domains"]}
    for position, (public, graph, prepared, pmf_pin) in enumerate(zip(publics, graphs["cases"], actions["cases"], pmfs["records"], strict=True)):
        core.budget_check()
        progress["worlds_checked"] = position
        name = "fresh_%04d" % position
        domain = protocol["domains"][position // DOMAIN_COUNT]
        require(public["name"] == graph["name"] == prepared["name"] == name, "World name mapping differs")
        require(public["split"] == graph["split"] == prepared["split"] == domain, "World stratum mapping differs")
        require(public["signature"] == graph["signature"] == prepared["signature"], "World signature mapping differs")
        require(hashlib.sha256(public["signature"].encode()).digest() not in history, "Historical signature reappears")
        require(previous_slots[domain] < public["slot"] < protocol["entropy"]["slots_per_domain"], "Proposal slot order differs")
        previous_slots[domain] = public["slot"]
        require(all(prepared[key] == value for key, value in graph.items()), "Prepared graph binding differs")
        require(graph["world"]["file"] == "worlds/" + name + ".json.gz", "World member path differs")
        world_identity = core.file_identity(core.member_path(root, graph["world"]["file"]))
        core.check_pin(world_identity, graph["world"])
        require(prepared["action"]["file"] == "actions/" + name + ".json.gz", "Action member path differs")
        require(pmf_pin["file"] == "pmfs/" + name + ".json.gz", "PMF member path differs")
        saved_actions, action_identity = member_json(core, root, prepared["action"])
        record, pmf_identity = member_json(core, root, pmf_pin)
        for kind, pin in (("worlds", world_identity), ("actions", action_identity), ("PMFs", pmf_identity)):
            member_digests[kind].update(json.dumps({"name": name, **pin}, sort_keys=True, separators=(",", ":")).encode() + b"\n")
        require(saved_actions["name"] == record["name"] == name and record["split"] == domain, "Action/PMF mapping differs")
        require(saved_actions["world"] == graph["world"], "Saved action world pin differs")
        keys = [(physical, Fraction(fee)) for physical, fee in saved_actions["keys"]]
        require(keys and keys[0] == (0, Fraction()) and keys == sorted(set(keys)), "Augmented-state keys differ")
        require(len(keys) == prepared["augmented_states"], "Augmented-state count differs")
        require(all(0 <= physical < graph["states"] and fee >= 0 for physical, fee in keys), "Invalid augmented state")
        require(set(saved_actions["actions"]) == set(labels), "Saved action labels differ")
        decoded_actions = {label: bytes.fromhex(saved_actions["actions"][label]) for label in labels}
        require(all(len(values) == len(keys) and all(value < 6 for value in values) for values in decoded_actions.values()), "Invalid action bytes")
        require(decoded_actions["original_support_adam__base"] == decoded_actions["original_support_adam__budget_bias"], "Unchanged Adam actions differ")
        for label in labels:
            action_digests[label].update(decoded_actions[label])
        augmented_total += len(keys)
        physical_total += graph["states"]
        require(set(record["laws"]) == set(LAWS), "PMF law family differs")
        parsed = {}
        for law in LAWS:
            require(set(record["laws"][law]) == set(labels), "PMF primary labels differ")
            require(record["laws"][law]["original_support_adam__base"] == record["laws"][law]["original_support_adam__budget_bias"], "Unchanged Adam PMFs differ")
            for label in labels:
                saved = record["laws"][law][label]
                payoff = {Fraction(reward): Fraction(mass) for reward, mass in saved["payoff"]}
                require(len(payoff) == len(saved["payoff"]) and all(-3 <= reward <= 1 and mass > 0 for reward, mass in payoff.items()), "Invalid payoff atoms")
                require(core.exact_sum(payoff.values()) == 1, "Saved PMF does not normalize")
                mean = core.exact_sum(reward * mass for reward, mass in payoff.items())
                calls = Fraction(saved["calls"])
                require(mean == Fraction(saved["mean"]) and 1 <= calls <= 7, "Saved mean/calls inconsistent")
                require(0 <= Fraction(saved["fees"]) < 2 and 0 <= Fraction(saved["completion"]) <= 1, "Saved auxiliary summaries outside support")
                parsed[law, label, "mean"], parsed[law, label, "calls"] = mean, calls
                for cohort in ("pooled", domain):
                    call_values[cohort][law][label].append(calls)
                    for reward, mass in payoff.items():
                        pools[cohort][law][label][reward] += mass / cohort_sizes[cohort]
        for column, (law, baseline, label, metric) in zip(columns, specifications, strict=True):
            difference = parsed[law, label, metric] - parsed[law, baseline, metric]
            column.append(difference if metric == "mean" else -difference)
    report = {"worlds": WORLD_COUNT, "physical_states": physical_total, "augmented_states": augmented_total,
              "members_hashed": {"worlds": WORLD_COUNT, "actions": WORLD_COUNT, "PMFs": WORLD_COUNT},
              "ordered_member_identity_streams_sha256": {kind: digest.hexdigest() for kind, digest in member_digests.items()},
              "action_sha256": {label: digest.hexdigest() for label, digest in action_digests.items()},
              "retained_peer_duplicates": WORLD_COUNT - len({public["signature"] for public in publics}),
              "observed_proposal_prefixes": sum(slot + 1 for slot in previous_slots.values()),
              "historical_exclusion_count": len(history), "unchanged_Adam_alias_retained": True}
    return pools, call_values, specifications, columns, report


def verify_metrics(core, pools, call_values, statistics, protocol, labels, progress):
    progress["phase"] = "independent_full_CDF_and_cohort_metrics"
    metrics, cdf_details, budget_report = {}, {}, {}
    scalar_checks = 0
    eta = Fraction(protocol["risk_threshold"])
    for cohort, laws in pools.items():
        metrics[cohort], cdf_details[cohort], budget_report[cohort] = {}, {}, {}
        saved_metrics = statistics["metrics"] if cohort == "pooled" else statistics["domain_metrics"][cohort]
        require(set(saved_metrics) == set(LAWS), "Metric law set differs")
        for law in LAWS:
            metrics[cohort][law], cdf_details[cohort][law] = {}, {}
            require(set(saved_metrics[law]) == set(labels), "Metric labels differ")
            for label in labels:
                core.budget_check()
                calls = core.exact_sum(call_values[cohort][law][label]) / len(call_values[cohort][law][label])
                values, details = core.cdf_metrics(laws[law][label], calls, eta)
                for metric in core.METRICS:
                    verify_scalar(core, values[metric], saved_metrics[law][label][metric])
                    scalar_checks += 1
                metrics[cohort][law][label], cdf_details[cohort][law][label] = values, details
            budget_report[cohort][law] = {baseline: {label: core.budgets(values, metrics[cohort][law][baseline])
                                                   for label, values in metrics[cohort][law].items()} for baseline in BASELINES}
            if cohort == "pooled":
                require(budget_report[cohort][law] == statistics["budgets"][law], "Reported primary budgets differ")
    return metrics, cdf_details, budget_report, scalar_checks


def verify_inference(core, root, completed, statistics, protocol, specifications, columns, progress):
    progress["phase"] = "fixed96_Hoeffding_and_saved_bootstrap_percentiles"
    inference = statistics["inference"]
    require(len(specifications) == len(inference["comparisons"]) == inference["family_size"] == 96, "Primary comparison count differs")
    require(Fraction(inference["family_alpha"]) == Fraction(1, 20), "Primary family alpha differs")
    require(inference["hoeffding_log_upper"] == 8 and inference["candidate_reselection"] is False, "Primary inference contract differs")
    require(inference["bootstrap_replicates"] == 4000 and inference["bootstrap_seed"] == 202612251124, "Bootstrap contract differs")
    require(inference["range_widths"] == {"mean_difference": 8, "call_reduction": 12}, "Paired support widths differ")
    require(inference["bootstrap_preserves_pairing_and_strata"] is True, "Bootstrap pairing declaration differs")
    require(inference["sampling_target"] == protocol["domain_mixture"], "Population target differs")
    exponential_lower = core.exact_sum(Fraction(8 ** degree, math.factorial(degree)) for degree in range(21))
    require(exponential_lower > 1920, "Conservative Hoeffding logarithm check fails")
    squared_root = Fraction(8, 2 * WORLD_COUNT)
    integer_root = math.isqrt((squared_root.numerator << 160) // squared_root.denominator)
    root_upper = Fraction(integer_root + 1, 1 << 80)
    require(root_upper ** 2 >= squared_root and (root_upper - Fraction(1, 1 << 80)) ** 2 <= squared_root, "Dyadic root enclosure fails")
    bootstrap_pin = completed["bootstrap_draws"]
    compressed, bootstrap_identity = core.read_bytes(core.member_path(root, bootstrap_pin["file"]), bootstrap_pin)
    payload = gzip.decompress(compressed)
    require(len(payload) == 4000 * 96 * 8, "Bootstrap array shape differs")
    draws = struct.unpack("<384000d", payload)
    require(all(math.isfinite(value) for value in draws), "Nonfinite saved bootstrap draw")
    comparisons = []
    maximum_percentile_error = Fraction()
    positive_counts = Counter()
    for column_index, (specification, column, saved) in enumerate(zip(specifications, columns, inference["comparisons"], strict=True)):
        core.budget_check()
        law, baseline, label, metric = specification
        require(tuple(saved[field] for field in ("law", "baseline", "label", "metric")) == specification, "Bootstrap/statistical column order differs")
        width = 8 if metric == "mean" else 12
        require(all(-Fraction(width, 2) <= value <= Fraction(width, 2) for value in column), "Paired observation exceeds support")
        empirical = core.exact_sum(column) / WORLD_COUNT
        radius = width * root_upper
        for field, value in (("empirical", empirical), ("hoeffding_radius", radius), ("hoeffding_lower", empirical - radius)):
            verify_scalar(core, value, saved[field])
        require(saved["simultaneous_positive"] == (empirical > radius), "Primary positive decision differs")
        positive_counts[metric] += empirical > radius
        ordered = sorted(draws[column_index::96])
        require(Fraction(ordered[0]) >= -Fraction(width, 2) - QUANTILE_ROUNDING_ALLOWANCE and Fraction(ordered[-1]) <= Fraction(width, 2) + QUANTILE_ROUNDING_ALLOWANCE, "Bootstrap draws exceed paired support")
        exact_percentiles = []
        require(len(saved["bootstrap_95_percentile"]) == 2, "Saved percentile length differs")
        for quantile, displayed in zip((Fraction(1, 40), Fraction(39, 40)), saved["bootstrap_95_percentile"], strict=True):
            rank = (len(ordered) - 1) * quantile
            lower_index = rank.numerator // rank.denominator
            exact_percentile = Fraction(ordered[lower_index]) + (rank - lower_index) * (Fraction(ordered[lower_index + 1]) - Fraction(ordered[lower_index]))
            error = abs(Fraction(displayed) - exact_percentile)
            require(error <= QUANTILE_ROUNDING_ALLOWANCE, "Saved bootstrap percentile differs beyond its F64 interpolation allowance")
            maximum_percentile_error = max(maximum_percentile_error, error)
            exact_percentiles.append(core.scalar(exact_percentile))
        comparisons.append({"law": law, "baseline": baseline, "label": label, "metric": metric,
                            "empirical": core.scalar(empirical), "hoeffding_lower": core.scalar(empirical - radius),
                            "hoeffding_radius": core.scalar(radius), "simultaneous_positive": empirical > radius,
                            "saved_draw_exact_linear_percentiles": exact_percentiles})
    return {"family_size": 96, "family_alpha": "1/20", "target": "Pooled equal IID/OOD mixture only",
            "positive_counts": {metric: positive_counts[metric] for metric in ("mean", "calls")}, "comparisons": comparisons,
            "logarithm_upper_exact_series_verified": True, "root_upper": core.scalar(root_upper),
            "bootstrap": {"replicates": 4000, "seed": 202612251124, "columns": 96,
                          "saved_array_identity": bootstrap_identity, "raw_array_identity": identity(payload),
                          "exact_linear_quantiles_from_saved_F64_draws": True,
                          "maximum_percentile_error": core.scalar(maximum_percentile_error),
                          "rounding_allowance": str(QUANTILE_ROUNDING_ALLOWANCE),
                          "new_resampling": False, "sampling_weights_independently_replayed": False,
                          "pairing_and_seed_provenance": "Pinned executed source and inference declaration; no independent RNG replay",
                          "coverage": "Approximate marginal descriptive intervals, not simultaneous population evidence"}}


def analyze(options, core, progress):
    plan, plan_identity = core.read_json(options.preflight)
    require(plan["outcome_metadata_read_before_freeze"] is False, "Preflight blindness declaration changed")
    core.check_pin(identity(Path(__file__).read_bytes()), plan["verifier_source"])
    root = options.run.resolve(strict=True)
    completed, protocol, labels, edited, history, manifests, statistics, identities, parameter_report = check_contract(core, root, plan, progress)
    pools, call_values, specifications, columns, member_report = verify_members(core, root, protocol, labels, edited, history, manifests, progress)
    metrics, cdf_details, budgets, scalar_checks = verify_metrics(core, pools, call_values, statistics, protocol, labels, progress)
    inference = verify_inference(core, root, completed, statistics, protocol, specifications, columns, progress)
    counts = completed["counts"]
    for name, expected in (("accepted_worlds", WORLD_COUNT), ("entropy_calls", 1), ("graph_calls", 2 * WORLD_COUNT),
                           ("graph_states", member_report["physical_states"]), ("fresh_original_Actor_predict_calls", member_report["physical_states"]),
                           ("fresh_explicit_representation_calls", member_report["physical_states"]),
                           ("fresh_single_state_residual_forwards", 13 * member_report["augmented_states"]),
                           ("qualification_Actor_predict_calls", 76984), ("retained_peer_duplicates", member_report["retained_peer_duplicates"]),
                           ("proposal_calls", member_report["observed_proposal_prefixes"])):
        require(counts.get(name, 0) == expected, "Saved execution counter differs: " + name)
    for name, expected in identities.items():
        core.check_pin(core.file_identity(core.member_path(root, name)), expected)
    progress["phase"] = "complete"
    return {"schema": "fresh-v2-independent-primary-review-v1", "completed": True,
            "labels": labels, "edited_labels": edited, "laws": list(LAWS), "cohorts": ["pooled", "iid", "ood"],
            "member_verification": member_report, "exact_metric_scalar_checks": scalar_checks,
            "metrics": {cohort: {law: {label: {metric: core.scalar(value) for metric, value in values.items()}
                                      for label, values in candidates.items()} for law, candidates in laws.items()}
                        for cohort, laws in metrics.items()}, "CDF_details": cdf_details, "budgets": budgets,
            "primary_inference": inference, "parameters": parameter_report,
            "identities": {"preflight": plan_identity, **identities}, "independent_CDF_core_sha256": CORE_SHA256,
            "source_closure_note": plan["source_closure_note"],
            "limitations": ["Calls, fees and completion are pinned saved per-world summaries; no independent path replay",
                            "World files are content-hashed; no graph, original Actor, action legality or feature recomputation",
                            "Historical exclusion checks use stored signatures; no proposal generator or entropy replay",
                            "File identities and source flow do not authenticate historical wall-clock ordering",
                            "Only pooled fixed-family Hoeffding bounds are simultaneous; cohort metrics and bootstrap are descriptive",
                            "No population CVaR/J claim, no across-iteration 95% claim, and no BP secondary-family comparison"],
            "new_Actor_calls": 0, "new_fits": 0, "new_worlds": 0, "new_entropy": 0,
            "new_bootstrap_draws": 0, "original_files_modified": False, "primary_statistics_preserved": True}


def main():
    parser = argparse.ArgumentParser(description="Independent fixed-primary fresh-v2 verification from saved artifacts; stdout only, after explicit root release.")
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--preflight", type=Path, required=True)
    parser.add_argument("--outcome-access-released", action="store_true")
    options = parser.parse_args()
    if not options.outcome_access_released:
        print(json.dumps({"completed": False, "awaiting_root_release": True, "run_path_accessed": False}))
        return 2
    resource.setrlimit(resource.RLIMIT_CPU, (55, 58))
    resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))
    sys.set_int_max_str_digits(200000)
    progress = {"phase": "load_frozen_independent_source"}
    started = time.process_time()
    try:
        core = load_core()
        signal.signal(signal.SIGXCPU, core.interrupted)
        signal.signal(signal.SIGALRM, core.interrupted)
        signal.alarm(120)
        result = analyze(options, core, progress)
    except Exception as error:
        result = {"schema": "fresh-v2-independent-primary-review-v1", "completed": False,
                  "error_type": type(error).__name__, "error": str(error), "progress": progress,
                  "original_files_modified": False, "new_entropy": 0, "new_Actor_calls": 0}
    finally:
        signal.alarm(0)
    result["CPU_seconds_total"] = time.process_time() - started
    result["verifier_source"] = identity(Path(__file__).read_bytes())
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    sys.exit(main())
