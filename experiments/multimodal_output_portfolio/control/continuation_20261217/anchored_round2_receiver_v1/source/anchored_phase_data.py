"""Data-only reception of one complete fresh anchored phase observation record.

The saved normal schedule, cumulative clocks and norm-record shapes are checked.
No model, VJP, LP, norm kernel, codec or clock sampler is called. Integer bins
are not weighted or reconstructed from gradient words. RUSAGE_SELF observations
exclude child CPU; child and common-cgroup accounting remains a separate gate.
"""
from fractions import Fraction as F
import hashlib
import json
import math
import struct

CHECKS = 0
EXPECTED = {
    "admission": 1, "data_load": 1, "radius": 1, "proxy": 1, "proposal": 1,
    "basis_row": 48, "norm": 56, "gram": 1, "model_build": 1, "lp_child": 1,
    "model_check": 1, "direction_composition": 1, "native_read": 96,
    "endpoint_freeze": 1, "endpoint": 3, "postimage": 1
}
FIXTURES = (("zero_and_signed_zero", 2, 0), ("unit", 1, 4),
            ("positive_negative", 2, 4), ("rho_equality", 1, 0),
            ("half_rho_equality", 1, -1), ("smallest_hg", 1, -149),
            ("largest_f32", 1, 132), ("mixed_exponents", 4, 84))
CLOCKS = ("process_cpu_seconds", "monotonic_seconds", "ru_utime_seconds", "ru_stime_seconds")
COUNTERS = ("ru_minflt", "ru_majflt", "ru_inblock", "ru_oublock",
            "ru_nvcsw", "ru_nivcsw", "ru_maxrss_KiB")
WORK = {"normal_spans": 0, "boundary_events": 0, "snapshots": 0,
        "snapshot_fields": 0, "norm_records": 0, "integer_bin_values_shape_checked": 0,
        "phase_seconds_differences": 0, "phase_counter_differences": 0,
        "point_monotonic_comparisons": 0}


def need(ok, why):
    global CHECKS
    CHECKS += 1
    if not ok:
        raise ValueError(why)


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")


def pair(value):
    value = F(value)
    return [str(value.numerator), str(value.denominator)]


def fraction(value):
    need(type(value) is list and len(value) == 2 and
         all(type(x) is str and 1 <= len(x) <= 512 for x in value), "bounded rational pair")
    a, b = map(int, value)
    need(str(a) == value[0] and str(b) == value[1] and b > 0, "canonical rational integers")
    result = F(a, b)
    need(pair(result) == value, "reduced canonical rational pair")
    return result


def tick(callback, phase, count):
    if callback is not None:
        callback(phase, count)


def snapshot(raw):
    need(type(raw) is dict and set(raw) == set(CLOCKS + COUNTERS), "complete raw resource snapshot")
    for name in CLOCKS:
        value = raw[name]
        need(type(value) is float and math.isfinite(value) and value >= 0, "finite nonnegative clock observation")
        WORK["snapshot_fields"] += 1
    for name in COUNTERS:
        need(type(raw[name]) is int and 0 <= raw[name] < (1 << 63), "nonnegative Linux rusage counter")
        WORK["snapshot_fields"] += 1
    WORK["snapshots"] += 1


