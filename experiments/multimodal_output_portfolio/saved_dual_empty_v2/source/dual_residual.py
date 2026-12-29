"""Fixed four-case algebra over saved gradients and parent real enclosures."""
from enclosure.arithmetic import Interval, MAX_INTEGER_BITS, PRECISION, SCALE


def integer(text):
    if type(text) is not str or len(text) > 1250:
        raise ValueError("bounded canonical integer string required")
    value = int(text)
    if str(value) != text or abs(value).bit_length() > MAX_INTEGER_BITS:
        raise ValueError("noncanonical or oversized integer")
    return value


def wire_interval(value, work):
    if (type(value) is not dict or set(value) != {
            "lower_integer", "upper_integer", "denominator_power_of_two"}
            or type(value["denominator_power_of_two"]) is not int
            or value["denominator_power_of_two"] != PRECISION):
        raise ValueError("exact parent P160 interval wire required")
    return Interval(integer(value["lower_integer"]), integer(value["upper_integer"]), work)


def dyadic(value, work):
    if type(value) not in (int, float):
        raise ValueError("saved finite numeric word required")
    numerator, denominator = value.as_integer_ratio()
    work.hit("saved_dyadic", numerator, denominator)
    power = denominator.bit_length()-1
    if denominator != 1 << power or power > 1074:
        raise ValueError("binary64 or integer dyadic required")
    return numerator, power


def dyadic_wire(value):
    numerator, power = value
    return {"numerator": str(numerator), "denominator_power_of_two": power}


def exact_grid(value, work):
    numerator, power = dyadic(value, work)
    if power <= PRECISION:
        units = numerator << (PRECISION-power)
    else:
        units, remainder = divmod(numerator, 1 << (power-PRECISION))
        if remainder:
            raise ValueError("original q is not exact on parent P160 grid")
    work.hit("exact_control_grid", units)
    return units


def difference(left, right, work):
    power = max(left[1], right[1])
    numerator = ((left[0] << (power-left[1]))
                 - (right[0] << (power-right[1])))
    work.hit("exact_dyadic_difference", numerator, 1 << power)
    return numerator, power


def matrix(value, name):
    if type(value) is not list or len(value) != 5:
        raise ValueError(name + " must have five rows")
    if any(type(row) is not list or len(row) != 4 for row in value):
        raise ValueError(name + " must have four coordinates per row")
    return value


