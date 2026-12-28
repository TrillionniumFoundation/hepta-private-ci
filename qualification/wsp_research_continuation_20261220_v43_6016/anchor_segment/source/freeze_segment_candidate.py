"""Store exactly one preselected rational segment point, then keep all failures.
Endpoint words are inherited verbatim; interior exact zero is +0 and nonzero
underflow keeps its sign. There is no adaptive retry or alternate t.
"""
import copy
import gzip
import json
import struct
from fractions import Fraction as F
import exact_f32_round as lifted
import rational_f32 as rn
import load_shared_problem as common

def non_q_fields(model):
    value = copy.deepcopy(model)
    for j in range(3):
        value["network"]["w2"][j] = [0] * 48
        value["network"]["b2"][j] = 0
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def freeze(np, compiled, plan, count, budget, save, write, output):
    need = common.need
    need(count.get("candidate_freeze_intents", 0) == 0 and count.get("candidate_checkpoints_created", 0) == 0,
         "one stored segment checkpoint, even if original posterior later fails")
    common.add(count, "candidate_freeze_intents")
    t, point = plan["t"], plan["point"]
    endpoint = "u" if t == 1 else ("v" if t == 0 else None)
    need(len(point) == 147 and 0 <= t <= 1, "unique selected rational point")
    save("RATIONAL_RN32_INTENT.json", {"selected_t_exact": str(t), "maximum_new_checkpoint_files": 1,
         "endpoint_words_preserved": endpoint, "interior_exact_zero_sign": "+0",
         "nonzero_underflow_sign_preserved": True, "intermediate_F64_conversion": False,
         "alternative_t_or_sweep_allowed": False})
    details, storage, expected_lifts = [], [], []
    complete, failure = False, None
    try:
        for j, value in enumerate(point):
            budget("single_selected_point_rational_RN32", j)
            need(type(value) is F, "exact rational coordinate")
            if endpoint is not None:
                word = plan[endpoint + "_words"][j]
                need(rn.f32_value(word) == value, "exact endpoint coordinate identity")
                zero_sign = word >> 31 if value == 0 else 0
                common.add(count, "endpoint_storage_words_preserved")
            else:
                zero_sign = 0
                common.add(count, "rational_RN32_coordinate_conversion_intents")
                word = rn.round_rational_to_f32(value, zero_sign=zero_sign)
                common.add(count, "rational_RN32_coordinate_conversions")
            need(rn.verify_rational_nearest_even(value, word, zero_sign=zero_sign),
                 "independent exact neighbour and tie proof")
            common.add(count, "rational_RN32_neighbour_checks")
            f64 = lifted.lift_f32_word_to_f64(word)
            common.add(count, "F32_exact_F64_lifts")
            q = rn.f32_value(word)
            # This comparison is an original box gate, not a modified t rule.
            outer = abs(q - compiled["parent_exact"][j]) <= compiled["halfside"]
            error = abs(q - value)
            common.add(count, "rounded_original_outer_box_coordinate_checks")
            common.add(count, "actual_rational_rounding_error_coordinates")
            storage.append(word)
            expected_lifts.append(f64)
            details.append({"coordinate": j, "exact_input": str(value), "storage32_hex": "%08x" % word,
                            "lift64_hex": "%016x" % f64, "endpoint_preserved": endpoint,
                            "exact_zero_sign_argument": zero_sign, "actual_error_exact": str(error),
                            "rounded_in_original_outer_box": outer})
        complete = True
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error),
                   "candidate_created": False, "no_alternate_point_permitted": True}
        raise
    finally:
        save("RATIONAL_RN32_COORDINATE_DETAILS.json.gz", {"complete": complete,
             "completed_coordinates": len(details), "rows": details, "failure": failure}, True)
    need(len(storage) == len(expected_lifts) == len(details) == 147, "all147 stored coordinates")
    raw32 = struct.pack("<147I", *storage)
    raw64 = struct.pack("<147Q", *expected_lifts)
    widened = np.frombuffer(raw32, dtype="<f4").astype("<f8")
    need(widened.shape == (147,) and widened.dtype.str == "<f8" and widened.tobytes() == raw64,
         "all147 actual F32-to-F64 words including signed zero and subnormals")
    common.add(count, "actual_F32_to_F64_lift_word_checks", 147)
    write(output / "CANDIDATE_Q147.f32le", raw32)
    write(output / "CANDIDATE_Q147_EXACT_LIFT.f64le", raw64)
    candidate = copy.deepcopy(compiled["model"])
    for block in range(3):
        values = [lifted.word_float64(word) for word in expected_lifts[49 * block:49 * (block + 1)]]
        candidate["network"]["w2"][block] = values[:48]
        candidate["network"]["b2"][block] = values[48]
    need(non_q_fields(candidate) == non_q_fields(compiled["model"]), "all non-Q fields unchanged")
    encoded = (json.dumps(candidate, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
    compressed = gzip.compress(encoded, mtime=0)
    common.add(count, "candidate_checkpoint_write_intents")
    model_pin = write(output / "QUARANTINED_CANDIDATE_MODEL.json.gz", compressed)
    common.add(count, "candidate_checkpoints_created")
    retained = (output / "QUARANTINED_CANDIDATE_MODEL.json.gz").read_bytes()
    need(retained == compressed, "full stored candidate byte readback")
    restored = json.loads(gzip.decompress(retained))
    need(non_q_fields(restored) == non_q_fields(compiled["model"]), "all stored non-Q fields unchanged")
    theta = common.head(np, restored)
    need(theta.tobytes() == raw64 + compiled["theta0"][147:].tobytes(),
         "all196 stored head words; no B49 requantization")
    common.add(count, "stored_reloaded_head_word_checks", 196)
    same_u, same_v = raw32 == plan["u_raw"], raw32 == plan["v_raw"]
    objective = sum(((rn.f32_value(word) - common.frac(q0)) ** 2
                     for word, q0 in zip(storage, compiled["q0"])), F(0))
    common.add(count, "stored_candidate_L2_objective_summands", 147)
    domain = {"rounded_original_outer_box_passed": all(r["rounded_in_original_outer_box"] for r in details),
              "rounded_outer_failed_coordinates": [r["coordinate"] for r in details if not r["rounded_in_original_outer_box"]],
              "original_halfside_exact": str(compiled["halfside"]),
              "all_non_Q_fields_unchanged": True, "original_B49_bytes_unchanged_without_F32_assumption": True,
              "direct_rational_RN32_or_endpoint_identity_verified": True,
              "same_stored_Q147_as_anchor_u": same_u, "same_stored_Q147_as_rejected_v": same_v,
              "reuse_of_anchor_is_not_new_model_quality_gain": same_u,
              "stored_squared_L2_distance_from_R3_q0_exact": str(objective),
              "tightened_inner_membership_or_Slater_claimed": False,
              "original46686_and_R4_still_require_independent_final_check": True}
    save("PARAMETER_DOMAIN_DIAGNOSTICS.json", domain)
    save("CANDIDATE_BINDING.json", {"candidate": model_pin, "selected_t_exact": str(t),
         "original_u_words": common.pin(plan["u_raw"]), "original_v_words": common.pin(plan["v_raw"]),
         "stored_Q147_words": common.pin(raw32), "actual_F32_to_F64_lift_word_checks": 147,
         "stored_reloaded_head_word_checks": 196, "full_checkpoint_files_created": 1,
         "novel_parameter_vector": not same_u and not same_v,
         "same_stored_Q147_as_anchor_u": same_u, "same_stored_Q147_as_rejected_v": same_v,
         "all_non_Q_fields_unchanged": True, "quarantined_pending_original_exact_gate": True,
         "actual_Actor_NDU_OOS_or_deployment_qualified": False})
    return theta, model_pin, domain