def norm_declarations(proposal, native, basis, callback):
    functional = proposal["fixed_norm_functional_contract"]
    need(basis["rows"] == 48 and basis["parameter_words"] == 827123
         and basis["chunk_words"] == 4096 and basis["blocks"] == 202
         and basis["last_block_words"] == 3827
         and basis["stream_sha256_verified_files"] == 48
         and basis["new_VJP_calls_in_this_module"] == 0
         and basis["consumed_fresh_anchored_VJP_rows"] == 48
         and basis["reused_old_gradient_rows"] == 0
         and basis["text_mask_applied_before_new_scale_and_all_contractions"] is True
         and basis["float_contraction_not_exact_neural_derivative_certificate"] is True
         and basis["F32_word_image_inclusion_claimed"] is False,
         "saved fresh basis declarations, not recomputed norms or Gram")
    need(functional["fixed_functional_cases"] == 8 and functional["input_words"] == 13
         and functional["not_neural_or_quality_cases"] is True
         and len(functional["records"]) == 8 and len(basis["basis"]) == 48
         and len(native["records"]) == 48, "complete saved fixture and native norm menus")
    records = []
    for item, (name, width, exponent) in zip(functional["records"], FIXTURES):
        need(item["name"] == name and item["passed"] is True
             and item["expected_scale_exponent"] == exponent
             and type(item["input_f64_hex"]) is str and len(item["input_f64_hex"]) == 16 * width,
             "fixed fixture record; saved success is not independently rerun")
        values = struct.unpack("<" + "d" * width, bytes.fromhex(item["input_f64_hex"]))
        need(all(math.isfinite(x) for x in values), "complete finite stored fixture words")
        need(item["exact_direct_fraction_reference"] == item["norm_record"]["exact_square_sum"],
             "stored fixture reference binds the exported record")
        records.append(("fixture:" + name, width, item["norm_record"]))
    for index, (item, source) in enumerate(zip(basis["basis"], native["records"])):
        need(item["row"] == source["ordinal"] == index
             and item["source_gradient_sha256"] == source["file"]["sha256"]
             and item["text_projection_before_exact_norm_and_scale"] is True,
             "all48 saved native norm record identities")
        records.append(("native:" + str(index), 827123, item["exact_norm"]))
    summaries = []
    for index, (label, width, record) in enumerate(records):
        tick(callback, "norm_record_structure", index)
        n = record["nonzero_words"]
        need(record["label"] == label and record["coordinate_words"] == width
             and type(n) is int and 0 <= n <= width
             and (label.startswith("fixture:") or n <= 535203),
             "declared coordinate count and text-masked support")
        need(record["E_min"] == -171 and record["E_max"] == 127
             and record["mantissa_limb_bits"] == [18, 18, 17]
             and record["coefficient_shifts"] == [0, 18, 36, 54, 72]
             and record["grid_denominator_power"] == 446
             and record["integer_scatter_calls"] == 1 and record["integer_coefficient_lanes"] == 5
             and record["expanded_index_is_read_only"] is True
             and record["additional_stack_int64_words"] == 5 * n
             and record["float_norm_used_for_scale"] is False, "norm2d fixed exported representation")
        bins = record["integer_bins"]
        need(type(bins) is list and len(bins) == 5, "all five coefficient lanes")
        active = False
        for lane in bins:
            need(type(lane) is list and len(lane) == 299, "all exponent bins")
            for value in lane:
                need(type(value) is int and 0 <= value < (1 << 57), "bounded nonnegative stored bin")
                active = active or value != 0
                WORK["integer_bin_values_shape_checked"] += 1
        text = record["grid_numerator"]
        need(type(text) is str and 1 <= len(text) <= 218 and text.isdigit(), "bounded saved grid numerator")
        numerator = int(text)
        need(str(numerator) == text and 0 <= numerator < (1 << 722)
             and (n == 0) == (numerator == 0) and active == (numerator > 0),
             "stored zero/nonzero consistency, not a native norm reconstruction")
        need(fraction(record["exact_square_sum"]) == F(numerator, 1 << 446),
             "saved numerator and reduced fraction are the same data value")
        WORK["norm_records"] += 1
        summaries.append({"label": label, "coordinate_words": width, "nonzero_words": n,
                          "integer_bin_values": 1495, "integer_scatter_calls": 1,
                          "complete_record_sha256": hashlib.sha256(canonical(record)).hexdigest()})
    need(WORK["norm_records"] == 56 and WORK["integer_bin_values_shape_checked"] == 83720,
         "fixed complete structural norm menu")
    return summaries


