"""Independent finite atomic and rational references; no candidate imports."""
from fractions import Fraction as F


def point_reference(run, label, result, journal, inputs, atoms, lambda_star):
    evaluation, beta, delta, eta, scale, payoff_box = inputs
    row = run.reference(label, "atomic_transformed_expectation", inputs)
    row.update(atoms=[], current=None, moments={}, transformed_terms=[], result=None)
    total, mean, second = F(0), F(0), F(0)
    for index, (probability, payoff) in enumerate(atoms):
        item = dict(index=index, probability=probability, payoff=payoff)
        row["atoms"].append(item)
        row["current"] = index
        run.require(label + ".atom." + str(index),
                    probability >= 0 and payoff_box[0] <= payoff <= payoff_box[1], item)
        total += probability
        mean += probability * payoff
        second += probability * payoff * payoff
        item.update(total=total, mean=mean, second=second)
        run.report["reference_atomic_rows"] += 1
    run.check(label + ".mass", total, F(1))
    variance = sum((p * (y - mean) * (y - mean) for p, y in atoms), F(0))
    row["moments"].update(mean=mean, second=second, variance=variance)
    run.check(label + ".input_moments",
              (evaluation.mean, evaluation.second, evaluation.variance), (mean, second, variance))
    run.check(label + ".lambda_square", lambda_star * lambda_star, 1 + variance / delta)
    run.require(label + ".lambda_positive", lambda_star >= 1, lambda_star)
    transformed = F(0)
    for index, (probability, payoff) in enumerate(atoms):
        item = dict(index=index, probability=probability, payoff=payoff)
        row["transformed_terms"].append(item)
        row["current"] = index
        item["transformed"] = payoff - beta * (payoff - eta) * (payoff - eta) / (2 * scale)
        item["weighted"] = probability * item["transformed"]
        transformed += item["weighted"]
        item["running_sum"] = transformed
    constant = beta * delta * (1 - (scale * scale + 1) / (2 * scale))
    value = transformed + constant
    original = mean - beta * delta * (lambda_star - 1)
    gap = beta * ((eta - mean) ** 2 + delta * (scale - lambda_star) ** 2) / (2 * scale)
    row.update(current=None, result=dict(terminal=transformed, constant=constant,
               value=value, original=original, gap=gap, lambda_star=lambda_star))
    run.check(label + ".returned",
              (result.mean, result.variance, result.eta, result.scale,
               result.terminal_expectation, result.outer_constant, result.value),
              (mean, variance, eta, scale, transformed, constant, value))
    run.check(label + ".gap_identity", original - value, gap)
    run.require(label + ".lower_bound", gap >= 0, row["result"])
    run.check(label + ".operations", journal["checked_operations"], 19)
    run.complete_reference(row)
    return row["result"]


def grid_reference(run, label, result, journal, inputs, mean, lambda_star):
    beta, delta, payoff_box, eta_grid, scale_grid = inputs
    row = run.reference(label, "exact_grid_spacing_and_witness", inputs)
    row.update(grids={}, current=None, result=None)
    gaps = {}
    for name, values in (("eta", eta_grid), ("scale", scale_grid)):
        saved = dict(values=values, differences=[])
        row["grids"][name] = saved
        for index in range(1, len(values)):
            row["current"] = [name, index]
            gap = values[index] - values[index - 1]
            saved["differences"].append(gap)
            run.require(label + "." + name + ".strict." + str(index), gap > 0, gap)
        gaps[name] = max(saved["differences"], default=F(0))
        saved["maximum_gap"] = gaps[name]
    lower, upper = payoff_box
    required_square = 1 + (upper - lower) ** 2 / (4 * delta)
    actual_square = scale_grid[-1] ** 2
    bound = beta * (gaps["eta"] ** 2 + delta * gaps["scale"] ** 2) / 8
    eta = min(eta_grid, key=lambda x: (abs(x - mean), x))
    scale = min(scale_grid, key=lambda x: (abs(x - lambda_star), x))
    witness_gap = beta * ((eta - mean) ** 2 + delta * (scale - lambda_star) ** 2) / (2 * scale)
    row.update(current=None, result=dict(required_square=required_square,
               actual_square=actual_square, bound=bound, mean=mean, lambda_star=lambda_star,
               witness_eta=eta, witness_scale=scale, witness_gap=witness_gap))
    run.check(label + ".endpoints", (eta_grid[0], eta_grid[-1], scale_grid[0]),
              (lower, upper, F(1)))
    run.require(label + ".coverage", actual_square >= required_square, row["result"])
    run.require(label + ".witness_support",
                lower <= mean <= upper and 1 <= lambda_star <= scale_grid[-1], row["result"])
    row["result"]["witness_variance"] = delta * (lambda_star * lambda_star - 1)
    row["result"]["maximum_witness_variance"] = (mean - lower) * (upper - mean)
    run.require(label + ".witness_moments",
                0 <= row["result"]["witness_variance"] <= row["result"]["maximum_witness_variance"],
                row["result"])
    run.check(label + ".returned",
              (result.payoff_lower, result.payoff_upper, result.eta_mesh,
               result.scale_mesh, result.scale_maximum, result.grid_pairs,
               result.optimization_error_upper_bound),
              (lower, upper, gaps["eta"], gaps["scale"], scale_grid[-1],
               len(eta_grid) * len(scale_grid), bound))
    run.require(label + ".witness_error", 0 <= witness_gap <= bound, row["result"])
    run.check(label + ".operations", journal["checked_operations"],
              len(eta_grid) + len(scale_grid) + 10)
    run.complete_reference(row)
    return row["result"]
