"""Ideal-real ACT outer bounds; actual backend qualification stays false."""
from rational_words import Q, need, bounded, pair, bump

def final_difference(base, bias, a, b, c):
    need(len(base) == 512 and len(bias) == 2 and len(a) == 64 and len(b) == 2, "ACT2_DIMENSION")
    coeff = []
    for j in range(256):
        v = Q(base[j] - base[256 + j], 1 << 149)
        if j < 64:
            v += Q((b[0] - b[1]) * a[j], 1 << 298)
        coeff.append(bounded(v))
        bump(c, "final_ACT_coefficients_completed")
    return coeff, bounded(Q(bias[0] - bias[1], 1 << 149))

def gelu_outer(lo, hi):
    # These envelopes are valid without monotonicity of exact erf GELU.
    need(lo <= hi, "REVERSED_PREACTIVATION")
    return max(min(lo, Q(0)), max(lo, Q(0)) - Q(1, 2)), max(hi, Q(0))

def summary_diameter(weight, coeff, c):
    need(len(weight) == 256 * 772 and len(coeff) == 256, "ACT0_DIMENSION")
    widths = (Q(6, 7), Q(1), Q(1))
    total = Q(0)
    for j in range(256):
        change = sum((abs(Q(weight[j * 772 + 768 + k], 1 << 149)) * widths[k] for k in range(3)), Q(0))
        total += Q(5, 4) * abs(coeff[j]) * change
        bump(c, "ACT_summary_diameter_neurons_completed")
    return bounded(total)

def row_box(index, pooled, weight, bias0, coeff, final_bias, temperature,
            log5, captured_logits, diameter, c, checkpoint):
    need(type(index) is int and 0 <= index < 72 and len(pooled) == 772, "ROW_INPUT")
    need(len(weight) == 256 * 772 and len(bias0) == 256 and len(captured_logits) == 2, "ROW_SHAPES")
    bump(c, "ACT_rows_attempted")
    lows, highs = (Q(1, 7), Q(0), Q(0)), (Q(1), Q(1), Q(1))
    dlo, dhi = final_bias, final_bias
    for j in range(256):
        checkpoint()
        start, fixed_integer = j * 772, 0
        for k in range(768):
            fixed_integer += weight[start + k] * pooled[k]
            bump(c, "pooled_integer_products_completed")
        fixed = Q(fixed_integer, 1 << 298) + Q(bias0[j], 1 << 149)
        fixed += Q(7 * weight[start + 771], 255 * (1 << 149))
        lo, hi = fixed, fixed
        for k in range(3):
            v = Q(weight[start + 768 + k], 1 << 149)
            lo += v * (lows[k] if v >= 0 else highs[k])
            hi += v * (highs[k] if v >= 0 else lows[k])
        gl, gh = gelu_outer(bounded(lo), bounded(hi))
        v = coeff[j]
        dlo += v * (gl if v >= 0 else gh)
        dhi += v * (gh if v >= 0 else gl)
        bump(c, "ACT_box_neurons_completed")
    dlo, dhi = bounded(dlo), bounded(dhi)
    need(dlo <= dhi, "ACT_INTERVAL")
    tlo, thi = (bounded(temperature * x) for x in log5)
    ood_upper = bounded(10 * temperature)
    captured = Q(captured_logits[0] - captured_logits[1], 1 << 149)
    excluded = dhi < tlo or dlo > ood_upper
    result = {"index": index,
              "source_role": "PRICE32_TRAIN" if index < 32 else "ACT40_RETENTION",
              "ideal_D_lower": pair(dlo), "ideal_D_upper": pair(dhi),
              "ideal_ACT_lower_threshold_interval": [pair(tlo), pair(thi)],
              "ideal_ACT_upper_threshold": pair(ood_upper),
              "ideal_real_outer_box_excludes_ACT": excluded,
              "exclusion_reason": "BELOW_IDEAL_ACT" if dhi < tlo else
                                  "ABOVE_IDEAL_OOD_LIMIT" if dlo > ood_upper else "NOT_RULED_OUT",
              "captured_F32_D_as_exact_dyadic": pair(captured),
              "captured_D_inside_ideal_box_is_diagnostic_only": dlo <= captured <= dhi,
              "ideal_same_row_summary_change_bound": pair(diameter),
              "baseline_plus_uniform_error_room_below_ideal_threshold": pair(tlo - captured - diameter),
              "actual_F32_uniform_error_bound": None,
              "actual_F64_consumer_threshold_error_bound": None,
              "actual_ACT_excluded": None, "actual_domain_admitted": False,
              "classifier_reachability_proven": False}
    bump(c, "ACT_rows_completed")
    return result

def captured_change_row(index, captured_logits, temperature, log5, diameter, c):
    need(type(index) is int and 0 <= index < 72 and len(captured_logits) == 2, "CAPTURED_ROW")
    bump(c, "ACT_captured_rows_attempted")
    d = Q(captured_logits[0] - captured_logits[1], 1 << 149)
    lo, hi = (bounded(temperature * x) for x in log5)
    low_room = bounded(lo - d - diameter)
    high_room = bounded(d - diameter - 10 * temperature)
    result = {"index": index,
              "source_role": "PRICE32_TRAIN" if index < 32 else "ACT40_RETENTION",
              "captured_F32_D_as_exact_dyadic": pair(d),
              "ideal_same_row_summary_change_bound": pair(diameter),
              "ideal_ACT_lower_threshold_interval": [pair(lo), pair(hi)],
              "conditional_below_ACT_total_error_room": pair(low_room),
              "conditional_above_OOD_total_error_room": pair(high_room),
              "below_error_room_positive": low_room > 0,
              "above_error_room_positive": high_room > 0,
              "required_condition": "A proved uniform sum of baseline error, candidate error and threshold error must be nonnegative and strictly below a reported positive room.",
              "baseline_ideal_D_known": False, "actual_uniform_error_bound": None,
              "ideal_real_ACT_exclusion_established": False,
              "actual_ACT_excluded": None, "actual_domain_admitted": False}
    bump(c, "ACT_captured_rows_completed")
    return result
