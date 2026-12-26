"""Audit completed fresh512 evidence without Actor, sampling, fitting or imports of original executors."""
import argparse
from array import array
from collections import defaultdict
from fractions import Fraction
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import resource
import signal
import sys
import time

import fresh512_exact as exact
from fresh512_lineage import Inputs, check_pin, pin, relative, sampling_evidence, source_and_family

LAWS = ("learned", "independent")
BASELINES = ("e6", "zero159")
DOMAINS = ("iid", "ood")
CONTROLS = {"e6", "zero159", "exact_fixed_eta_teacher"}
require = exact.require


def audit_records(options, reader, protocol, rows, labels, result):
    graph_manifest = reader.json(options.run / "ALL_GRAPHS_BEFORE_EDITED_POLICY.json", role="graph_freeze")
    action_manifest = reader.json(options.run / "ALL_ACTIONS_BEFORE_INDEPENDENT_PMFS.json", role="action_freeze")
    pmf_manifest = reader.json(options.run / "ALL_PMFS.json", role="PMF_manifest")
    require(graph_manifest["complete"] is True and action_manifest["complete"] is True and pmf_manifest["complete"] is True, "INCOMPLETE_STAGE_MANIFEST")
    require(action_manifest["parameter_reselection"] is False and action_manifest["independent_law_used_for_actions"] is False, "ACTION_FREEZE_DECLARATION_MISMATCH")
    require(len(graph_manifest["cases"]) == len(action_manifest["cases"]) == len(pmf_manifest["records"]) == 512, "STAGE_MANIFEST_COUNT_MISMATCH")
    filenames = {row["name"] + ".json.gz" for row in rows}
    require(len(filenames) == 512, "WORLD_NAMES_NOT_UNIQUE")
    for directory in ("worlds", "actions", "pmfs"):
        require({path.name for path in (options.run / directory).iterdir()} == filenames, "STAGE_FILE_SET_MISMATCH")
    terms = {domain: {law: {label: [] for label in labels} for law in LAWS} for domain in DOMAINS}
    totals = {domain: {law: {label: {key: Fraction() for key in ("mean", "calls", "fees", "completion")} for label in labels} for law in LAWS} for domain in DOMAINS}
    physical_states = augmented_states = local_records = cached_evaluations = 0
    pmf_digest = hashlib.sha256()
    for row, graph_case, prepared, pmf_entry in zip(rows, graph_manifest["cases"], action_manifest["cases"], pmf_manifest["records"], strict=True):
        require(all(graph_case[key] == row[key] for key in ("name", "split", "signature")), "PUBLIC_GRAPH_IDENTITY_MISMATCH")
        require(all(prepared[key] == value for key, value in graph_case.items()), "GRAPH_ACTION_CASE_IDENTITY_MISMATCH")
        expected = row["name"] + ".json.gz"
        require(graph_case["world"]["file"] == "worlds/" + expected, "WORLD_MEMBER_NAME_MISMATCH")
        require(prepared["action"]["file"] == "actions/" + expected and pmf_entry["file"] == "pmfs/" + expected, "ACTION_PMF_MEMBER_NAME_MISMATCH")
        world = reader.entry(options.run, graph_case["world"], "world_bytes_pinned")
        actions = reader.entry(options.run, prepared["action"], "action_bytes_pinned")
        require(world["public"] == row["public"] and world["root"] == 0, "WORLD_PUBLIC_OR_ROOT_MISMATCH")
        require(len(world["states"]) == len(world["masks"]) == graph_case["states"], "PHYSICAL_STATE_COUNT_MISMATCH")
        require(actions["name"] == row["name"] and actions["world"] == graph_case["world"], "SAVED_ACTION_WORLD_MISMATCH")
        keys = [(position, exact.fraction(fee)) for position, fee in actions["keys"]]
        require(keys and keys[0] == (0, 0) and keys == sorted(set(keys)), "ORDERED_FEE_STATE_KEYS_INVALID")
        require(len(keys) == prepared["augmented_states"], "AUGMENTED_STATE_COUNT_MISMATCH")
        require(all(type(position) is int and 0 <= position < len(world["states"]) and 0 <= fee <= 2 for position, fee in keys), "FEE_STATE_KEY_RANGE")
        require(set(actions["actions"]) == set(labels), "ACTION_LABEL_SET_MISMATCH")
        vectors = {label: bytes.fromhex(value) for label, value in actions["actions"].items()}
        for vector in vectors.values():
            require(len(vector) == len(keys), "ACTION_VECTOR_LENGTH_MISMATCH")
            require(all(0 <= selected < len(world["masks"][position]) and world["masks"][position][selected] for selected, (position, fee) in zip(vector, keys)), "ILLEGAL_SAVED_ACTION")
        require(all(re.fullmatch(r"[0-9a-f]{64}", actions[key]) for key in ("hidden49_sha256", "parent_output_sha256")), "SAVED_ACTOR_HASH_FORMAT_INVALID")
        physical_states += len(world["states"])
        augmented_states += len(keys)
        cached_evaluations += 2 * len(set(vectors.values()))
        raw = reader.entry(options.run, pmf_entry, "PMF_bytes_pinned", False)
        pmf_digest.update(json.dumps(pin(raw), sort_keys=True, separators=(",", ":")).encode() + b"\n")
        record = json.loads(gzip.decompress(raw))
        require(record["name"] == row["name"] and record["split"] == row["split"], "PMF_WORLD_IDENTITY_MISMATCH")
        require(set(record["laws"]) == set(LAWS), "PMF_LAW_SET_MISMATCH")
        domain = row["split"]
        for law in LAWS:
            require(set(record["laws"][law]) == set(labels), "PMF_LABEL_SET_MISMATCH")
            parsed = {}
            for label in labels:
                saved = record["laws"][law][label]
                cache_key = (tuple(tuple(pair) for pair in saved["payoff"]), *(saved[key] for key in ("mean", "calls", "fees", "completion")))
                if cache_key not in parsed:
                    parsed[cache_key] = exact.parse_pmf(saved)
                distribution, local = parsed[cache_key]
                terms[domain][law][label].extend(distribution)
                for key, value in local.items():
                    totals[domain][law][label][key] += value
                local_records += 1
    require(local_records == 512 * 15 * 2, "LOCAL_PMF_RECORD_COUNT_MISMATCH")
    counts = result["counts"]
    for key, expected in (("graph_calls", 1024), ("graph_states", physical_states),
                          ("fresh_original_Actor_predict_calls", physical_states), ("fresh_explicit_representation_calls", physical_states),
                          ("fresh_single_state_residual_forwards", 13 * augmented_states),
                          ("qualification_Actor_predict_calls", 76984), ("complete_binary_PMFs", cached_evaluations)):
        require(counts[key] == expected, "RECORDED_EXECUTION_COUNT_IDENTITY_MISMATCH")
    return terms, totals, {"worlds": 512, "physical_states": physical_states, "augmented_states": augmented_states,
                           "saved_local_PMF_records": local_records, "recorded_deduplicated_policy_PMFS": cached_evaluations,
                           "recorded_single_state_residual_forwards": 13 * augmented_states,
                           "ordered_PMF_bytes_digest_sha256": pmf_digest.hexdigest(), "all_PMF_file_pins_verified": True}


