"""Full-data saved-model likelihood difference with one shared log(2) charge."""
from fractions import Fraction
from tools.parameter_field.hierarchical_probability_v1.arithmetic import ZERO, ONE, require
from tools.parameter_field.hierarchical_probability_v1.model import Model
from tools.parameter_field.hierarchical_probability_v1.statistics import Dataset
from .bounded_log import prepare_table, unit_log_interval, log_ratio_parts


def check_transition(parent, candidate, data, retention, budget):
    require(type(parent) is Model and type(candidate) is Model and type(data) is Dataset,
            "core Model and Dataset required")
    require(parent.tree.identity == candidate.tree.identity == data.model_tree
            and len(parent.rows) == len(candidate.rows) == data.components,
            "loss structure and dataset binding")
    retention = budget.value(retention, input_value=True)
    require(ZERO < retention < ONE, "loss retention profile")
    active = [set() for _ in parent.rows]
    for gates, token, weight in data.rows:
        require(weight.numerator.bit_length() <= 64 and weight.denominator <= 1<<32
                and weight.denominator & (weight.denominator-1) == 0,
                "loss weight requires bounded dyadic input")
        if weight == ZERO:
            continue
        path = tuple(node for node, _ in parent.tree.token_path(token))
        for j, gate in enumerate(gates):
            if gate > ZERO:
                active[j].update(path)
    unchanged_unseen, changed_rows = 0, 0
    for j, block in enumerate(parent.rows):
        for slot, old in enumerate(block):
            node = parent.tree.internal[slot]
            new = candidate.rows[j][slot]
            if node not in active[j]:
                require(new == old, "loss unseen subtree changed")
                unchanged_unseen += 1
            changed_rows += new != old
            floor = parent.tree.deltas[node]
            for previous, saved in zip(old, new):
                lower = max(floor, budget.mul(retention, previous))
                require(budget.compare(saved, lower) >= 0, "saved loss retention")
    return {"changed_rows": changed_rows, "unchanged_unseen_rows": unchanged_unseen,
            "active_rows": sum(map(len, active))}


def probability(model, gates, token, budget):
    terms = []
    for j, gate in enumerate(gates):
        leaf = model.leaf_probability(j, token, budget)
        terms.append(budget.mul(gate, leaf))
    value = budget.total(terms)
    require(ZERO < value <= ONE, "loss positive model probability")
    return value


def verify_difference(parent, candidate, data, *, retention, precision, terms,
                      maximum_exponent, expected_parent, budget):
    require(type(expected_parent) is str and expected_parent == parent.identity,
            "loss current parent identity")
    table = prepare_table(precision, terms, budget)
    transition = check_transition(parent, candidate, data, retention, budget)
    log2_lower, log2_upper = unit_log_interval(Fraction(2), table, budget)
    total_weight, alpha, lower_sum, upper_sum = ZERO, ZERO, ZERO, ZERO
    weighted_mantissa_width, absolute_exponent_weight = ZERO, ZERO
    rows = []
    for index, (gates, token, weight) in enumerate(data.rows):
        total_weight = budget.add(total_weight, weight)
        if weight == ZERO:
            continue
        old_probability = probability(parent, gates, token, budget)
        new_probability = probability(candidate, gates, token, budget)
        ratio = budget.div(new_probability, old_probability)
        exponent, low, high = log_ratio_parts(ratio, table, maximum_exponent, budget)
        alpha = budget.add(alpha, budget.mul(weight, exponent))
        lower_sum = budget.add(lower_sum, budget.mul(weight, low))
        upper_sum = budget.add(upper_sum, budget.mul(weight, high))
        weighted_mantissa_width = budget.add(weighted_mantissa_width,
                                             budget.mul(weight, budget.sub(high, low)))
        absolute_exponent_weight = budget.add(absolute_exponent_weight,
                                               budget.mul(weight, abs(exponent)))
        rows.append({"index": index, "weight": weight, "token": token,
                     "old_probability": old_probability, "new_probability": new_probability,
                     "ratio": ratio, "binary_exponent": exponent,
                     "mantissa_log_lower": low, "mantissa_log_upper": high})
    if total_weight == ZERO:
        return {"status": "zero_weight_no_op", "weight": ZERO,
                "raw_lower": ZERO, "raw_upper": ZERO, "rows": [], "transition": transition,
                "parent": parent.identity, "candidate": candidate.identity, "dataset": data.identity}
    if alpha >= ZERO:
        low2, high2 = log2_lower, log2_upper
    else:
        low2, high2 = log2_upper, log2_lower
    lower = budget.add(lower_sum, budget.mul(alpha, low2))
    upper = budget.add(upper_sum, budget.mul(alpha, high2))
    log2_charge = budget.mul(abs(alpha), budget.sub(log2_upper, log2_lower))
    interval_width = budget.sub(upper, lower)
    require(interval_width == budget.add(weighted_mantissa_width, log2_charge),
            "shared log2 error charged once")
    theoretical_width = budget.mul(budget.add(total_weight, abs(alpha)), table.width_bound)
    require(ZERO <= interval_width <= theoretical_width, "loss interval width invariant")
    status = ("certified_saved_loss_decrease" if lower > ZERO else
              "certified_saved_loss_increase" if upper < ZERO else
              "exact_zero_change" if lower == upper == ZERO else "inconclusive_precision")
    return {"status": status, "parent": parent.identity, "candidate": candidate.identity,
            "dataset": data.identity, "weight": total_weight,
            "raw_lower": lower, "raw_upper": upper,
            "mean_lower": budget.div(lower, total_weight),
            "mean_upper": budget.div(upper, total_weight),
            "raw_interval_width": interval_width, "theoretical_raw_width_bound": theoretical_width,
            "weighted_mantissa_width": weighted_mantissa_width,
            "shared_log2_lower": log2_lower, "shared_log2_upper": log2_upper,
            "shared_log2_exponent_mass": alpha, "shared_log2_error_charge": log2_charge,
            "sum_weight_absolute_exponents": absolute_exponent_weight,
            "log_precision": precision, "series_terms": terms,
            "maximum_exponent": maximum_exponent, "transition": transition,
            "rows": rows, "original_eta_acceptance": "not_evaluated",
            "global_epsilon_optimality": "not_evaluated",
            "certificate_scope": "Actual decoded models on this complete fixed Dataset; strict training loss change only."}

