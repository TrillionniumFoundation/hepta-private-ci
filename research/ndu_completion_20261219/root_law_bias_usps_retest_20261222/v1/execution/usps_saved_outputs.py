"""Check the complete saved USPS domain after actual child wait; no scientific imports."""
from collections import Counter
from fractions import Fraction
import hashlib
import struct
from usps_saved_helpers import read_json, records, fraction, interval, interval_record, fold, npz, volume_specs

SEEDS, ROWS, KEY = (7103, 8207, 9301), 2007, "parameter::theta.image_refiner__2__bias"
METRICS = ("quality", "reward", "correct", "pixel_error", "macs")
NEGATIVE = ("CE_upper_negative", "CE_lower_nonpositive", "quality_decreases", "reward_decreases",
            "MAC_increases", "correctness_decreases", "pixel_error_increases")


def flags(gain, delta):
    return dict(CE_upper_negative=gain[1] < 0, CE_lower_nonpositive=gain[0] <= 0,
        quality_decreases=delta["quality"] < 0, reward_decreases=delta["reward"] < 0,
        MAC_increases=delta["macs"] > 0, correctness_decreases=delta["correct"] < 0,
        pixel_error_increases=delta["pixel_error"] > 0)


def mean_interval(values):
    return interval_record(values[0] // ROWS, -((-values[1]) // ROWS))


def check(boot, output, plan):
    inner, planned = output / "science", plan["planned"]
    boot.need(planned["seeds"] == list(SEEDS) and planned["rows_per_seed"] == ROWS, "complete_fixed_domain")
    files = boot.inventory(inner)
    boot.need(read_json(boot, inner / "MANIFEST.json") ==
              {n: p for n, p in files.items() if n != "MANIFEST.json"}, "complete_science_manifest")
    expected = {"START.json", "DRIVER_RESULT.json", "MANIFEST.json", "RESULT.json",
                "CANDIDATE_ADMISSION.json", "USPS_INPUTS.npz", "CONVERSION.json", "INPUT_ORDER.json"}
    for seed in SEEDS:
        expected.update(str(seed) + "/" + n for n in ("SUMMARY.json", "ROLE_OBSERVATIONS.json", "CE_INTERVALS.jsonl.gz"))
        for start in range(0, ROWS, 32):
            expected.update(str(seed) + "/" + kind + "_" + str(start).zfill(4) + suffix
                            for kind, suffix in (("ARRAYS", ".npz"), ("TRACE", ".jsonl.gz")))
    boot.need(set(files) == expected and len(files) == planned["science_files"] == 395
              and max(p["bytes"] for p in files.values()) <= 1 << 27
              and sum(p["bytes"] for p in files.values()) <= plan["limits"]["output_limit_bytes"],
              "fixed_success_files_and_actual_total_bytes")
    driver, result = [read_json(boot, inner / n) for n in ("DRIVER_RESULT.json", "RESULT.json")]
    boot.need(driver["passed"] is True and driver["science_called"] is True and driver["first_error"] is None
              and driver["errors"] == [] and driver["identity_before"] == driver["identity_after"], "actual_driver_success")
    boot.need(result["passed"] is True and result["failure"] is None and result["work_plan_validated"] is True
              and result["plan"] == plan and result["input_before"] == result["input_after"]
              and result["array_before"] == result["array_after"] and result["final_identity_failure"] is None
              and result["new_fit_calls"] == result["explicit_sampler_draws"] == 0
              and result["all_three_including_training_rejections"] is True
              and result["evaluation_role"] == "fixed_external_distribution_retest"
              and result["official_test_domain_previously_exposed"] is True
              and result["real_holdout_qualified"] is False, "complete_evaluation_without_refit")
    io = result["io_before_final_result"]
    boot.need(io["errors"] == driver["io_after_result"]["errors"] == [], "persistent_io_latch_clear")
    order, admission = [read_json(boot, inner / n) for n in ("INPUT_ORDER.json", "CANDIDATE_ADMISSION.json")]
    ids = list(range(3000000, 3000000 + ROWS))
    boot.need(order["ids"] == ids and order["input_indices"] == list(range(ROWS))
              and order["all_three_candidates_admitted_before_decode"] is True and order["new_fits"] == 0
              and hashlib.sha256(struct.pack("<2007q", *ids)).hexdigest() == result["array_before"]["ids"]["sha256"],
              "all_source_rows_and_input_identity")
    boot.need(admission == result["candidate_admission"] and set(admission["admitted"]) == {str(s) for s in SEEDS}
              and admission["first_example_decode_not_started"] is True
              and admission["parent"]["all_three_kept_regardless_of_training_acceptance"] is True
              and set(admission["parent"]["original_acceptance"]) == {str(s) for s in SEEDS},
              "no_training_acceptance_filter")
    boot.need(read_json(boot, inner / "CONVERSION.json") == result["conversion"] == order["conversion"]
              and result["conversion_observation"]["attempted"] is True
              and result["conversion_observation"]["returned"] is True
              and result["conversion_observation"]["rows_returned"] == ROWS, "one_complete_conversion")
    array_specs = {k: result["array_before"][k] for k in ("x", "target", "labels", "ids")}
    arrays = {"USPS_INPUTS.npz": npz(boot, inner / "USPS_INPUTS.npz", array_specs)}
    boot.need(len(result["npz_reads"]) == 12 and all(r["opened"] and r["returned"] for r in result["npz_reads"])
              and len({r["path"] for r in result["npz_reads"]}) == 12, "all_twelve_original_npz_reads")
    total, traces, acceptances, negative_all = Counter(), {}, {}, {}

    def visit(name, count, action):
        iterator = records(boot, inner / name, count)
        while True:
            try:
                i, row = next(iterator)
            except StopIteration as final:
                size = final.value
                break
            action(i, row)
        boot.need(io["records_written"][name] == count and io["raw_reserved_bytes"][name] == size,
                  "complete_stream_count_and_raw_bytes")
        traces[name] = dict(records=count, uncompressed_bytes=size)

    for seed in SEEDS:
        tag = str(seed)
        negative = {k: [] for k in NEGATIVE}
        sums = {r: {k: Fraction(0) for k in METRICS} for r in ("baseline", "candidate", "delta")}
        ce_sums = {r: [0, 0] for r in ("baseline", "candidate", "gain")}
        saved_ce = []
        for start in range(0, ROWS, 32):
            end, row_arrays = min(start + 32, ROWS), []

            def pair(i, row):
                index = start + i
                boot.need(row["complete"] is True and row["seed"] == seed and row["input_index"] == index
                          and row["identifier"] == ids[index] and set(row["endpoints"]) == {"baseline", "candidate"}
                          and set(row["array_identities"]) == {"baseline", "candidate"}, "complete_paired_source_order")
                values, cis = {}, {}
                for role in ("baseline", "candidate"):
                    endpoint = row["endpoints"][role]
                    boot.need(endpoint["spec"] == dict(seed=seed, weight_role=role, input_index=index,
                              identifier=ids[index]), "fixed_role_in_endpoint")
                    total.update(fold(boot, endpoint))
                    metrics = endpoint["metrics"]
                    boot.need(set(metrics["expected"]) == set(METRICS) and metrics["qplus_denominator_power"] == 208
                              and metrics["quality_threshold"] == 0
                              and metrics["fee_binary64_hex"] == float(5e-6).hex(), "unchanged_metric_contract")
                    values[role] = {k: fraction(boot, v) for k, v in metrics["expected"].items()}
                    cis[role] = interval(boot, metrics["qplus_CE"])
                    for k in METRICS:
                        sums[role][k] += values[role][k]
                    for j in (0, 1):
                        ce_sums[role][j] += cis[role][j]
                delta = {k: values["candidate"][k] - values["baseline"][k] for k in METRICS}
                gain = (cis["candidate"][0] - cis["baseline"][1], cis["candidate"][1] - cis["baseline"][0])
                p = row["paired"]
                boot.need(set(p["expected_deltas"]) == set(METRICS)
                          and {k: fraction(boot, v) for k, v in p["expected_deltas"].items()} == delta
                          and interval(boot, p["paired_CE_gain"]) == gain, "independent_saved_pair_arithmetic")
                negative_flags = flags(gain, delta)
                boot.need(p["negative_or_unresolved"] == negative_flags
                          and all(type(v) is bool for v in p["negative_or_unresolved"].values()), "all_saved_negative_flags")
                for k, v in delta.items():
                    sums["delta"][k] += v
                for j in (0, 1):
                    ce_sums["gain"][j] += gain[j]
                for k, v in negative_flags.items():
                    if v:
                        negative[k].append(dict(input_index=index, identifier=ids[index]))
                saved_ce.append(dict(seed=seed, input_index=index, identifier=ids[index], risk_parameter=5,
                    baseline_CE=interval_record(*cis["baseline"]), candidate_CE=interval_record(*cis["candidate"]),
                    conditional_CE_gain=interval_record(*gain)))
                row_arrays.append(row["array_identities"])

            visit(tag + "/TRACE_" + str(start).zfill(4) + ".jsonl.gz", end - start, pair)
            name = tag + "/ARRAYS_" + str(start).zfill(4) + ".npz"
            arrays[name] = npz(boot, inner / name, volume_specs(boot, row_arrays, list(range(start, end)), ids[start:end]))
        boot.need(len(saved_ce) == ROWS, "complete_conditional_endpoint_intervals")

        def ce_row(i, row):
            boot.need({k: v for k, v in row.items() if k != "scope"} == saved_ce[i]
                      and row["scope"] == "Actual conditional endpoint intervals; retained for a separate uniform-root aggregation.",
                      "all_root_aggregation_inputs_retained")
        visit(tag + "/CE_INTERVALS.jsonl.gz", ROWS, ce_row)
        summary, roles = [read_json(boot, inner / tag / n) for n in ("SUMMARY.json", "ROLE_OBSERVATIONS.json")]
        boot.need(summary == result["summaries"][tag] and summary["seed"] == seed and summary["rows"] == ROWS
                  and summary["input_ids"] == ids and summary["negative_rows"] == negative
                  and summary["negative_counts"] == {k: len(v) for k, v in negative.items()}
                  and summary["pointwise_quality_nondecrease"] == (not negative["quality_decreases"]),
                  "all_per_seed_negative_rows_retained")
        for field, role in (("mean_before", "baseline"), ("mean_after", "candidate"), ("mean_delta", "delta")):
            boot.need(set(summary[field]) == set(METRICS) and all(fraction(boot, summary[field][k]) ==
                      sums[role][k] / ROWS for k in METRICS), "exact_saved_mean:" + field)
        for field, role in (("mean_baseline_conditional_CE", "baseline"), ("mean_candidate_conditional_CE", "candidate"),
                            ("mean_conditional_CE_gain", "gain")):
            boot.need(summary[field] == mean_interval(ce_sums[role]), "outward_saved_mean_interval:" + field)
        checks = dict(mean_quality_nondecrease=sums["delta"]["quality"] >= 0,
                      mean_pixel_error_nonincrease=sums["delta"]["pixel_error"] <= 0,
                      mean_conditional_net_CE_strict_increase=int(summary["mean_conditional_CE_gain"]["lo"]) > 0)
        boot.need(summary["independent_acceptance_checks"] == checks
                  and summary["accepted_for_fixed_usps_domain"] == all(checks.values())
                  and summary["uniform_root_CE_not_inferred_from_conditional_mean"] is True
                  and summary["candidate_fit_on_this_domain"] is False
                  and summary["evaluation_role"] == "fixed_external_distribution_retest"
                  and summary["official_test_domain_previously_exposed"] is True
                  and summary["real_holdout_qualified"] is False
                  and summary["acceptance_scope"] == "legacy_mean_conditional_CE_quality_pixel"
                  and summary["root_objective_acceptance_requires_separate_aggregation"] is True
                  and summary["population_improvement_proven"] is False and summary["production_adopted"] is False,
                  "three_independent_acceptance_gates")
        admitted = admission["admitted"][tag]
        boot.need(roles["original_identity"] == roles["current_identity"] == admitted["original"]
                  and roles["candidate_identity"] == admitted["candidate"]
                  and roles["expected_parent_roles"] == {"baseline": admitted["original"], "candidate": admitted["candidate"]}
                  and {k: v for k, v in admitted["candidate"].items() if k != KEY} ==
                      {k: v for k, v in admitted["original"].items() if k != KEY}
                  and roles["candidate_from_frozen_parent"] is True and roles["analytic_proposals"] == 0
                  and roles["source_proposals"] == 1 and roles["fit_calls"] == roles["optimizer_steps"] == 0,
                  "same_parent_candidates_without_new_fit")
        events = roles["assignment_events"]
        boot.need(roles["assignments"] == len(events) == 8029, "exact_role_copy_count")
        pattern = ("baseline", "baseline", "candidate", "baseline")
        for i, event in enumerate(events):
            boot.need(event == dict(index=i, role=pattern[i % 4] if i < 8028 else "baseline",
                                    copy_returned=True, validated=True), "all_exact_role_returns")
        cleanup = result["model_cleanup"][tag]
        boot.need(cleanup["restored"] is True and cleanup["observer_restored"] is True
                  and cleanup["assignments"] == 8029 and cleanup["candidate_identity"] == admitted["candidate"],
                  "final_model_and_observer_restore")
        acceptances[tag], negative_all[tag] = all(checks.values()), {k: len(v) for k, v in negative.items()}
    work = result["actual_work"]
    boot.need(dict(total) == work["total"] == planned["total"] and work["paired_rows"] == 6021
              and work["volumes_written"] == 189 and work["fit_calls"] == work["explicit_sampler_draws"] == 0,
              "all_actual_calls_refolded")
    boot.need(all(work["proof"].get(k) == v for k, v in planned["proof"].items())
              and 0 <= work["proof"].get("new_reward_exp_keys", -1) <= 3853440, "fixed_proof_work_observation")
    boot.need(len(traces) == planned["gzip_streams"] == 192
              and set(traces) == set(io["records_written"]) == set(io["raw_reserved_bytes"])
              and sorted(traces) == io["streams_closed"]
              and sum(t["records"] for t in traces.values()) == planned["total_jsonl_records"] == 12042,
              "complete_stream_closure")
    tracked = {n: p for n, p in files.items() if n not in {"START.json", "DRIVER_RESULT.json", "MANIFEST.json"}}
    boot.need(sum(p["bytes"] for p in tracked.values()) == driver["io_after_result"]["compressed_written_bytes"]
              and driver["candidate_acceptance"] == acceptances, "final_bytes_and_candidate_acceptance")
    return dict(files=files, traces=traces, npz_byte_checks=arrays, folded_work=dict(total),
        acceptance=acceptances, negative_counts=negative_all, root_aggregation_inputs={
            str(s): str(inner / str(s) / "CE_INTERVALS.jsonl.gz") for s in SEEDS},
        scope="All saved array identities, returned-call ledgers, paired arithmetic and mean intervals; no model, q+ compilation, new CE or root aggregation.")
