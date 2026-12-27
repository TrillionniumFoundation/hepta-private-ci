"""A posteriori C0 certificates from original LINEARIZE and scalar return words."""
from hashlib import sha256
from proof_math import (F, obj, tup, fword, big_word, fraction, moments, residual,
                        interval_abs, up, budget)

FIELDS = ("mean_increment", "mean_utility", "covariance", "cross_moment", "z",
          "normalized_weight_minus", "normalized_weight_plus", "maximum_weight",
          "scaled_total_weight", "normalization_residual", "condition_estimate",
          "increment_eigenvalue_lower_estimate", "maximum_relative_residual")


def certify(row, arm, saved, fee_word, net_word, law_row, check):
    budget()
    marker = {"arm": arm, "path": row["path"], "action": row["action"], "row": row["row"]}
    original = row["original_steps"][arm]
    primal = {pair["tuple"][0]: pair["tuple"][1] for pair in tup(saved["native_primal"])}
    request = obj(original["native_request"]["original"])
    returned = obj(original["native_return"]["original"])
    rb, sb = bytes.fromhex(request["raw_hex"]), bytes.fromhex(returned["raw_hex"])
    req, ret = rb.decode("ascii").rstrip("\n").split("\t"), sb.decode("ascii").rstrip("\n").split("\t")
    check(rb.endswith(b"\n") and sha256(rb[:-1]).hexdigest() == request["request_sha256"], "request_original", marker)
    check(sb.endswith(b"\n") and sha256(sb).hexdigest() == returned["return_sha256"], "return_original", marker)
    check(len(req) == 9 and req[0] == "LINEARIZE" and len(ret) == 22
          and ret[:3] == ["OK", req[1], "LINEARIZE"] and ret[-1] == "DENY_ALL", "wire_ABI", marker)
    check(req[2] == saved["conditioning_digest"] == original["conditioning_digest"]
          and ret[3] == request["request_sha256"] == primal["request_digest"], "conditioning_and_request", marker)
    check(ret[4:8] == [str(primal["handle"]), primal["law_digest"], primal["estimate_digest"], primal["receipt_digest"]], "native_header_bindings", marker)
    check(primal["convention"] == "Increment" and primal["duration_micros"] == 1000000
          and primal["authority"] == "DENY_ALL", "native_clock_and_authority", marker)
    check(req[3:] == tup(primal["input_words"]), "same_six_native_inputs", marker)
    for name, word in zip(FIELDS, ret[8:21]):
        check(big_word(word) == fword(primal[name]), "native_field_" + name, marker)
    native = {k: fword(primal[k]) for k in FIELDS}
    q, p, xm, xp, ym, yp = map(big_word, req[3:])
    mass = q + p
    probability, x, y = (q / mass, p / mass), (xm, xp), (ym, yp)
    exact = moments(probability, x, y)
    rho, kappa, amplitude = map(fword, tup(saved["coefficients"]))
    check((rho, kappa, amplitude) == tuple(map(fword, tup(row["common_original_words"]["coefficients"]))), "common_coefficients", marker)
    check((q, p) == (fword(saved["complement"]), fword(saved["probability_plus"]))
          and x == tuple(map(fword, tup(saved["increments"]))), "same_saved_law", marker)
    check(q > 0 and p > 0 and xm != xp and rho >= F(1, 20) and kappa >= 0
          and 0 <= amplitude <= F(1, 4), "scalar_domain", marker)
    check(exact["covariance"] == fraction(law_row["exact_covariance"])
          and probability == (fraction(law_row["exact_normalized_minus"]), fraction(law_row["exact_normalized_plus"])), "prior_exact_law", marker)
    prior = law_row["original_native_steps"][arm]
    check(prior["original_request_line_hex"] == request["raw_hex"]
          and prior["original_return_line_hex"] == returned["raw_hex"], "same_prior_wire_originals", marker)
    check(exact["cross_moment"] == fraction(prior["exact_raw_law_cross_moment_for_retained_children"])
          and exact["z"] == fraction(prior["exact_raw_law_z_for_retained_children"]), "prior_exact_moments", marker)
    weights = native["normalized_weight_minus"], native["normalized_weight_plus"]
    weight_sum = sum(weights)
    check(min(weights) > 0 and weights == tuple(map(fword, tup(saved["weights"]))), "positive_same_returned_weights", marker)
    renormalized = tuple(w / weight_sum for w in weights)
    normalized_moments = moments(renormalized, x, y)
    tv = sum(abs(a - b) for a, b in zip(probability, renormalized)) / 2
    tv2 = sum(abs(probability[i] * probability[j] - renormalized[i] * renormalized[j]) for i in range(2) for j in range(2)) / 2
    dx, dy = abs(xp - xm), abs(yp - ym)
    check(tv2 <= 2 * tv - tv**2, "product_TV_bound", marker)
    check(abs(exact["mean_utility"] - normalized_moments["mean_utility"]) <= dy * tv
          and abs(exact["covariance"] - normalized_moments["covariance"]) <= dx**2 * tv2 / 2
          and abs(exact["cross_moment"] - normalized_moments["cross_moment"]) <= dx * dy * tv2, "pair_moment_bounds", marker)
    check(exact["z"] == normalized_moments["z"] == (yp - ym) / (xp - xm), "binary_probability_cancellation", marker)
    field_errors = {k: native[k] - exact[k] for k in exact}
    c, ch = exact["covariance"], native["covariance"]
    check(min(c, ch) >= F(1, 2), "covariance_lower_bound", marker)
    ratio_residual = native["z"] - native["cross_moment"] / ch
    ratio_bound = (abs(field_errors["cross_moment"]) / c
                   + abs(native["cross_moment"]) * abs(ch - c) / (c * ch)
                   + abs(ratio_residual))
    check(abs(field_errors["z"]) <= ratio_bound, "ratio_split", marker)
    root_value, reported = fword(saved["value"]), fword(saved["residual"])
    check(fword(saved["mean"]) == native["mean_utility"] and fword(saved["z"]) == native["z"], "root_consumed_fields", marker)
    rn, pn = residual(root_value, native["mean_utility"], native["z"], rho, kappa, amplitude)
    re, pe = residual(root_value, exact["mean_utility"], exact["z"], rho, kappa, amplitude)
    modulus = 1 + rho
    solve = up(interval_abs(rn) / modulus)
    field = up((abs(field_errors["mean_utility"]) + amplitude * min(F(1), abs(field_errors["z"]))) / modulus)
    ratio_field = up((abs(field_errors["mean_utility"]) + amplitude * min(F(1), ratio_bound)) / modulus)
    fee, net = fword(fee_word), fword(net_word)
    subtraction = abs(net - (root_value - fee))
    direct = up(interval_abs(re) / modulus + subtraction)
    split = up(solve + field + subtraction)
    global_margin = min(probability) * dx - amplitude
    m2_margin = min(probability) * dx**2 - 2 * amplitude * F(27, 20)
    check(global_margin > 0 and m2_margin > 0, "global_child_monotonicity", marker)
    check(m2_margin == fraction(law_row["M2_margin"]), "same_common_box_M2", marker)
    check(0 <= root_value <= 1 and all(F(-7, 20) <= a <= 1 for a in y), "saved_root_child_box", marker)
    inputs = {**marker, "native_request": original["native_request"], "native_return": original["native_return"],
              "scalar_callback": original["scalar_callback"], "complete_result_capture": row["complete_result_capture"],
              "scalar_fields": {k: saved[k] for k in ("value", "mean", "z", "residual", "coefficients", "probability_plus", "complement", "increments", "weights", "conditioning_digest")},
              "current_fee": fee_word, "returned_net": net_word}
    result = {**marker, "original_scalar_capture": original["scalar_callback"],
              "raw_mass": mass, "exact_probabilities": probability, "returned_weight_words_as_reals": weights,
              "returned_weight_differences": tuple(a - b for a, b in zip(weights, probability)),
              "returned_weight_sum_minus_one": weight_sum - 1,
              "native_reported_normalization_residual": native["normalization_residual"],
              "renormalized_returned_weights": renormalized, "TV_after_explicit_renormalization": tv, "product_TV": tv2,
              "exact_raw_law_moments": exact, "renormalized_word_law_moments": normalized_moments,
              "native_returned_fields": native, "native_minus_exact_fields": field_errors,
              "native_z_minus_returned_cross_over_covariance": ratio_residual,
              "ratio_split_upper": up(ratio_bound), "covariance_lower_bound_used": F(1, 2),
              "rho": rho, "kappa": kappa, "A": amplitude, "root_value_before_fee": root_value,
              "saved_reported_residual_word": reported, "real_residual_interval_given_native_fields": rn,
              "real_residual_interval_given_exact_raw_law": re,
              "reported_word_minus_real_residual_interval": (reported - rn[1], reported - rn[0]),
              "native_field_tanh_squared_interval": pn, "exact_raw_law_tanh_squared_interval": pe,
              "solver_and_RHS_real_equation_defect_bound": solve, "native_field_root_effect_bound": field,
              "matrix_split_field_root_effect_bound": ratio_field, "outside_fee_subtraction_error_exact": subtraction,
              "total_local_bound_direct": direct, "total_local_bound_split": split, "total_local_bound_used": min(direct, split),
              "all_real_child_monotonic_margin": global_margin, "whole_box_M2_margin": m2_margin,
              "child_lipschitz": 1 / modulus, "not_a_complete_IEEE_or_neural_map_error_certificate": True}
    return result, inputs, (xm, xp, ym, yp)