def expected_boundaries(native):
    events, stack, counts = [], [], {name: 0 for name in EXPECTED}
    next_id = 0

    def begin(phase, label):
        nonlocal next_id
        token = {"id": next_id, "phase": phase, "label": label,
                 "parent_id": stack[-1]["id"] if stack else None}
        next_id += 1
        counts[phase] += 1
        events.append(dict(token, edge="begin"))
        stack.append(token)

    def end():
        token = stack.pop()
        events.append(dict(token, edge="end", outcome="normal", exception_type=None))

    def one(phase, label):
        begin(phase, label)
        end()

    records = native["records"]
    need(type(records) is list and len(records) == 48, "complete fresh native source schedule")
    for index, item in enumerate(records):
        pin = item["file"]
        digest = pin["sha256"]
        need(item["ordinal"] == index and item["context"] == index // 6
             and item["modality"] == 1 + (index % 6) // 2
             and item["family"] == ("continuous_q" if index % 2 == 0 else "legacy_cell")
             and item["dtype"] == "f32le" and item["parameter_words"] == 827123
             and item["native_before_any_F64_conversion"] is True
             and item["create_graph"] is False and item["allow_unused"] is True
             and pin["name"] == f"gradients/{index:02d}.f32le" and pin["bytes"] == 3308492,
             "all48 distinct file positions and saved native row declarations")
        need(type(digest) is str and len(digest) == 64
             and all(c in "0123456789abcdef" for c in digest), "bound native reader label")
    one("admission", "exact_source_input_and_runtime")
    one("data_load", "train_bank_and_received_anchor_archives")
    one("radius", "received_exact_theta0_to_anchor")
    one("proxy", "fresh_shared8_graphs_48_native_VJPs")
    begin("proposal", "same_current_proxy_basis_one_LP_and_direction")
    for name, _width, _exponent in FIXTURES:
        one("norm", "fixture:" + name)
    for index, item in enumerate(records):
        begin("basis_row", str(index))
        one("native_read", item["file"]["sha256"])
        one("norm", "native:" + str(index))
        end()
    one("gram", "all_2304_entries")
    one("model_build", "same_current96_signed_rows")
    one("lp_child", "single_existing_isolated_HiGHS")
    one("model_check", "full96_exact_current_primal")
    begin("direction_composition", "all48_fresh_anchored_columns")
    for item in records:
        one("native_read", item["file"]["sha256"])
    end()
    end()
    one("endpoint_freeze", "all_three_new_F32_checkpoints")
    for label in ("lambda_1", "lambda_1_2", "lambda_1_4"):
        one("endpoint", label)
    one("postimage", "all_original_inputs_and_created_payloads")
    need(not stack and next_id == 215 and len(events) == 430 and counts == EXPECTED,
         "independently reconstructed complete source phase schedule")
    return events


