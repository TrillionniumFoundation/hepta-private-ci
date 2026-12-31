"""Exact signed Bellman residual comparison on a supplied complete finite DAG.

No model or risk primitive is evaluated. Residual and endpoint bounds are
premises supplied by the caller, not certificates produced by this module.
"""
from fractions import Fraction as Q


def need(ok, message):
    if not ok:
        raise ValueError(message)


def rational(value):
    need(type(value) in (int, str, Q), "exact rational required")
    return Q(value)


def nonnegative(value, name):
    value = rational(value)
    need(value >= 0, name + " must be nonnegative")
    return value


def outer_increment_lower(increment, lower_slope, upper_slope):
    increment = rational(increment)
    low = nonnegative(lower_slope, "outer lower slope")
    high = nonnegative(upper_slope, "outer upper slope")
    need(low <= high, "ordered outer slope interval")
    return (low if increment >= 0 else high) * increment


def endpoint_residual_gate(nodes, root_weights, old_reference_upper,
                           endpoint_error_old=0, endpoint_error_new=0):
    nodes = tuple(nodes)
    need(0 < len(nodes) <= 4096, "fixed complete finite-DAG budget")
    evaluated, order = {}, []
    for node in nodes:
        key = node["id"]
        need(type(key) is str and 0 < len(key) <= 128 and key not in evaluated,
             "unique finite node identity")
        baseline = rational(node["baseline"])
        residual = rational(node["residual_lower"])
        kind = node["kind"]
        row = {
            "id": key, "kind": kind, "baseline": baseline,
            "residual_lower": residual,
        }
        if kind == "STOP":
            need(not node.get("children"), "STOP has no continuation children")
            correction = residual
        elif kind == "CONTINUE":
            children = tuple(node["children"])
            need(len(children) > 0, "nonempty continuation support")
            low = nonnegative(node["inverse_lower"], "outer lower slope")
            high = nonnegative(node["inverse_upper"], "outer upper slope")
            need(low <= high, "ordered outer slope interval")
            shifts = []
            for child in children:
                child_id = child["id"]
                need(child_id in evaluated, "children must precede parent")
                gamma = nonnegative(child["discount"], "actual nonnegative discount")
                shifts.append(gamma * evaluated[child_id]["value_correction_lower"])
            minimum = min(shifts)
            transmitted = outer_increment_lower(minimum, low, high)
            correction = residual + transmitted
            row.update(child_shifts=shifts, minimum_child_shift=minimum,
                       transmitted_lower=transmitted,
                       inverse_lower=low, inverse_upper=high)
        else:
            raise ValueError("explicit STOP or CONTINUE required")
        row.update(value_correction_lower=correction,
                   new_value_lower=baseline + correction)
        evaluated[key] = row
        order.append(row)
    root_weights = tuple(root_weights)
    need(len(root_weights) > 0, "nonempty frozen conditional-input distribution")
    roots, weight_sum, new_lower = set(), Q(0), Q(0)
    for root in root_weights:
        key = root["id"]
        need(key in evaluated and key not in roots, "unique known context root")
        weight = nonnegative(root["weight"], "context weight")
        roots.add(key)
        weight_sum += weight
        new_lower += weight * evaluated[key]["new_value_lower"]
    need(weight_sum == 1, "fixed normalized context weights")
    old_upper = rational(old_reference_upper)
    old_error = nonnegative(endpoint_error_old, "old endpoint error")
    new_error = nonnegative(endpoint_error_new, "new endpoint error")
    real_gain = new_lower - old_upper
    machine_gain = real_gain - old_error - new_error
    return {
        "schema": "ndu.dynamic-actor.endpoint-residual.conditional.v1",
        "nodes": order, "root_weights": root_weights,
        "new_conditional_value_lower": new_lower,
        "old_reference_upper": old_upper, "real_gain_lower": real_gain,
        "machine_gain_lower": machine_gain,
        "positive_under_declared_premises": machine_gain > 0,
        "premises_verified_by_this_module": False,
        "new_model_calls": 0, "new_ndu_root_solves": 0,
    }