def audit_metrics(terms, totals, labels, statistics, eta):
    values, displayed, certificates, auxiliary = {}, {}, {}, {}
    hash_matches = 0
    for cohort in ("pooled512", "iid", "ood"):
        world_count = 512 if cohort == "pooled512" else 256
        reported = statistics["metrics"] if cohort == "pooled512" else statistics["domain_metrics"][cohort]
        require(set(reported) == set(LAWS), "STATISTICS_LAW_SET_MISMATCH")
        values[cohort], displayed[cohort], certificates[cohort], auxiliary[cohort] = {}, {}, {}, {}
        for law in LAWS:
            require(set(reported[law]) == set(labels), "STATISTICS_LABEL_SET_MISMATCH")
            values[cohort][law], displayed[cohort][law], certificates[cohort][law], auxiliary[cohort][law] = {}, {}, {}, {}
            for label in labels:
                if cohort == "pooled512":
                    local_terms = terms["iid"][law][label] + terms["ood"][law][label]
                    local_totals = {key: totals["iid"][law][label][key] + totals["ood"][law][label][key] for key in totals["iid"][law][label]}
                else:
                    local_terms, local_totals = terms[cohort][law][label], totals[cohort][law][label]
                means = {key: value / world_count for key, value in local_totals.items()}
                metrics, certificate = exact.pooled_metrics(local_terms, means["calls"], eta, world_count)
                require(metrics["mean"] == means["mean"], "COHORT_POOLED_MEAN_MISMATCH")
                require(set(reported[law][label]) == set(exact.METRIC_NAMES), "STATISTICS_METRIC_SET_MISMATCH")
                for metric, value in metrics.items():
                    exact.compare_scalar(value, reported[law][label][metric])
                    hash_matches += 1
                values[cohort][law][label] = metrics
                displayed[cohort][law][label] = {key: exact.scalar(value) for key, value in metrics.items()}
                certificates[cohort][law][label] = certificate
                auxiliary[cohort][law][label] = {key: exact.scalar(means[key]) for key in ("fees", "completion")}
    comparisons = {}
    reported_budget_matches = computed_domain_budgets = 0
    for cohort in values:
        comparisons[cohort] = {}
        for law in LAWS:
            comparisons[cohort][law] = {}
            if cohort == "pooled512":
                require(set(statistics["budgets"][law]) == set(BASELINES), "STATISTICS_BASELINE_SET_MISMATCH")
            for baseline in BASELINES:
                comparisons[cohort][law][baseline] = {}
                if cohort == "pooled512":
                    require(set(statistics["budgets"][law][baseline]) == set(labels), "BUDGET_LABEL_SET_MISMATCH")
                for label in labels:
                    checks = exact.budget(values[cohort][law][label], values[cohort][law][baseline])
                    if cohort == "pooled512":
                        require(checks == statistics["budgets"][law][baseline][label], "POOLED_BUDGET_FLAG_MISMATCH")
                        reported_budget_matches += 4
                    else:
                        computed_domain_budgets += 4
                    comparisons[cohort][law][baseline][label] = {"checks": checks, "all_four_pass": all(checks.values()),
                        "candidate_minus_baseline": {key: exact.scalar(values[cohort][law][label][key] - values[cohort][law][baseline][key]) for key in exact.METRIC_NAMES[:4]}}
    require(hash_matches == 540 and reported_budget_matches == 240 and computed_domain_budgets == 480, "EXACT_COMPARISON_COUNT_MISMATCH")
    return values, displayed, certificates, auxiliary, comparisons