def receive(proposal, native, basis, progress, runtime, result, implementation, callback=None):
    need(CHECKS == 0 and all(value == 0 for value in WORK.values()),
         "fresh single-use phase data module")
    need(proposal["schema"] == "fresh-anchored-single-LP-restoration-proposal.v1"
         and proposal["fresh_VJP_rows"] == 48 and proposal["all_new_Gram_entries"] == 2304
         and proposal["one_LP"] is True
         and proposal["proxy_certificate_does_not_replace_actual_endpoints"] is True,
         "saved current proposal declares the original anchored work menu")
    need(result["schema"] == "neural-media-full-theta-phase1-anchored-feedback-round2.v1"
         and result["status"] == "COMPLETE_FIXED_FRESH_ANCHORED_PROXY_ONE_LP_THREE_ENDPOINTS"
         and result["fixed_menu_completed"] is True and result["proposal_completed"] is True
         and result["publication_complete"] is True
         and result["new_VJP_calls"] == 48 and result["new_shared_proxy_graphs"] == 8
         and result["reused_native_rows"] == 0
         and result["new_exact_native_norm_calls"] == 48 and result["fixed_norm_fixtures"] == 8
         and result["new_Gram_contractions"] == 2304 and result["new_solver_calls"] == 1
         and result["feedback_forward_calls"] == 48 and result["feedback_backward_calls"] == 288
         and result["objective_arms_started"] == 0 and result["heldout_contexts_loaded"] == 0,
         "normal work declarations, not an independent VJP or candidate-feasibility proof")
    summaries = norm_declarations(proposal, native, basis, callback)
    expected = expected_boundaries(native)
    observed = progress["phase_observations"]
    need(type(observed) is dict and len(canonical(observed)) <= 1 << 20,
         "complete bounded original observation object")
    need(observed["schema"] == "anchored-feedback-round-raw-phase-observations.v1"
         and observed["event_capacity"] == 512 and observed["expected_complete_boundary_events"] == 430
         and observed["expected_phase_entries"] == EXPECTED
         and observed["entered"] == observed["closed"] == observed["normal"] == EXPECTED
         and observed["open_phases"] == [] and observed["recording_errors"] == []
         and observed["recording_failed"] is False,
         "all normal observation fields, not just a false failure flag")
    need(observed["events_are_raw_cumulative_observations"] is True
         and observed["clock_and_rusage_values_used_for_candidate_or_control_selection"] is False
         and observed["no_old_phase_timings_reconstructed"] is True
         and observed["resource_scope"] == "RUSAGE_SELF snapshots are inclusive; child and common-cgroup totals are separate",
         "original observation scope")
    need(implementation["fresh_VJP_rows"] == 48
         and implementation["new_masked_basis_columns"] == 48
         and implementation["all_new_Gram_entries"] == 2304
         and implementation["old_VJP_or_Gram_reuse"] is False
         and implementation["phase_entries"] == EXPECTED
         and implementation["complete_boundary_events"] == 430
         and implementation["boundary_event_capacity"] == 512
         and implementation["observation_JSON_cap_bytes"] == (1 << 20),
         "same frozen anchored observation and declared work menu")
    events = observed["events"]
    need(type(events) is list and len(events) == 430, "all430 actual boundaries retained")
    runtime_copy = {key: value for key, value in observed.items() if key != "events"}
    runtime_copy["event_count"] = 430
    need(runtime["phase_observation_summary"] == runtime_copy,
         "runtime shares the exact two snapshots and complete summary without resampling")
    need(progress["progress"]["stage"] == "fixed_menu_complete"
         and progress["proposal_progress"]["stage"] == "coefficient_composition_complete_pending_actual_acceptance",
         "normal completed progress retained")
    need(progress["proposal_progress"]["l2_basis_records"] == basis["basis"]
         and progress["proposal_progress"]["fixed_norm_functional_contract"]
         == proposal["fixed_norm_functional_contract"],
         "complete progress aliases preserve all saved basis and fixture records")
    before, final = progress["counters"], result["counters"]
    need(set(before) == set(final) and before["checks"] <= final["checks"]
         and all(before[key] == final[key] for key in before if key != "checks"),
         "normal saved scientific counters differ only by later publication checks")
    points = [observed["raw_origin"]]
    stack, spans, depth = [], [], 0
    totals = {name: {"spans": 0, "process_cpu_seconds": F(0), "monotonic_seconds": F(0)}
              for name in EXPECTED}
    for ordinal, (event, wanted) in enumerate(zip(events, expected)):
        tick(callback, "phase_boundaries", ordinal)
        need(type(event) is dict and set(event) == set(wanted) | {"raw"}
             and {key: event[key] for key in wanted} == wanted,
             "exact source order, token, label, parent and normal closure")
        points.append(event["raw"])
        WORK["boundary_events"] += 1
        if event["edge"] == "begin":
            need(event["parent_id"] == (stack[-1][0]["id"] if stack else None),
                 "actual begin stack and parent")
            stack.append((event, ordinal))
            depth = max(depth, len(stack))
        else:
            need(stack and stack[-1][0]["id"] == event["id"], "actual LIFO closure")
            begin, begin_ordinal = stack.pop()
            deltas = {name: F.from_float(event["raw"][name]) - F.from_float(begin["raw"][name])
                      for name in ("process_cpu_seconds", "monotonic_seconds")}
            counter_delta = {name: event["raw"][name] - begin["raw"][name] for name in COUNTERS}
            need(all(x >= 0 for x in deltas.values()) and all(x >= 0 for x in counter_delta.values()),
                 "nonnegative cumulative observation differences")
            WORK["phase_seconds_differences"] += 2
            WORK["phase_counter_differences"] += 7
            WORK["normal_spans"] += 1
            total = totals[event["phase"]]
            total["spans"] += 1
            for name, value in deltas.items():
                total[name] += value
            spans.append({"id": event["id"], "phase": event["phase"], "label": event["label"],
                          "parent_id": event["parent_id"],
                          "begin_boundary": begin_ordinal,
                          "end_boundary": ordinal,
                          "inclusive_seconds_exact_from_saved_F64": {k: pair(v) for k, v in deltas.items()},
                          "rusage_counter_increments": counter_delta})
    points.append(observed["raw_publication_snapshot"])
    need(not stack and depth == 3 and len(spans) == 215, "normal complete stack, actual maximum depth three")
    for index, point in enumerate(points):
        snapshot(point)
        if index:
            for name in CLOCKS + COUNTERS:
                need(point[name] >= points[index - 1][name], "chronological cumulative field monotonicity")
                WORK["point_monotonic_comparisons"] += 1
    need(WORK == {"normal_spans": 215, "boundary_events": 430, "snapshots": 432,
                  "snapshot_fields": 4752, "norm_records": 56, "integer_bin_values_shape_checked": 83720,
                  "phase_seconds_differences": 430, "phase_counter_differences": 1505,
                  "point_monotonic_comparisons": 4741}, "complete fixed data-only observation menu")
    return {"schema": "fresh-anchored-independent-phase-data-reception.v1", "normal": True,
            "raw_observation_canonical_sha256": hashlib.sha256(canonical(observed)).hexdigest(),
            "work": dict(WORK), "expected_phase_counts": EXPECTED, "native_norm_records": summaries,
            "normal_spans": sorted(spans, key=lambda row: row["id"]),
            "inclusive_phase_sums": {name: {"spans": row["spans"],
                "process_cpu_seconds": pair(row["process_cpu_seconds"]),
                "monotonic_seconds": pair(row["monotonic_seconds"])} for name, row in totals.items()},
            "raw_origin": observed["raw_origin"],
            "raw_publication_snapshot": observed["raw_publication_snapshot"],
            "raw_clocks_independently_resampled": False,
            "RUSAGE_SELF_phase_CPU_excludes_child_CPU": True,
            "phase_wall_includes_child_wait_and_nesting": True,
            "child_and_common_cgroup_accounting_verified_by_this_helper": False,
            "fresh_VJP_provenance_reproved": False,
            "dyadic_scale_minimality_reproved": False,
            "Gram_or_direction_values_recomputed": False,
            "nested_phase_sums_may_overlap_and_must_not_be_added_as_exclusive_time": True,
            "rusage_counter_changes_are_not_bytes_or_exclusive_phase_cost": True,
            "ru_maxrss_is_lifetime_high_water_mark_not_phase_private_peak": True,
            "timing_observations_are_sequential_not_atomic": True,
            "old_failed_run_bottleneck_or_speedup_proved": False,
            "bin_weighted_sum_recomputed": False, "native_norm_values_reconstructed": False,
            "norm_kernel_or_functional_fixtures_rerun": False, "source_no_control_dependence_is_static_review_scope": True,
            "normal_receiver_is_not_a_new_successful_candidate_claim": True}
