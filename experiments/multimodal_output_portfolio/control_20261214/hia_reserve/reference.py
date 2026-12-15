"""Integer reserve predicate; this file is a Python oracle, never an HIA backend."""

MAX_BUDGET = 4096
MAX_SUCCESSORS = 16


def admits(budget, current_emit_cost, refine_cost, supported_successor_emit_costs):
    values = [budget, current_emit_cost, refine_cost, *supported_successor_emit_costs]
    if any(type(value) is not int or not 0 <= value <= 2**32 - 1 for value in values):
        return False
    if not 0 <= budget <= MAX_BUDGET or not 1 <= len(supported_successor_emit_costs) <= MAX_SUCCESSORS:
        return False
    if not 1 <= current_emit_cost <= budget or not 1 <= refine_cost <= budget:
        return False
    remaining = budget - refine_cost
    return all(1 <= cost <= remaining for cost in supported_successor_emit_costs)


def arguments(case):
    successors = case["successor_emit_costs"]
    padded = successors[:MAX_SUCCESSORS] + [case.get("padding", 2**32 - 1)] * max(0, MAX_SUCCESSORS - len(successors))
    return [case["budget"], case["current_emit_cost"], case["refine_cost"], len(successors), *padded]