def audit_paired_inference(reader, options, result, statistics, protocol, values, labels):
    inference = statistics["inference"]
    edited = [label for label in labels if label not in CONTROLS]
    specifications = [(law, baseline, label, metric) for law in LAWS for baseline in BASELINES for label in edited for metric in ("mean", "calls")]
    require(len(specifications) == inference["family_size"] == 96 and inference["candidate_reselection"] is False, "INFERENCE_FAMILY_MISMATCH")
    require(Fraction(inference["family_alpha"]) == Fraction(str(protocol["inference"]["family_alpha"])) == Fraction(1, 20), "INFERENCE_ALPHA_MISMATCH")
    require(inference["range_widths"] == {"mean_difference": 8, "call_reduction": 12} and inference["hoeffding_log_upper"] == 8, "INFERENCE_RANGE_LOG_MISMATCH")
    require(inference["population_CVaR_claim"] == "not established", "UNEXPECTED_POPULATION_CVAR_CLAIM")
    require(inference["bootstrap_preserves_pairing_and_strata"] is True, "BOOTSTRAP_PAIRING_DECLARATION_MISMATCH")
    require(inference["bootstrap_replicates"] == protocol["inference"]["bootstrap_replicates"] == 4000, "BOOTSTRAP_REPLICATE_COUNT_MISMATCH")
    require(inference["bootstrap_seed"] == protocol["inference"]["bootstrap_seed"], "BOOTSTRAP_SEED_DECLARATION_MISMATCH")
    require(sum((Fraction(8 ** degree, math.factorial(degree)) for degree in range(21)), Fraction()) > 1920, "HOEFFDING_LOG_CERTIFICATE_FAILURE")
    root_upper = Fraction(math.isqrt((1 << 160) // 128) + 1, 1 << 80)
    require(root_upper ** 2 >= Fraction(1, 128), "HOEFFDING_UPWARD_ROOT_FAILURE")
    draws_bytes = reader.entry(options.run, result["bootstrap_draws"], "saved_bootstrap_draws_no_resampling", False)
    raw = gzip.decompress(draws_bytes)
    require(len(raw) == 4000 * 96 * 8, "BOOTSTRAP_DRAW_EXTENT_MISMATCH")
    draws = array("d")
    draws.frombytes(raw)
    if sys.byteorder != "little":
        draws.byteswap()
    require(all(math.isfinite(value) for value in draws), "BOOTSTRAP_DRAW_NONFINITE")
    positive, maximum_ulp_allowance_used = 0, 0
    require(len(inference["comparisons"]) == 96, "INFERENCE_COMPARISON_COUNT_MISMATCH")
    for column, (specification, reported) in enumerate(zip(specifications, inference["comparisons"], strict=True)):
        law, baseline, label, metric = specification
        require(tuple(reported[key] for key in ("law", "baseline", "label", "metric")) == specification, "PAIRED_INFERENCE_ORDER_MISMATCH")
        orientation = 1 if metric == "mean" else -1
        observed = orientation * (values["pooled512"][law][label][metric] - values["pooled512"][law][baseline][metric])
        radius = (8 if metric == "mean" else 12) * root_upper
        exact.compare_scalar(observed, reported["empirical"])
        exact.compare_scalar(radius, reported["hoeffding_radius"])
        exact.compare_scalar(observed - radius, reported["hoeffding_lower"])
        require(reported["simultaneous_positive"] == (observed > radius), "SIMULTANEOUS_FLAG_MISMATCH")
        positive += observed > radius
        ordered = sorted(draws[column::96])
        for probability, saved_endpoint in zip((0.025, 0.975), reported["bootstrap_95_percentile"], strict=True):
            index = 3999 * probability
            lower = math.floor(index)
            weight = index - lower
            left, right = ordered[lower], ordered[lower + 1]
            percentile = right - (right - left) * (1 - weight) if weight >= 0.5 else left + (right - left) * weight
            require(math.nextafter(percentile, -math.inf) <= saved_endpoint <= math.nextafter(percentile, math.inf), "SAVED_BOOTSTRAP_PERCENTILE_MISMATCH")
            maximum_ulp_allowance_used = max(maximum_ulp_allowance_used, int(saved_endpoint != percentile))
    return {"paired_empirical_exact_hash_matches": 96, "hoeffding_component_exact_hash_matches": 192,
            "simultaneous_flags_matched": 96, "simultaneously_positive_count": positive,
            "bootstrap_draws_identity_verified": True, "bootstrap_saved_percentile_endpoints_checked": 192,
            "bootstrap_percentile_max_one_ULP_allowance_used": maximum_ulp_allowance_used,
            "bootstrap_resamples_generated": 0, "bootstrap_weight_or_pairing_replay_performed": False,
            "bootstrap_scope": "saved F64 draw matrix and percentile calculation only; pairing/strata algorithm source checked, weights not replayed",
            "formal_population_target": "pooled equal IID/OOD mixture mean and calls only; domain metrics are descriptive",
            "population_CVaR_claim": "not established"}


def review(options):
    started = time.process_time()
    require(options.completed_run_authorized, "ROOT_COMPLETION_AUTHORIZATION_REQUIRED")
    reader = Inputs()
    plan = json.loads(options.plan.read_bytes())
    for filename, expected in plan["reviewer_modules"].items():
        check_pin(Path(__file__).with_name(filename).read_bytes(), expected)
    result_bytes = reader.read(options.run / "RESULT.json", role="completed_result", manifest=True)
    result = json.loads(result_bytes)
    require(result.get("completed") is True, "RESULT_NOT_COMPLETED")  # Nothing else from run is read before this gate.
    if options.result_sha256:
        check_pin(result_bytes, {"sha256": options.result_sha256})
    require(result["candidate_reselection"] is False and result["production_adoption"] is False and result["new_gradient_steps"] == 0, "RESULT_SCOPE_DECLARATION_MISMATCH")
    require(result["new_worlds"] == 512, "RESULT_WORLD_COUNT_MISMATCH")
    protocol, family, locations, ancestry = source_and_family(options, reader, plan, result)
    labels = sorted([*CONTROLS, *family["parameters"]])
    require(labels == plan["fixed_labels"] and len(labels) == 15, "FIXED_LABEL_SET_MISMATCH")
    require(set(protocol["parameter_family"]["controls"]) == CONTROLS and protocol["parameter_family"]["selection_after_sampling"] is False, "FIXED_CONTROL_CONTRACT_MISMATCH")
    rows, sampling = sampling_evidence(options, reader, plan, protocol, locations, result)
    statistics = reader.entry(options.run, result["statistics"], "statistics_result")
    require(statistics["completed"] is True and statistics["worlds"] == 512 and statistics["labels"] == labels, "STATISTICS_COMPLETION_OR_LABEL_MISMATCH")
    require(set(statistics["domain_metrics"]) == set(DOMAINS) and set(statistics["budgets"]) == set(LAWS), "STATISTICS_COHORT_MISMATCH")
    require(statistics["candidate_reselection"] is False and statistics["production_adoption"] is False and statistics["new_training_steps"] == 0, "STATISTICS_SCOPE_DECLARATION_MISMATCH")
    terms, totals, counts = audit_records(options, reader, protocol, rows, labels, result)
    values, metrics, certificates, auxiliary, comparisons = audit_metrics(terms, totals, labels, statistics, Fraction(protocol["risk_threshold"]))
    inference = audit_paired_inference(reader, options, result, statistics, protocol, values, labels)
    require((options.run / "RESULT.json").read_bytes() == result_bytes, "RESULT_CHANGED_DURING_REVIEW")
    counts.update(labels=15, laws=2, cohorts=3, groups=90, exact_metric_hash_matches=540, pooled_mass_one_checks=90,
                  reported_pooled_budget_boolean_matches=240, computed_domain_budget_booleans=480, parameter_vectors_matched_to_development=12)
    modules = {name: pin(Path(__file__).with_name(name).read_bytes()) for name in ("fresh512_verify.py", "fresh512_exact.py", "fresh512_lineage.py")}
    return {"schema": "fresh512-independent-evidence-review-v1", "completed": True, "all_checks_passed": True,
            "counts": counts, "labels": labels, "cohort_world_counts": {"pooled512": 512, "iid": 256, "ood": 256},
            "metrics": metrics, "budget_comparisons": comparisons, "variational_certificates": certificates,
            "auxiliary_saved_expectations": auxiliary, "sampling_evidence": sampling, "paired_inference": inference,
            "source_ancestry": ancestry, "parameter_identities": {label: {key: value[key] for key in ("bytes", "sha256", "development_role", "development_label")} for label, value in plan["parameters"].items()},
            "provenance": {"source_plan": pin(options.plan.read_bytes()), "reviewer_modules": modules,
                           "manifest_identities": reader.manifests, "checked_reads": reader.read_count, "checked_bytes": reader.bytes_read,
                           "ordered_checked_content_digest_sha256": reader.digest.hexdigest(),
                           "PMF_member_hashes_present_and_verified": True,
                           "original_RESULT_directly_pins_graph_action_PMF_top_manifests": False,
                           "pre_outcome_public_world_snapshot_pin_verified": True,
                           "ordering_and_entropy_limit": "frozen declarations/source order and immutable snapshots; hashes alone do not prove runtime chronology or entropy quality"},
            "scope": {"algorithm": "full loss CDF with atom ties, then exact Fraction t+20*E[(loss-t)+]; equal worlds separately in IID256/OOD256 and pooled512",
                      "calls_validation": "exact aggregation of saved expected calls; no state-graph rollout",
                      "domain_budget_status": "independently derived; original statistics reports pooled budgets only",
                      "qualification_status": "saved full original177 qualification pins checked, Actor not rerun",
                      "saved_hidden_and_parent_hashes": "format checked; underlying fresh arrays are not separately saved for independent recomputation",
                      "sampling": "logged signatures, fixed history exclusion, contiguous proposals and peer retention checked; no RNG replay",
                      "external_validity": protocol["external_validity"], "new_worlds_generated_by_reviewer": 0, "Actor_calls_by_reviewer": 0,
                      "new_fits": 0, "new_residual_forwards": 0, "new_resamples": 0, "candidate_selected": None, "production_adoption": False},
            "resources": {"CPU_seconds": time.process_time() - started, "CPU_hard_limit_seconds": 25,
                          "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}}


def interrupted(signum, frame):
    raise TimeoutError("FRESH_REVIEW_RESOURCE_LIMIT")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("run", "inputs", "source-root"):
        parser.add_argument("--" + argument, type=Path, required=True)
    parser.add_argument("--plan", type=Path, default=Path(__file__).with_name("fresh512_plan.json"))
    parser.add_argument("--output", type=Path, default=Path(__file__).parent)
    parser.add_argument("--override", action="append", default=[], metavar="ROLE=PATH")
    parser.add_argument("--value-core", type=Path)
    parser.add_argument("--result-sha256")
    parser.add_argument("--completed-run-authorized", action="store_true", required=True)
    options = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (24, 25))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
    signal.signal(signal.SIGXCPU, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(90)
    started_wall = time.monotonic()
    try:
        result = review(options)
    except Exception as error:
        message = str(error)
        code = message if type(error) in (ValueError, TimeoutError) and re.fullmatch(r"[A-Z0-9_]+", message) else type(error).__name__
        result = {"completed": False, "all_checks_passed": False, "error_code": code, "production_adoption": False,
                  "resources": {"process_CPU_seconds": time.process_time(), "CPU_hard_limit_seconds": 25}}
    finally:
        signal.alarm(0)
    result["wall_seconds"] = time.monotonic() - started_wall
    options.output.mkdir(parents=True, exist_ok=True)
    with (options.output / "fresh512_review.public.json").open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    print(json.dumps({key: result[key] for key in ("completed", "all_checks_passed", "counts", "resources", "error_code") if key in result}, sort_keys=True))
    return 0 if result["completed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
