"""Exact two-outcome net-return retention on the existing ACT action grid."""

GRID_SCALE = 65536
MIN_ACTION = 1024
MAX_ACTION = 130048
FEE_SCALE = 10000
FEES = (0, 1, 5, 10, 50)
MAX_DENOMINATOR = (1 << 32) - 1
MAX_PRODUCT = MAX_DENOMINATOR * (2 * FEE_SCALE * GRID_SCALE)


def integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(name)
    return value


def checked_inputs(parent, candidate, fee, denominator):
    integer(parent, MIN_ACTION, MAX_ACTION, "parent action")
    integer(candidate, MIN_ACTION, MAX_ACTION, "candidate action")
    integer(fee, 0, 50, "fee basis points")
    if fee not in FEES:
        raise ValueError("unqualified fee")
    integer(denominator, 2, MAX_DENOMINATOR, "retention denominator")


def numerator(action, fee, positive):
    displacement = action - GRID_SCALE
    signed = displacement if positive else -displacement
    return FEE_SCALE * (GRID_SCALE + signed) - fee * abs(displacement)


def retention_bounds(parent, fee, denominator):
    """Return inclusive ACT-grid bounds; the unchanged parent is always feasible."""
    checked_inputs(parent, parent, fee, denominator)
    positive_floor = (denominator - 1) * numerator(parent, fee, True)
    negative_floor = (denominator - 1) * numerator(parent, fee, False)
    # The positive-outcome return is strictly increasing throughout this grid.
    low, high = MIN_ACTION, MAX_ACTION
    lower_steps = 0
    while low < high:
        middle = (low + high) // 2
        if denominator * numerator(middle, fee, True) >= positive_floor:
            high = middle
        else:
            low = middle + 1
        lower_steps += 1
    lower = low
    # The negative-outcome return is strictly decreasing throughout this grid.
    low, high = MIN_ACTION, MAX_ACTION
    upper_steps = 0
    while low < high:
        middle = (low + high + 1) // 2
        if denominator * numerator(middle, fee, False) >= negative_floor:
            low = middle
        else:
            high = middle - 1
        upper_steps += 1
    upper = low
    if not lower <= parent <= upper or max(lower_steps, upper_steps) > 17:
        raise ArithmeticError("proved feasible interval or finite search bound")
    return lower, upper, lower_steps, upper_steps


def project_action(parent, candidate, fee, denominator):
    """Project an already proposed action; this function does not discover it."""
    checked_inputs(parent, candidate, fee, denominator)
    lower, upper, left_steps, right_steps = retention_bounds(parent, fee, denominator)
    selected = max(lower, min(candidate, upper))
    positive_parent = numerator(parent, fee, True)
    negative_parent = numerator(parent, fee, False)
    positive_selected = numerator(selected, fee, True)
    negative_selected = numerator(selected, fee, False)
    return {
        "parent": parent,
        "candidate": candidate,
        "fee_basis_points": fee,
        "retention_denominator": denominator,
        "lower": lower,
        "upper": upper,
        "selected": selected,
        "positive_parent_numerator": positive_parent,
        "negative_parent_numerator": negative_parent,
        "positive_selected_numerator": positive_selected,
        "negative_selected_numerator": negative_selected,
        "return_denominator": FEE_SCALE * GRID_SCALE,
        "lower_search_steps": left_steps,
        "upper_search_steps": right_steps,
    }
