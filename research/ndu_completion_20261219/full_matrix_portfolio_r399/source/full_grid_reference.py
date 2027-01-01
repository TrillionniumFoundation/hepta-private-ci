"""Independent fixed32 arithmetic references; no candidate calls or external IO."""
from fractions import Fraction as F


def caps(component, fee):
    return (tuple(component)
            + tuple(component[i] * component[j]
                    for i in range(len(component)) for j in range(i, len(component)))
            + tuple(x * fee for x in component) + (fee, fee * fee))


def grid_reference(run, label, result, journal, inputs):
    alpha, epoch, keys, positive, count, last = inputs
    row = run.reference(label, "independent_integer_power_grid", inputs)
    row.update(observed=run.snapshot(result), points=[], current=None, result=None)
    outer = (result.alpha, result.epoch, result.key_count, result.positive_coordinates,
             result.count, result.maximum_index)
    run.check(label + ".outer_identity", outer, inputs)
    child = result.one_coordinate_grid
    run.check(label + ".child_identity",
              (child.alpha, child.epoch, child.key_count, child.positive_coordinates,
               child.count, child.maximum_index),
              (alpha / positive, epoch, keys, 1, count, last))
    run.check(label + ".point_count", len(child.points), last + 1)
    candidates, exponent_sum, maximum_bits = [], 0, 0
    for index, point in enumerate(child.points):
        point_row = {"index": index, "observed": run.snapshot(point), "phase": "INPUT"}
        row["points"].append(point_row)
        row["current"] = index
        q = point.exponent
        run.require(label + ".q_type." + str(index),
                    type(q) is int and 1 <= q <= 48, point_row)
        allocation = alpha / (epoch * (epoch + 1) * keys * positive
                              * (index + 1) * (index + 2))
        point_row.update(allocation=allocation, exponent=q, phase="POWERS")
        point_row["right"] = allocation.numerator * pow(65, q)
        point_row["left"] = 2 * allocation.denominator * pow(24, q)
        run.require(label + ".witness." + str(index),
                    point_row["left"] <= point_row["right"], point_row)
        if q:
            point_row["previous_right"] = allocation.numerator * pow(65, q - 1)
            point_row["previous_left"] = 2 * allocation.denominator * pow(24, q - 1)
            run.require(label + ".minimal." + str(index),
                        point_row["previous_left"] > point_row["previous_right"], point_row)
        expected = F(q * (1 << index), count) + F(1, 8 * (1 << index))
        point_row.update(expected_bound=expected, status="COMPLETE")
        run.check(label + ".point." + str(index),
                  (point.index, point.tilt, point.allocation, point.normalized_bound),
                  (index, F(1, 1 << index), allocation, expected))
        candidates.append((expected, index))
        exponent_sum += q
        maximum_bits = max(maximum_bits, point_row["left"].bit_length(),
                           point_row["right"].bit_length())
        run.report["complete_grid_points_checked"] += 1
    bound, selected = min(candidates)
    radius = min(F(1), bound)
    budget = alpha * F(last + 1, epoch * (epoch + 1) * keys * positive * (last + 2))
    row.update(current=None, result=dict(radius=radius, selected=selected, budget=budget,
                                        exponent_sum=exponent_sum, maximum_bits=maximum_bits))
    run.check(label + ".selected", (child.normalized_radius, child.selected_index,
                                    child.allocated_grid_budget), (radius, selected, budget))
    run.check(label + ".operations", (journal["checked_operations"],
                                     journal["child_grid"]["checked_operations"]),
              (2 * last + 7, 5 * last + 10))
    run.check(label + ".saved_points", journal["child_grid"]["completed_grid_points"],
              [dict(index=p.index, tilt=p.tilt, allocation=p.allocation,
                    exponent=p.exponent, normalized_bound=p.normalized_bound)
               for p in child.points])
    run.check(label + ".integer_work",
              (journal["child_grid"]["integer_iterations"],
               journal["child_grid"]["maximum_integer_bits"]),
              (exponent_sum, maximum_bits))
    run.check(label + ".allocation_journal", journal["completed_allocation_checks"],
              [dict(index=p.index, expected=p.allocation, actual=p.allocation)
               for p in child.points])
    for flag in ("family_budget_verified", "child_coordinates_are_one"):
        run.check(label + "." + flag, journal[flag], True)
    for flag in ("old_family_admission_reused", "statistical_assumptions_verified"):
        run.check(label + "." + flag, journal[flag], False)
    for flag in ("real_statistical_conditions_admitted", "per_prefix_probability_allocation",
                 "probability_budget_recycled", "mathematical_infinite_grid_executed"):
        run.check(label + ".child." + flag, journal["child_grid"][flag], False)
    run.report["complete_grid_references"] += 1
    run.complete_reference(row)


