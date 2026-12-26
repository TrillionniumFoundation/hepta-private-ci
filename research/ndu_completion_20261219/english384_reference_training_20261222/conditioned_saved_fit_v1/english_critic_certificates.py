"""Finite fit/quantization/selection certificates; no policy or teacher mutation."""
from english_pair_math import Q24, Q32, need, quantize, r
from english_critic_conditioned import rat_add, rat_sub, rat_le, rat_json, finite


def quantization_certificate(W, B, model):
    need(len(W) == 800 and all(len(row) == 4 for row in W) and len(B) == 4,
         "fixed critic coefficient shape")
    need(model["utility_scale"] == 64 and model["normalized_value_clip_q24"] == [-Q24 // 16, Q24 // 16],
         "unchanged Q24 readout scale and clip")
    result = []
    for action in range(4):
        actual = list(model["heads_q24"][action][0]) + list(model["heads_q24"][action][1])
        actual += list(model["control"][action]["weights_q24"])
        need(len(actual) == 800 and all(type(x) is int for x in actual),
             "complete unchanged typed Q24 coefficients")
        need(all(sum(map(abs, side)) <= 3 * Q24 for side in model["heads_q24"][action])
             and sum(map(abs, actual[768:])) <= Q24 // 2,
             "unchanged bounded head/control domain")
        error = (0, 1)
        for index, code in enumerate(actual):
            value = finite(W[index][action])
            need(code == quantize(value, 24), "original exact RNE quantizer")
            n, d = value.as_integer_ratio()
            difference = r(abs(code * d - n * Q24), Q24 * d)
            need(rat_le(difference, r(1, 2 * Q24)), "per-coordinate RNE bound")
            error = rat_add(error, difference)
        code = model["control"][action]["bias_q24"]
        value = finite(B[action])
        need(type(code) is int and code == quantize(value, 24), "original bias RNE")
        n, d = value.as_integer_ratio()
        error = rat_add(error, r(abs(code * d - n * Q24), Q24 * d))
        # Two one-row head dot roundings and one whole control dot rounding.
        # Query/key are zero; value=local and one-row attention introduce no new error.
        normalized = rat_add(error, r(3, 2 * Q24))
        need(rat_le(normalized, r(402, Q24)), "universal full800+bias+three-RNE bound")
        utility = r(normalized[0] * 64, normalized[1])
        result.append({"action": action, "coefficient_l1_error": rat_json(error),
            "head_and_control_rounding": rat_json(r(3, 2 * Q24)),
            "normalized_score_error_upper": rat_json(normalized),
            "utility_score_error_upper": rat_json(utility),
            "normalized_clip": [[-1, 16], [1, 16]],
            "domain": "each full384 feature and all32 original controls in [-1,1]",
            "claim": "same coefficient function, clipped at +/-1/16, then multiplied by64"})
    return {"schema": "hepta.english384.critic-quantization-certificate.v1",
        "actions": result, "universal_utility_error_upper": rat_json(r(25728, Q24)),
        "new_clip_or_tie_rule": False, "teacher_or_generalization_error_proved": False}


def teacher_rounding_certificate(targets):
    """Only the saved finite rational -> original F64 q/64 conversion error."""
    worst, counts = (0, 1), 0
    for row in targets:
        need(len(row) == 4, "four original target slots")
        for value in row:
            if value is None:
                continue
            n, d = value
            need(type(n) is int and type(d) is int and d > 0, "original rational teacher")
            y = (n / d) / 64
            yn, yd = finite(y).as_integer_ratio()
            error = r(abs(yn * 64 * d - n * yd), yd * d)
            if not rat_le(error, worst):
                worst = error
            counts += 1
    need(counts == 896, "original finite legal teacher table")
    return {"legal_values": counts, "utility_conversion_error_upper": rat_json(worst),
            "scope": "only supplied saved fit table; no unseen-state or calibration bound"}


def selected_gap(scores_q32, allowed, selected):
    need(len(scores_q32) == len(allowed) == 4
         and all(type(x) is int for x in scores_q32)
         and all(type(x) is bool for x in allowed) and any(allowed)
         and type(selected) is int and 0 <= selected < 4 and allowed[selected],
         "same legal four-action selection")
    maximum = max(score for score, active in zip(scores_q32, allowed) if active)
    return r(maximum - scores_q32[selected], Q32)


def local_regret_upper(teacher_utility_error, quantization_utility_error, alpha_selected):
    need(all(type(n) is int and type(d) is int and n >= 0 and d > 0
             for n, d in (teacher_utility_error, quantization_utility_error, alpha_selected)),
         "nonnegative errors already in utility units")
    error = rat_add(teacher_utility_error, quantization_utility_error)
    return rat_add(r(2 * error[0], error[1]), alpha_selected)
