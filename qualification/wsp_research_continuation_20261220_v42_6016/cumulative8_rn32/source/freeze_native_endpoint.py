"""One RN32 quarantine candidate from the bound native absolute Q147 endpoint.

Failed inner-domain diagnostics do not select, project, clip, or replace x.
Only a nonfinite/overflow/conversion/storage failure prevents candidate checks.
"""
import copy
import gzip
import json
import struct
from fractions import Fraction as F
import load_shared_problem as common
import exact_f32_round as rounding

def non_q_fields(model):
    value = copy.deepcopy(model)
    for j in range(3):
        value["network"]["w2"][j] = [0] * 48
        value["network"]["b2"][j] = 0
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def freeze(np, compiled, endpoint_raw, count, budget, save, write_bytes, output):
    common.need(count.get("candidate_freeze_intents", 0) == 0
                and count.get("candidate_checkpoints_created", 0) == 0,
                "exactly one final native endpoint candidate attempt")
    common.need(type(endpoint_raw) is bytes and len(endpoint_raw) == 1176,
                "all147 original endpoint words")
    count["candidate_freeze_intents"] = 1
    save("RN32_INTENT.json", {
        "input_point": common.pin(endpoint_raw), "input_is_absolute_Q147": True,
        "selected_native_call_ordinal": 215, "reprojection_or_clipping": False,
        "other_point_selection": False, "maximum_new_candidate": 1,
        "original_native_planning_RESULT_unchanged": True})
    write_bytes(output / "ORIGINAL_NATIVE_ENDPOINT_Q147.f64le", endpoint_raw)
    details, storage_words, lifted_words = [], [], []
    completed = False
    failure = None
    try:
        for j, (word,) in enumerate(struct.iter_unpack("<Q", endpoint_raw)):
            budget("single_endpoint_RN32", j)
            original = F.from_float(rounding.word_float64(word))
            inner = compiled["inner_lower_exact"][j] <= original <= compiled["inner_upper_exact"][j]
            directed = common.frac(compiled["lower"][j]) <= original <= common.frac(compiled["upper"][j])
            common.add(count, "native_point_inner_coordinate_diagnostics")
            common.add(count, "RN32_coordinate_conversion_intents")
            out32 = rounding.round_f64_word_to_f32(word)
            common.add(count, "RN32_coordinate_conversions")
            common.need(rounding.verify_nearest_even(word, out32), "independent RN-even neighbour check")
            common.add(count, "RN32_neighbour_checks")
            out64 = rounding.lift_f32_word_to_f64(out32)
            common.add(count, "F32_exact_F64_lifts")
            value = F.from_float(rounding.word_float64(out64))
            error = abs(value - original)
            delta_pass = error <= compiled["delta_exact"][j]
            outer_pass = abs(value - compiled["parent_exact"][j]) <= compiled["halfside"]
            common.add(count, "saved_RN_delta_coordinate_diagnostics")
            common.add(count, "rounded_original_outer_box_coordinate_checks")
            storage_words.append(out32)
            lifted_words.append(out64)
            details.append({
                "coordinate": j, "input64_hex": "%016x" % word,
                "storage32_hex": "%08x" % out32, "lift64_hex": "%016x" % out64,
                "native_in_exact_inner_box": inner, "native_in_directed_F64_inner_box": directed,
                "actual_RN_error_exact": str(error), "saved_whole_inner_domain_error_bound_exact": str(compiled["delta_exact"][j]),
                "actual_RN_error_within_saved_bound": delta_pass,
                "rounded_in_original_outer_box": outer_pass,
            })
        completed = True
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error),
                   "candidate_created": False, "no_alternate_point_permitted": True}
        raise
    finally:
        save("RN32_COORDINATE_DETAILS.json.gz", {
            "complete": completed, "completed_coordinates": len(details), "rows": details,
            "failure": failure, "native_point_not_projected_or_replaced": True}, True)
    common.need(len(details) == len(storage_words) == len(lifted_words) == 147,
                "all coordinates completed once")
    raw32 = struct.pack("<147I", *storage_words)
    expected_lift = struct.pack("<147Q", *lifted_words)
    # Actual NumPy widening is checked against the independent integer result,
    # including signed zero and subnormal storage. FE_TONEAREST alone is not proof.
    actual_lift = np.frombuffer(raw32, dtype="<f4").astype("<f8")
    common.need(actual_lift.shape == (147,) and actual_lift.dtype.str == "<f8"
                and actual_lift.tobytes() == expected_lift, "all147 actual F32-to-F64 lift words")
    common.add(count, "actual_F32_to_F64_lift_word_checks", 147)
    write_bytes(output / "CANDIDATE_Q147.f32le", raw32)
    write_bytes(output / "CANDIDATE_Q147_EXACT_LIFT.f64le", expected_lift)
    candidate = copy.deepcopy(compiled["model"])
    for j in range(3):
        row = [rounding.word_float64(word) for word in lifted_words[49*j:49*(j+1)]]
        candidate["network"]["w2"][j] = row[:48]
        candidate["network"]["b2"][j] = row[48]
    common.need(non_q_fields(candidate) == non_q_fields(compiled["model"]),
                "all non-Q model fields unchanged, including original B49")
    encoded = (json.dumps(candidate, sort_keys=True, separators=(",", ":"),
                          allow_nan=False) + "\n").encode()
    compressed = gzip.compress(encoded, mtime=0)
    common.add(count, "candidate_checkpoint_write_intents")
    candidate_pin = write_bytes(output / "QUARANTINED_CANDIDATE_MODEL.json.gz", compressed)
    common.add(count, "candidate_checkpoints_created")
    # Read the actual retained file, not only the in-memory serialization.
    stored = (output / "QUARANTINED_CANDIDATE_MODEL.json.gz").read_bytes()
    common.need(stored == compressed, "complete actual candidate readback")
    loaded = json.loads(gzip.decompress(stored))
    common.need(non_q_fields(loaded) == non_q_fields(compiled["model"]),
                "all non-Q stored fields unchanged")
    theta = common.head(np, loaded)
    expected_head = expected_lift + compiled["theta0"][147:].tobytes()
    common.need(theta.tobytes() == expected_head,
                "all196 actual stored/reloaded head words; fixed B49 is not requantized")
    common.add(count, "stored_reloaded_head_word_checks", 196)
    domain = {
        "native_exact_inner_box_passed": all(row["native_in_exact_inner_box"] for row in details),
        "native_directed_inner_box_passed": all(row["native_in_directed_F64_inner_box"] for row in details),
        "rounded_error_within_saved_delta_passed": all(row["actual_RN_error_within_saved_bound"] for row in details),
        "rounded_original_outer_box_passed": all(row["rounded_in_original_outer_box"] for row in details),
        "native_exact_inner_failed_coordinates": [row["coordinate"] for row in details if not row["native_in_exact_inner_box"]],
        "native_directed_inner_failed_coordinates": [row["coordinate"] for row in details if not row["native_in_directed_F64_inner_box"]],
        "rounded_delta_failed_coordinates": [row["coordinate"] for row in details if not row["actual_RN_error_within_saved_bound"]],
        "rounded_outer_box_failed_coordinates": [row["coordinate"] for row in details if not row["rounded_in_original_outer_box"]],
        "original_halfside_exact": str(compiled["halfside"]),
        "inner_or_delta_failure_does_not_select_another_point": True,
        "F32_RN_even_proved_coordinatewise": True,
        "all_non_Q_fields_unchanged": True,
        "original_B49_bytes_unchanged_without_F32_assumption": True,
        "outer_box_is_reported_separately_from_original46686": True,
    }
    save("PARAMETER_DOMAIN_DIAGNOSTICS.json", domain)
    save("CANDIDATE_BINDING.json", {
        "candidate": candidate_pin, "source_endpoint": common.pin(endpoint_raw),
        "selected_native_call_ordinal": 215, "absolute_point_rounding": True,
        "all_non_Q_fields_unchanged": True, "stored_reloaded_head_word_checks": 196,
        "actual_F32_to_F64_lift_word_checks": 147, "full_model_candidates": 1,
        "quarantined_pending_new_exact_checks": True,
        "original_native_planning_RESULT_modified": False,
        "actual_Actor_NDU_OOS_or_deployment_qualified": False})
    return theta, candidate_pin, domain