def error_box_reference(run, label, result, journal, inputs):
    component, total, fee, widths, sample, deploy, radius = inputs
    row = run.reference(label, "coordinate_caps_and_two_biases", inputs)
    row.update(observed=run.snapshot(result), coordinates=[], current=None, result=None)
    upper = caps(component, fee)
    radii, errors = [], []
    for i, (cap, width, bs, bd) in enumerate(zip(upper, widths, sample, deploy)):
        current = dict(index=i, cap=cap, unresolved=width, sampling=bs, deployment=bd)
        row["coordinates"].append(current)
        row["current"] = i
        r = cap * radius.one_coordinate_grid.normalized_radius
        current["radius"] = r
        current["unclipped"] = r + width + bs + bd
        current["error"] = min(cap, current["unclipped"])
        radii.append(r)
        errors.append(current["error"])
        current["status"] = "COMPLETE"
    row.update(current=None, result=dict(upper=upper, radii=tuple(radii), errors=tuple(errors)))
    run.check(label + ".all_fields",
              (result.component_gamma, result.total_gamma, result.fee_max, result.upper,
               result.errors, result.radius, result.unresolved_width, result.sampling_bias,
               result.deployment_bias, result.confidence_grid),
              (component, total, fee, upper, tuple(errors), tuple(radii),
               widths, sample, deploy, radius))
    run.check(label + ".completed_coordinates",
              (journal["completed_radii"], journal["completed_errors"]),
              (radii, errors))
    run.check(label + ".positive_count", sum(x > 0 for x in upper),
              radius.positive_coordinates)
    for flag in ("physical_attempts_verified", "joint_law_witness_verified",
                 "statistical_assumptions_verified", "receipt_intervals_verified",
                 "unknown_costs_settled", "policy_bound_admitted"):
        run.check(label + "." + flag, journal[flag], False)
    run.check(label + ".rechecked", journal["radius_object_rechecked"], True)
    run.complete_reference(row)
    params = (radius.alpha, radius.epoch, radius.key_count, radius.positive_coordinates,
              radius.count, radius.maximum_index)
    grid_reference(run, label + ".radius", radius, journal["radius_recheck"], params)