def select_lambdas(q_rows, saved_rows, selection, work):
    """Fixed geometry-only rule; saved F64 gradients select, true intervals certify."""
    lambdas, empty = [], []
    selection["empty_late_rows"] = empty
    root = {"positive_q_coordinates": [i for i in range(4) if q_rows[0][i] > 0],
            "mean_exact": None, "target_nonnegative_P160": None,
            "base_sum_P160": None, "positive_deficit_P160": None,
            "quotient_units": "0", "remainder_units": 0,
            "remainder_row_order": [], "increments_P160": ["0"]*4,
            "applied": False, "reason": None, "complete": False,
            "rounding": "exact floor to P160, then nonnegative clip"}
    selection["root_completion"] = root
    for j in range(4):
        active = [i for i in range(4) if q_rows[j+1][i] > 0]
        record = {"late_row": j, "positive_q_coordinates": active,
                  "mean_exact": None, "maximum_exact": None,
                  "empty_rule": "nonnegative floor of exact saved-row maximum",
                  "rounding": "exact floor to P160, then nonnegative clip"}
        selection["lambda_rows"].append(record)
        if active:
            power = max(saved_rows[j+1][i][1] for i in active)
            numerator = sum(saved_rows[j+1][i][0]
                            << (power-saved_rows[j+1][i][1]) for i in active)
            denominator = (1 << power)*len(active)
            scaled = numerator*SCALE
            work.hit("lambda_mean_floor", numerator, denominator, scaled)
            units = max(0, scaled//denominator)
            record["mean_exact"] = {"numerator": str(numerator),
                                     "denominator_power_of_two": power,
                                     "additional_divisor": len(active)}
        else:
            empty.append(j)
            power = max(v[1] for v in saved_rows[j+1])
            aligned = [v[0] << (power-v[1]) for v in saved_rows[j+1]]
            numerator = max(aligned)
            first_maximum = aligned.index(numerator)
            scaled = numerator*SCALE
            denominator = 1 << power
            work.hit("lambda_empty_max_floor", *aligned, numerator, scaled, denominator)
            units = max(0, scaled//denominator)
            record["maximum_exact"] = {"numerator": str(numerator),
                                        "denominator_power_of_two": power,
                                        "first_maximum_coordinate": first_maximum}
        lambdas.append(units)
        record["base_nonnegative_lambda_P160"] = str(units)
    base_sum = sum(lambdas)
    root["base_sum_P160"] = str(base_sum)
    active_root = root["positive_q_coordinates"]
    increments = [0]*4
    if active_root:
        power = max(saved_rows[0][i][1] for i in active_root)
        numerator = sum(saved_rows[0][i][0] << (power-saved_rows[0][i][1]) for i in active_root)
        denominator = (1 << power)*len(active_root)
        scaled = numerator*SCALE
        work.hit("lambda_root_mean_floor", numerator, denominator, scaled)
        target = max(0, scaled//denominator)
        deficit = max(0, target-base_sum)
        root.update(mean_exact={"numerator": str(numerator),
                                "denominator_power_of_two": power,
                                "additional_divisor": len(active_root)},
                    target_nonnegative_P160=str(target), positive_deficit_P160=str(deficit))
        if empty and deficit > 0:
            quotient, remainder = divmod(deficit, len(empty))
            work.hit("lambda_empty_deficit_divmod", deficit, len(empty), quotient, remainder)
            for rank, j in enumerate(empty):
                increments[j] = quotient + int(rank < remainder)
                lambdas[j] += increments[j]
                work.hit("lambda_empty_increment", j, increments[j], lambdas[j])
            root.update(quotient_units=str(quotient), remainder_units=remainder,
                        remainder_row_order=list(empty), applied=True,
                        reason="positive integer deficit allocated only to empty rows")
        elif not empty:
            root["reason"] = "no empty row; no allocation or division"
        else:
            root["reason"] = "root target does not exceed base multiplier sum"
    else:
        deficit = 0
        work.hit("lambda_root_empty")
        root["positive_deficit_P160"] = "0"
        root["reason"] = "no positive root coordinate; no mean or allocation"
    root["increments_P160"] = [str(v) for v in increments]
    final_sum = sum(lambdas)
    expected_sum = base_sum + (deficit if root["applied"] else 0)
    work.hit("lambda_completion_exact_join", base_sum, final_sum, expected_sum, *increments)
    if (min(lambdas) < 0 or final_sum != expected_sum
            or sum(increments) != final_sum-base_sum
            or any(increments[j] != 0 for j in range(4) if j not in empty)):
        raise ValueError("fixed nonnegative empty-row allocation identity")
    for record, units in zip(selection["lambda_rows"], lambdas):
        record["nonnegative_lambda_P160"] = str(units)
    root.update(final_sum_P160=str(final_sum), complete=True)
    return lambdas


def postprocess(candidate, parent_case, prior_dual_case, row, work):
    final = candidate["final"]
    policy = matrix(final["policy"], "saved policy")
    saved_gradient = matrix(final["gradient"], "saved gradient")
    if final["early"] != policy[0] or final["late_amounts"] != policy[1:]:
        raise ValueError("original saved control fields disagree")
    row["stage"] = "exact_primal"
    q_rows, saved_rows = [], []
    row["selection"] = {"q_P160": [], "saved_gradient_dyadics": [],
                        "lambda_rows": [], "nu": [], "normal": []}
    selection = row["selection"]
    for q_row, g_row in zip(policy, saved_gradient):
        q_values = [exact_grid(v, work) for v in q_row]
        if min(q_values) < 0:
            raise ValueError("negative exact control")
        q_rows.append(q_values)
        selection["q_P160"].append([str(v) for v in q_values])
        g_values = [dyadic(v, work) for v in g_row]
        saved_rows.append(g_values)
        selection["saved_gradient_dyadics"].append([dyadic_wire(v) for v in g_values])
    early_sum = sum(q_rows[0])
    slacks = [SCALE-early_sum-sum(values) for values in q_rows[1:]]
    work.hit("exact_budget_slacks", early_sum, *slacks)
    row["feasibility"] = {"budget_P160": str(SCALE),
                          "early_slack_P160": str(SCALE-early_sum),
                          "four_slacks_P160": [str(v) for v in slacks],
                          "infeasibility_clipped": False}
    if early_sum > SCALE or min(slacks) < 0:
        raise ValueError("original q violates exact carry budget; no clipping")

    row["stage"] = "frozen_nonnegative_multipliers"
    if (prior_dual_case["selection"]["q_P160"] != selection["q_P160"]
            or prior_dual_case["selection"]["saved_gradient_dyadics"] != selection["saved_gradient_dyadics"]):
        raise ValueError("prior saved-point dyadic selection input join")
    lambdas = select_lambdas(q_rows, saved_rows, selection, work)
    n0 = [sum(lambdas)]*4 + [v for lam in lambdas for v in [lam]*4]
    flat_q = [v for values in q_rows for v in values]
    flat_saved = [v for values in saved_rows for v in values]
    normals, nus = [], []
    for index, (q, base, saved) in enumerate(zip(flat_q, n0, flat_saved)):
        proposed = difference((base, PRECISION), saved, work) if q == 0 else (0, 0)
        nu = proposed if proposed[0] > 0 else (0, 0)
        normal = difference((base, PRECISION), nu, work)
        nus.append(nu)
        normals.append(normal)
        selection["nu"].append({"coordinate": index, **dyadic_wire(nu)})
        selection["normal"].append({"coordinate": index, **dyadic_wire(normal)})
    row["stage"] = "exact_complementarity"
    epsilon_terms = [lam*slack for lam, slack in zip(lambdas, slacks)]
    work.hit("exact_lambda_slack_products", *epsilon_terms)
    nu_products = [nu[0]*q for nu, q in zip(nus, flat_q)]
    work.hit("exact_nu_q_products", *nu_products)
    if any(v != 0 for v in nu_products):
        raise ValueError("exact-zero normal support changed")
    epsilon_numerator = sum(epsilon_terms)
    if epsilon_numerator < 0:
        raise ValueError("negative exact complementarity; no clipping")
    epsilon = Interval.ratio(epsilon_numerator, 1 << (2*PRECISION), work)
    row["complementarity"] = {
        "exact_numerator": str(epsilon_numerator),
        "denominator_power_of_two": 2*PRECISION,
        "four_lambda_slack_product_numerators": [str(v) for v in epsilon_terms],
        "nu_dot_q_exact": "0", "outward_P160": epsilon.wire(),
    }

    row["stage"] = "true_gradient_residual"
    forward, constants = parent_case["forward"], parent_case["constants"]
    gradients = matrix(forward["control_gradient"], "parent true gradient")
    residuals, magnitudes = [], []
    row["residual"] = {"coordinates": residuals, "upper_magnitudes_P160": []}
    for saved_wire, normal in zip([v for values in gradients for v in values], normals):
        true_gradient = wire_interval(saved_wire, work)
        outward_normal = Interval.ratio(normal[0], 1 << normal[1], work)
        residual = true_gradient-outward_normal
        residuals.append(residual.wire())
        magnitudes.append(Interval(residual.abs_upper(), residual.abs_upper(), work))
        row["residual"]["upper_magnitudes_P160"].append(str(residual.abs_upper()))
    squared = sum((v.square() for v in magnitudes), Interval(0, 0, work))
    radius = squared.sqrt()
    row["residual"].update(squared_upper_norm=squared.wire(), norm=radius.wire())

    row["stage"] = "parent_constants_and_improved_bounds"
    mu = wire_interval(constants["mu_F"], work)
    mixed = wire_interval(constants["mixed_hessian_bound"], work)
    old_distance = wire_interval(constants["full_control_distance_upper"], work)
    numerical = wire_interval(forward["saved_initial_partial_error_l2_upper"], work)
    old_envelope = wire_interval(constants["saved_initial_envelope_gradient_error_upper"], work)
    gamma = wire_interval(forward["full_support_gap"], work)
    if mu.lo <= 0 or min(mixed.lo, old_distance.lo, numerical.lo, old_envelope.lo, gamma.lo) < 0:
        raise ValueError("required positive/nonnegative parent bounds")
    certificate = parent_case["certificate"]
    joins = {
        "gamma_upper_integer": gamma.hi,
        "mu_F_positive_lower_integer": mu.lo,
        "mixed_hessian_upper_integer": mixed.hi,
        "control_distance_upper_integer": old_distance.hi,
        "saved_z_numerical_error_upper_integer": numerical.hi,
        "saved_z_optimized_envelope_error_upper_integer": old_envelope.hi,
    }
    if any(integer(certificate[name]) != value for name, value in joins.items()):
        raise ValueError("parent certificate/interval duplicate join")
    if constants["normalization"] != "Hessian_q V <= -2 mu_F I; gap >= 2 mu_F distance^2":
        raise ValueError("parent strong-concavity normalization changed")
    prior = prior_dual_case["certificate"]
    prior_joins = {
        "mu_positive_lower_integer": mu.lo,
        "L_upper_integer": mixed.hi,
        "original_sqrt_gamma_distance_upper_integer": old_distance.hi,
        "saved_z_numerical_error_upper_integer": numerical.hi,
        "original_saved_z_envelope_error_upper_integer": old_envelope.hi,
    }
    if (prior["same_parent_fixed_objective"] is not True
            or any(integer(prior[name]) != value for name, value in prior_joins.items())):
        raise ValueError("prior dual certificate is not the same fixed objective and parent bounds")
    prior_distance = integer(prior["combined_distance_upper_integer"])
    prior_envelope = integer(prior["combined_saved_z_envelope_error_upper_integer"])
    if not (0 <= prior_distance <= old_distance.hi and 0 <= prior_envelope <= old_envelope.hi):
        raise ValueError("prior nonnegative intersected upper bounds")
    mu_low = Interval(mu.lo, mu.lo, work)
    residual_upper = Interval(radius.hi, radius.hi, work)
    discriminant = residual_upper.square()+8*mu_low*epsilon
    dual = (residual_upper+discriminant.sqrt())/(4*mu_low)
    distance = min(dual.hi, old_distance.hi, prior_distance)
    envelope_formula = (Interval(mixed.hi, mixed.hi, work)
                        * Interval(distance, distance, work)
                        + Interval(numerical.hi, numerical.hi, work))
    envelope = min(envelope_formula.hi, old_envelope.hi, prior_envelope)
    if min(distance, envelope) < 0:
        raise ValueError("invalid nonnegative final certificate")
    row["certificate"] = {
        "denominator_power_of_two": PRECISION,
        "mu_positive_lower_integer": str(mu.lo), "L_upper_integer": str(mixed.hi),
        "residual_norm_upper_integer": str(radius.hi),
        "dual_distance_interval": dual.wire(),
        "original_sqrt_gamma_distance_upper_integer": str(old_distance.hi),
        "combined_distance_upper_integer": str(distance),
        "saved_z_numerical_error_upper_integer": str(numerical.hi),
        "new_saved_z_formula_interval": envelope_formula.wire(),
        "original_saved_z_envelope_error_upper_integer": str(old_envelope.hi),
        "combined_saved_z_envelope_error_upper_integer": str(envelope),
        "prior_dual_distance_upper_integer": str(prior_distance),
        "prior_dual_envelope_error_upper_integer": str(prior_envelope),
        "distance_upper_strictly_reduced_from_prior_dual": distance < prior_distance,
        "envelope_upper_strictly_reduced_from_prior_dual": envelope < prior_envelope,
        "both_upper_bounds_not_worse_than_prior_dual": distance <= prior_distance and envelope <= prior_envelope,
        "distance_upper_strictly_reduced": distance < old_distance.hi,
        "envelope_upper_strictly_reduced": envelope < old_envelope.hi,
        "both_upper_bounds_not_worse": distance <= old_distance.hi and envelope <= old_envelope.hi,
        "strict_improvement_is_not_an_acceptance_gate": True,
        "distance_formula": "(R + sqrt(R^2 + 8*mu*epsilon)) / (4*mu)",
        "same_parent_fixed_objective": True,
        "normal_selector": "fixed_empty_late_completion_v2",
        "all_budget_root_coefficients": 1,
        "general_positive_q_nu_extension_used": False,
        "encoder_or_neural_jacobian_error_included": False,
        "new_policy_or_training_gain_claim": False,
    }
    row["complete"] = row["passed"] = True
    row["stage"] = "returned"
