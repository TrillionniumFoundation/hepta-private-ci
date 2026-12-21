"""Data-only validation of complete normal phase observations and norm records.

This module never runs a norm kernel, model, VJP, solver, codec or clock sampler.
Stored integer bins are checked structurally; their neural-input provenance and
weighted-sum derivation are not re-proved here. Timing differences are inclusive.
"""
from fractions import Fraction as F
import hashlib
import json
import math
import struct

CHECKS = 0
EXPECTED = {"admission": 1, "data_load": 1, "native_admission": 1, "proposal": 1,
            "norm": 56, "basis_row": 48, "native_read": 96, "gram": 1,
            "model_build": 1, "finite_solver": 1, "model_check": 1,
            "direction_composition": 1, "endpoint_freeze": 1, "endpoint": 3, "postimage": 1}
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


def norm_declarations(proposal, native, callback):
    functional, basis = proposal["fixed_norm_functional_contract"], proposal["basis"]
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

    one("admission", "exact_source_input_and_runtime")
    one("data_load", "train_bank_and_saved_anchors")
    one("native_admission", "saved_48_native_rows")
    begin("proposal", "single_fixed_signed_kappa_round")
    for name, _width, _exponent in FIXTURES:
        one("norm", "fixture:" + name)
    for index, item in enumerate(native["records"]):
        digest = item["file"]["sha256"]
        need(type(digest) is str and len(digest) == 64
             and all(c in "0123456789abcdef" for c in digest), "bound native reader label")
        begin("basis_row", str(index))
        one("native_read", digest)
        one("norm", "native:" + str(index))
        end()
    one("gram", "all_2304_entries")
    one("model_build", "fixed_signed_195_rows")
    one("finite_solver", "fixed_16_by_16_by_195")
    one("model_check", "exact_and_upper_RHS")
    begin("direction_composition", "all_48_native_columns")
    for item in native["records"]:
        one("native_read", item["file"]["sha256"])
    end()
    end()
    one("endpoint_freeze", "all_three_F32_checkpoints")
    for label in ("lambda_1", "lambda_1_2", "lambda_1_4"):
        one("endpoint", label)
    one("postimage", "all_original_inputs_and_created_payloads")
    need(not stack and next_id == 214 and len(events) == 428 and counts == EXPECTED,
         "independently reconstructed complete source phase schedule")
    return events


def receive(proposal, native, progress, runtime, result, implementation, callback=None):
    need(CHECKS == 0 and all(value == 0 for value in WORK.values()),
         "fresh single-use phase data module")
    summaries = norm_declarations(proposal, native, callback)
    expected = expected_boundaries(native)
    observed = progress["phase_observations"]
    need(type(observed) is dict and len(canonical(observed)) <= 1 << 20,
         "complete bounded original observation object")
    need(observed["schema"] == "signed-kappa-norm2d-raw-phase-observations.v1"
         and observed["event_capacity"] == 512 and observed["expected_complete_boundary_events"] == 428
         and observed["expected_phase_entries"] == EXPECTED
         and observed["entered"] == observed["closed"] == observed["normal"] == EXPECTED
         and observed["open_phases"] == [] and observed["recording_errors"] == []
         and observed["recording_failed"] is False,
         "all normal observation fields, not just a false failure flag")
    need(observed["events_are_raw_cumulative_observations"] is True
         and observed["clock_and_rusage_values_used_for_candidate_or_control_selection"] is False
         and observed["no_old_phase_timings_reconstructed"] is True
         and observed["resource_scope"] == "RUSAGE_SELF; ru_maxrss units KiB on the admitted Linux host",
         "original observation scope")
    need(implementation["norm_primitive_calls_per_norm"] == 1
         and implementation["fixed_total_norm_calls"] == 56
         and implementation["complete_boundary_events"] == 428,
         "same frozen scientific implementation menu")
    events = observed["events"]
    need(type(events) is list and len(events) == 428, "all428 actual boundaries retained")
    runtime_copy = {key: value for key, value in observed.items() if key != "events"}
    runtime_copy["event_count"] = 428
    need(runtime["phase_observation_summary"] == runtime_copy,
         "runtime shares the exact two snapshots and complete summary without resampling")
    need(progress["progress"]["stage"] == "fixed_menu_complete"
         and progress["proposal_progress"]["stage"] == "finite_proposal_complete_pending_actual_acceptance",
         "normal completed progress retained")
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
    need(not stack and depth == 3 and len(spans) == 214, "normal complete stack, actual maximum depth three")
    for index, point in enumerate(points):
        snapshot(point)
        if index:
            for name in CLOCKS + COUNTERS:
                need(point[name] >= points[index - 1][name], "chronological cumulative field monotonicity")
                WORK["point_monotonic_comparisons"] += 1
    need(WORK == {"normal_spans": 214, "boundary_events": 428, "snapshots": 430,
                  "snapshot_fields": 4730, "norm_records": 56, "integer_bin_values_shape_checked": 83720,
                  "phase_seconds_differences": 428, "phase_counter_differences": 1498,
                  "point_monotonic_comparisons": 4719}, "complete fixed data-only observation menu")
    return {"schema": "signed-kappa-norm2d-independent-phase-data-reception.v1", "normal": True,
            "raw_observation_canonical_sha256": hashlib.sha256(canonical(observed)).hexdigest(),
            "work": dict(WORK), "expected_phase_counts": EXPECTED, "native_norm_records": summaries,
            "normal_spans": sorted(spans, key=lambda row: row["id"]),
            "inclusive_phase_sums": {name: {"spans": row["spans"],
                "process_cpu_seconds": pair(row["process_cpu_seconds"]),
                "monotonic_seconds": pair(row["monotonic_seconds"])} for name, row in totals.items()},
            "raw_origin": observed["raw_origin"],
            "raw_publication_snapshot": observed["raw_publication_snapshot"],
            "raw_clocks_independently_resampled": False,
            "nested_phase_sums_may_overlap_and_must_not_be_added_as_exclusive_time": True,
            "rusage_counter_changes_are_not_bytes_or_exclusive_phase_cost": True,
            "ru_maxrss_is_lifetime_high_water_mark_not_phase_private_peak": True,
            "timing_observations_are_sequential_not_atomic": True,
            "old_failed_run_bottleneck_or_speedup_proved": False,
            "bin_weighted_sum_recomputed": False, "native_norm_values_reconstructed": False,
            "norm_kernel_or_functional_fixtures_rerun": False, "source_no_control_dependence_is_static_review_scope": True,
            "normal_receiver_is_not_a_new_successful_candidate_claim": True}