def bound_reference(run, label, result, journal, inputs):
    component, total, fee, errors, value_box, beta = inputs
    row = run.reference(label, "full_symmetric_error_coefficients", inputs)
    row.update(observed=run.snapshot(result), matrix_rows=[], current=None, result=None)
    d = len(component)
    lower, upper = value_box
    L, U = total * min(lower, F(0)) - fee, total * max(upper, F(0))
    B, h, diameter = max(abs(lower), abs(upper)), abs((L + U) / 2), U - L
    triangular = d * (d + 1) // 2
    em = errors[:d]
    ea = errors[d:d + triangular]
    eb, ec, ed = errors[d + triangular:-2], errors[-2], errors[-1]
    matrix = [[F(0)] * d for _ in range(d)]
    row["matrix_rows"] = matrix
    k = 0
    for i in range(d):
        for j in range(i, d):
            row["current"] = [i, j, k]
            matrix[i][j] = matrix[j][i] = ea[k]
            k += 1
    ordered = sum((sum(line, F(0)) for line in matrix), F(0))
    mean = B * sum(em, F(0)) + ec
    second = (B * B * ordered + 2 * B * sum(eb, F(0))
              + 2 * B * h * sum(em, F(0)) + ed + 2 * h * ec)
    variance = second + diameter * mean
    coefficients = [(1 + beta * diameter / 2) * B + beta * B * h] * d
    coefficients += [beta * B * B * (F(1, 2) if i == j else F(1))
                     for i in range(d) for j in range(i, d)]
    coefficients += [beta * B] * d
    coefficients += [1 + beta * diameter / 2 + beta * h, beta / 2]
    risk = sum((weight * error for weight, error in zip(coefficients, errors)), F(0))
    expected = (L, U, mean, second, variance, risk)
    row.update(current=None, coefficients=coefficients,
               result=dict(expected=expected, ordered_matrix_sum=ordered,
                           beta_diameter=beta * diameter))
    run.check(label + ".fields",
              (result.payoff_lower, result.payoff_upper, result.mean_error,
               result.centered_second_error, result.variance_error,
               result.risk_function_error), expected)
    run.check(label + ".coefficient_identity", risk, mean + beta * variance / 2)
    run.check(label + ".ordered_A", journal["completed_bound"]["ordered_A_error"], ordered)
    run.check(label + ".numerical_monotonicity",
              journal["bellman_monotonicity_numerical_condition"], beta * diameter <= 1)
    run.check(label + ".two_errors", journal["selection_loss_requires_two_model_errors"], True)
    for flag in ("statistical_errors_admitted", "physical_law_admitted",
                 "joint_law_witness_checked", "policy_bound_admitted"):
        run.check(label + "." + flag, journal[flag], False)
    run.complete_reference(row)


def partial_grid_reference(run, label, journal, alpha):
    row = run.reference(label, "q48_completed_and_refused_integer_powers", (alpha,))
    row.update(points=[], current=None, result=None)
    child = journal["child_grid"]
    for index in (0, 1):
        item = dict(index=index, allocation=None, exponent=48)
        row["points"].append(item)
        row["current"] = index
        allocation = (alpha / 54) / (2 * (index + 1) * (index + 2))
        item["allocation"] = allocation
        item["left"] = 2 * allocation.denominator * pow(24, 48)
        item["right"] = allocation.numerator * pow(65, 48)
        if index == 0:
            item["previous_left"] = 2 * allocation.denominator * pow(24, 47)
            item["previous_right"] = allocation.numerator * pow(65, 47)
            run.require(label + ".first_minimal", item["left"] <= item["right"]
                        and item["previous_left"] > item["previous_right"], item)
        else:
            run.require(label + ".second_unfinished", item["left"] > item["right"], item)
        item["status"] = "COMPLETE_REFERENCE"
        run.report["partial_grid_points_checked"] += 1
    first, second = row["points"]
    run.check(label + ".saved_first", child["completed_grid_points"],
              [dict(index=0, tilt=F(1), allocation=first["allocation"],
                    exponent=48, normalized_bound=F(385, 8))])
    run.check(label + ".saved_current", child["current_integer_prefix"],
              dict(index=1, allocation=second["allocation"], exponent=48,
                   left=second["left"], right=second["right"], phase="INTEGER_LOOP"))
    run.check(label + ".work_prefix",
              (journal["phase"], journal["checked_operations"],
               journal["family_budget_verified"], child["status"],
               child["grid_members_completed"], child["integer_iterations"],
               child["checked_operations"]),
              ("ONE_COORDINATE_GRID", 1, False, "REFUSED", 1, 96, 11))
    row.update(current=None, result=dict(first_completed=True, second_refused_at_cap=True))
    run.report["partial_grid_references"] += 1
    run.complete_reference(row)
