"""Finite decoder-mode selection from outward quality bounds and explicit costs.

Bound validity and resource provenance belong to the pinned producer contract.
This module verifies the complete mode menu and exact selector arithmetic.
"""
from fractions import Fraction as F
from itertools import product

GROUPS = ("image", "speech")
MAX_BITS = 16384
MAX_RESOURCE = (1 << 63) - 1


def exact(value):
    if type(value) is not F or max(abs(value.numerator).bit_length(),
                                  value.denominator.bit_length()) > MAX_BITS:
        raise ValueError("bounded exact Fraction required")
    return value


def resource(value):
    if type(value) is not int or not 0 <= value <= MAX_RESOURCE:
        raise ValueError("explicit nonnegative bounded resource integer required")
    return value


def modes(limits):
    if type(limits) is not tuple or len(limits) != 2:
        raise ValueError("two fixed group limits")
    for limit in limits:
        if not 0 <= exact(limit) <= 1:
            raise ValueError("group limit in [0,1]")
    choices = [("O", "N", "D") if limit == 1 else ("O", "D") for limit in limits]
    return tuple("".join(pair) for pair in product(*choices))


def select_mode(rows, limits, units, prices, budget, resource_identity, journal):
    if type(journal) is not dict or journal:
        raise ValueError("fresh finite-mode journal")
    journal.update(schema="hepta.output-activation-frontier.v1", status="STARTED",
                   entries=[], first_error=None, model_calls=0, optimizer_calls=0,
                   missing_resources_assumed_zero=False)
    try:
        expected = modes(limits)
        if type(rows) is not tuple or len(rows) != len(expected):
            raise ValueError("complete fixed mode menu required")
        if type(units) is not tuple or not 1 <= len(units) <= 8:
            raise ValueError("one to eight explicit resource units")
        if any(type(x) is not str or not 1 <= len(x) <= 96 for x in units) or len(set(units)) != len(units):
            raise ValueError("distinct bounded resource unit labels")
        if (type(prices) is not tuple or type(budget) is not tuple
                or len(prices) != len(units) or len(budget) != len(units)):
            raise ValueError("explicit aligned prices and hard budgets")
        for price in prices:
            if exact(price) < 0:
                raise ValueError("nonnegative resource prices")
        for item in budget:
            resource(item)
        if (type(resource_identity) is not str or len(resource_identity) != 64
                or any(x not in "0123456789abcdef" for x in resource_identity)):
            raise ValueError("pinned complete resource-table SHA256 required")
        journal.update(mode_order=expected, limits=limits, units=units, prices=prices,
                       budget=budget, resource_identity=resource_identity)
        for name, row in zip(expected, rows):
            if type(row) is not dict or row.get("mode") != name:
                raise ValueError("complete canonical mode ordering")
            weights = row.get("weights")
            if type(weights) is not tuple or len(weights) != 2:
                raise ValueError("two concrete group weights")
            for kind, weight, limit in zip(name, weights, limits):
                if not 0 <= exact(weight) <= limit:
                    raise ValueError("weight outside original feasible interval")
                if (kind == "O" and weight != 0) or (kind == "N" and weight != 1):
                    raise ValueError("single branch endpoint mismatch")
            lower, upper, optimal = (exact(row[key]) for key in ("lower", "upper", "optimal_upper"))
            if not lower <= upper <= optimal:
                raise ValueError("ordered attained and optimal quality bounds")
            costs = row.get("resources")
            if type(costs) is not tuple or len(costs) != len(units):
                raise ValueError("complete per-mode resource vector")
            for item in costs:
                resource(item)
            charge = F(0)
            for price, amount in zip(prices, costs):
                charge = exact(charge + exact(price * amount))
            exceeded = tuple(units[i] for i in range(len(units)) if costs[i] > budget[i])
            journal["entries"].append(dict(mode=name, weights=weights, resources=costs,
                charge=charge, feasible=not exceeded, exceeded_units=exceeded,
                quality_lower=lower, quality_upper=upper, quality_optimal_upper=optimal,
                net_lower=exact(lower-charge), net_upper=exact(upper-charge),
                net_optimal_upper=exact(optimal-charge)))
        feasible = [row for row in journal["entries"] if row["feasible"]]
        if not feasible:
            result = dict(status="NO_FEASIBLE_MODE", selected=None, global_gap_upper=None)
        else:
            chosen = max(feasible, key=lambda row: row["net_lower"])
            upper = max(row["net_optimal_upper"] for row in feasible)
            result = dict(status="BOUNDED_SELECTION", selected=chosen["mode"],
                weights=chosen["weights"], resources=chosen["resources"],
                net_lower=chosen["net_lower"], net_upper=chosen["net_upper"],
                global_optimal_upper=upper,
                global_gap_upper=exact(upper-chosen["net_lower"]),
                feasible_modes=tuple(row["mode"] for row in feasible),
                tie_rule="first in the fixed complete mode order")
        journal.update(status="COMPLETE", result=result)
        return result
    except BaseException as error:
        journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
        raise
