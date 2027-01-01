"""Finite containment and attainable-policy checks, separate from any oracle."""
from fractions import Fraction
import hashlib
from time import monotonic_ns
from .codec import Reader, decode
from .state_checks import verify_states
from gamma_history_reference_v1.problem import all_histories, legal, action, fee, parameters, PROFILE_WORDS, WEIGHTS_SHA

P256 = 1 << 256
P512 = 1 << 512


def interval(value, reader, scale):
    reader.need(type(value) is list and len(value) == 2
                and all(type(x) is int for x in value)
                and -2 * scale <= value[0] <= value[1] <= 0, "ordered_value_interval")
    return Fraction(value[0], scale), Fraction(value[1], scale)


def check_saved(candidate_raw, reference_raw, *, deadline_ns):
    reader = Reader(deadline_ns)
    candidate = decode(candidate_raw, 8 << 20, reader)
    reference = decode(reference_raw, 4 << 20, reader)
    reader.need(candidate["schema"] == "gamma-history-control-v1"
                and reference["schema"] == "gamma-history-reference-v1", "versioned_objectives")
    expected_histories = [[list(step) for step in h] for h in all_histories()]
    reader.need(candidate["histories"] == reference["histories"] == expected_histories,
                "complete_same_visible_histories")
    reader.need(candidate["objective_words"] == reference["objective_words"] == PROFILE_WORDS
                and candidate["binary_axis"] == reference["binary_axis"] == [-1, 1], "same_objective_axis")
    expected_model = hashlib.sha256(("gamma-phase-v1:alpha=2:beta_ticks=16:cap=24:" + WEIGHTS_SHA).encode("ascii")).hexdigest()
    reader.need(candidate["weights_sha256"] == WEIGHTS_SHA
                and candidate["gamma_model_id"] == expected_model
                and candidate["model_weights_versions"] == [candidate["weights_version"]] * 2,
                "original_model_and_file_version_binding")
    reader.need(candidate["selected"] == reference["selected"]
                and len(candidate["selected"]) == 73, "same_complete_candidate_policy")
    for history, selected in zip(all_histories(), candidate["selected"]):
        reader.need(selected in legal(history), "legal_visible_action")
    counts = {"model_construction": 1, "initial": 1, "predict_positive": 18,
              "observe_delta_zero": 72, "summarize": 73, "inverse_reserved": 182}
    reader.need(candidate["actual_counts"] == counts and len(candidate["calls"]) == 347,
                "candidate_actual_call_ledger")
    for row in candidate["calls"]:
        reader.need(row["attempted"] is True and row["local_returned"] is True
                    and row["outer_completed"] is True, "all_candidate_calls_completed")
    reader.need(candidate["work_after_reservations"]["reserved_units"]
                - candidate["entry_units_before"] == 79661904, "candidate_complete_reservation")
    reader.need(reference["work_after_reservations"]["reserved_units"]
                - reference["entry_units_before"] == 13690240 + 1536 * reference["h_calls"],
                "reference_complete_reservation")
    before, after = candidate["library_before"], candidate["library_after"]
    reader.need(set(before) == set(after) and all(after[k] >= before[k] for k in before),
                "original_counter_prefix")
    reader.need(after["elementary.inverse_calls"] - before["elementary.inverse_calls"] == 182,
                "182_original_public_inverse")
    reader.need(reference["completed_blocks"].get("count_term") == 105004
                and reference["completed_blocks"].get("backup_outer") == 218
                and reference["root_endpoint_calls"] == 436
                and 0 <= reference["h_calls"] <= 55808, "independent_call_ledger")
    reader.need(reference["original_library_before"] == reference["original_library_after"],
                "reference_zero_original_numeric_calls")
    exact = verify_states(candidate, reference, reader)
    for rows_to_admit in (reference["optimal_actions"], reference["policy_observation_actions"], candidate["actions"]):
        reader.need(type(rows_to_admit) is list and len(rows_to_admit) <= 182, "finite_action_rows")
        for row in rows_to_admit:
            reader.need(type(row["history_id"]) is int and 0 <= row["history_id"] < 73
                        and type(row["action_id"]) is str
                        and row["action_id"] in legal(all_histories()[row["history_id"]]), "typed_action_axes")
    optimal = {(r["history_id"], r["action_id"]): r for r in reference["optimal_actions"]}
    policy = {(r["history_id"], r["action_id"]): r for r in reference["policy_observation_actions"]}
    reader.need(len(optimal) == 182 and len(policy) == 36, "complete_reference_action_sets")
    rows = candidate["probability_rows"]
    reader.need(len(rows) == 109, "all_phase_and_observation_rows")
    seen = set()
    for row in rows:
        origin = row["origin"]
        reader.need(type(origin["history_id"]) is int and 0 <= origin["history_id"] < 73,
                    "typed_probability_history")
        key = (origin["kind"], origin["history_id"], origin.get("action_id"))
        reader.need(key not in seen and row["axis"] == [-1, 1], "unique_probability_row_axis")
        seen.add(key)
        lo, hi = reader.fraction(row["positive_lo"]), reader.fraction(row["positive_hi"])
        nominal, half = reader.fraction(row["nominal_positive"]), reader.fraction(row["half_width"])
        reader.need(0 <= lo <= hi <= 1 and nominal == (lo + hi) / 2
                    and half == (hi - lo) / 2, "midpoint_half_width_exact")
        if origin["kind"] == "phase":
            truth = reader.fraction(exact["H%03d" % origin["history_id"]]["positive"], 512)
        else:
            reader.need(origin["kind"] == "observation", "probability_origin_kind")
            target = optimal[(origin["history_id"], origin["action_id"])]
            truth = reader.fraction(target["probability_positive"], 512)
        reader.need(lo <= truth <= hi, "full_exact_probability_containment")
    actual = {}
    params = parameters()
    coefficient = (Fraction(9) + params["beta"] * Fraction(81, 2)) / (1 + params["rho"] - params["lambda"])
    for row in candidate["actions"]:
        key = (row["history_id"], row["action_id"])
        reader.need(key in optimal and key not in actual and row["completed"] is True, "complete_unique_action")
        actual[key] = row
        lo, hi = interval(row["bounds_units"], reader, P256)
        ref_lo, ref_hi = interval(optimal[key]["bounds_units"], reader, P512)
        reader.enclosure((lo, hi), (ref_lo, ref_hi), "optimal_action_enclosure")
        if key in policy:
            attainable = interval(policy[key]["bounds_units"], reader, P512)
            reader.lower_bound(lo, attainable, "all_36_observation_lowers_attainable")
        reader.need(reader.fraction(row["fee"]) == fee(row["action_id"]), "same_fee")
        reader.need(type(row["probability_row"]) is int and 0 <= row["probability_row"] < 109,
                    "typed_probability_index")
        probability = rows[row["probability_row"]]
        reader.need(probability["origin"]["history_id"] == row["history_id"], "row_history_binding")
        if row["action_id"].startswith("STOP_"):
            scores = [0, -P256 // 4] if row["action_id"] == "STOP_MINUS" else [-P256, 0]
            reader.need(probability["origin"]["kind"] == "phase" and row["children"] == []
                        and row["terminal_scores_units"] == scores
                        and row["child_bounds_units"] == [[x, x] for x in scores]
                        and row["selected_child_actions"] == [], "complete_STOP_axis")
        else:
            sensor, duration = action(row["action_id"])
            history = all_histories()[row["history_id"]]
            children = [all_histories().index(history + ((sensor, duration, y),)) for y in (-1, 1)]
            reader.need(probability["origin"]["kind"] == "observation"
                        and probability["origin"]["action_id"] == row["action_id"]
                        and row["children"] == children
                        and row["child_bounds_units"] == [candidate["bounds_units"][j] for j in children]
                        and row["selected_child_actions"] == [candidate["selected"][j] for j in children],
                        "complete_observation_children_and_policy")
        expected_error = coefficient * reader.fraction(probability["half_width"])
        reader.need(reader.fraction(row["tv_value_error"]) == expected_error, "TV_error_formula")
        units = -(-(expected_error.numerator * P256) // expected_error.denominator)
        reader.need(row["tv_error_units"] == units, "outward_error_units")
        raw = row["raw_inverse_units"]
        reader.need(row["raw_outer_units"] == [raw[0] - units, raw[1] + units], "unclipped_outer_saved")
        remaining = 2 - len(expected_histories[row["history_id"]])
        stage = -(32 + remaining) * (P256 // 32)
        reader.need(row["stage_box_units"] == [stage, 0]
                    and row["bounds_units"] == [max(stage, raw[0] - units), min(0, raw[1] + units)],
                    "raw_then_stage_intersection")
    reader.need(len(actual) == 182, "complete_original_action_catalog")
    for index, history in enumerate(all_histories()):
        choices = [(a, actual[(index, a)]["bounds_units"]) for a in legal(history)]
        chosen = max(range(len(choices)), key=lambda j: choices[j][1][0])
        reader.need(candidate["selected"][index] == choices[chosen][0], "fixed_lower_tie_order")
        expected = [choices[chosen][1][0], max(x[1][1] for x in choices)]
        reader.need(candidate["bounds_units"][index] == expected, "complete_catalog_bounds")
        lower, upper = interval(expected, reader, P256)
        policy_interval = interval(reference["selected_policy_bounds"][index], reader, P512)
        optimal_interval = interval(reference["optimal_bounds"][index], reader, P512)
        reader.lower_bound(lower, policy_interval, "complete_policy_lower")
        reader.upper_bound(upper, optimal_interval, "complete_catalog_upper")
    for sensor in (0, 2):
        for sign in (-1, 1):
            a = all_histories().index(((sensor, 1, sign),))
            b = all_histories().index(((sensor, 4, sign),))
            reader.need(reference["optimal_bounds"][a] == reference["optimal_bounds"][b],
                        "first_duration_continuation_invariant")
        short, long = optimal[(0, "OBS_%d_1" % sensor)], optimal[(0, "OBS_%d_4" % sensor)]
        reader.need(all(long["raw_rhs_units"][j] == short["raw_rhs_units"][j] - 3 * P512 // 256
                        for j in (0, 1)), "rhs_fee_difference_not_Q_difference")
    root = candidate["bounds_units"][0]
    reader.need(candidate["root_gap_units"] == root[1] - root[0], "root_gap_arithmetic")
    report = dict(status="PASS_NUMERIC_RELATIONS", checks=reader.checks,
                  candidate_sha256=hashlib.sha256(candidate_raw).hexdigest(),
                  reference_sha256=hashlib.sha256(reference_raw).hexdigest(),
                  all_observation_lower_relations=36, exact_states=91,
                  natural_calibration_error=None,
                  transport_and_actual_exit_attestation=False,
                  elapsed_ns=monotonic_ns() - reader.started_ns)
    reader.need(True, "final_reader_deadline")
    report["checks"] = reader.checks
    return report
