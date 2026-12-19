"""Exact finite plan for the frozen saturated-policy partition calculation.

No actor, RNG, density, CDF, integration, or candidate performance is evaluated.
The 0/positive latest-count grouping is for pi_infinity, with counts retained
in 0..7. The finite lambda=500 transfer and omitted mass are separate bounds.
"""
from fractions import Fraction
from itertools import product

ACTOR_BLOB = "39a098712a83959c9484a92588299a60b7d1aa37"
KERNEL_BLOB = "607ec103d97a4abb6fa4805a658b5abbfb5fc996"
CONSTRUCTION_BLOB = "3736c521fb499dacdf4317bab1a2a0044112aadb"
CANDIDATE_BLOB = "e0c7e6ba4d206f49d80087a2fd2826401fa26883"
ACTIONS = ("TEXT", "AUDIO", "IMAGE", "VIDEO", "STOP")
COSTS = (2, 3, 3, 4)
START_REMAINING = 10
HORIZON = 4
BARRIER = Fraction(39, 40)
EPSILON = Fraction(1, 1000000)
GAP_UPPER = (15, 29, 43)


def terminal_skeletons():
    """Enumerate every legal action skeleton; keep each actual policy charge."""
    records = []

    def append(path, legal_history, remaining, policy_calls, kind):
        retained = tuple(i + 1 for i, a in enumerate(path) if a in path[i + 1:])
        records.append({
            "refinements": path,
            "actions": tuple(ACTIONS[a] for a in path),
            "termination": kind,
            "legal_history": legal_history,
            "remaining_after_decisions": remaining,
            "paid_policy_calls": policy_calls,
            "extra_fee_units": policy_calls + sum(COSTS[a] for a in path),
            "retained_gap_segments": retained,
            "continuous_dimension": len(retained),
        })

    def visit(path, legal_history, remaining, policy_calls):
        if len(path) >= HORIZON:
            append(path, legal_history, remaining, policy_calls, "horizon_forced")
            return
        if not any(1 + cost <= remaining for cost in COSTS):
            append(path, legal_history, remaining, policy_calls, "budget_forced")
            return
        after_policy = remaining - 1
        legal = tuple(a for a, cost in enumerate(COSTS) if cost <= after_policy) + (4,)
        history = legal_history + (legal,)
        append(path, history, after_policy, policy_calls + 1, "paid_stop")
        for action in legal[:-1]:
            visit(path + (action,), history, after_policy - COSTS[action],
                  policy_calls + 1)

    visit((), (), START_REMAINING, 0)
    unique = {(row["refinements"], row["termination"]) for row in records}
    counts = tuple(sum(row["continuous_dimension"] == d for row in records)
                   for d in range(3))
    if len(records) != 28 or len(unique) != 28 or counts != (17, 10, 1):
        raise ArithmeticError("frozen complete-tree classification changed")
    if any(row["paid_policy_calls"] > 3 or row["extra_fee_units"] > 10
           or row["termination"] == "horizon_forced" for row in records):
        raise ArithmeticError("frozen B14 charge or terminal contract changed")
    return records


def policy_factor(legal, selected, positive_mask, target):
    """Symbolic positive probability with E=exp(3); no transcendental call."""
    if selected not in legal:
        raise ValueError("selected action must be legal")
    preferred = 4 if positive_mask else target if target in legal else None
    if preferred is None:
        return {"numerator": 1, "denominator": {"integer": len(legal)}}
    return {"numerator": "E" if selected == preferred else 1,
            "denominator": {"E_plus": len(legal) - 1}}


def grouped_terms(target):
    """Emit positive factor graphs after exact 0/positive count aggregation.

    K0/Kplus are unweighted joint count-gap densities for an overwritten count.
    M0/Mplus_role are final-count-weighted marginals. Their input is either the
    common initial gap or the previous retained gap of the SAME channel.
    """
    if type(target) is not int or target not in range(4):
        raise ValueError("target must be an original channel index")
    terms = []
    for skeleton in terminal_skeletons():
        path = skeleton["refinements"]
        for flags in product((0, 1), repeat=len(path)):
            positive_mask = 0
            last_segment = {}
            kernels, probabilities = [], []
            for i, (action, positive) in enumerate(zip(path, flags)):
                probabilities.append(policy_factor(
                    skeleton["legal_history"][i], action, positive_mask, target))
                segment = i + 1
                argument = last_segment.get(action, "initial")
                revisited = action in path[segment:]
                role = "target" if action == target else "wrong"
                if revisited:
                    kernel = {
                        "family": "joint_count_gap",
                        "count_group": "plus" if positive else "zero",
                        "input_gap": argument,
                        "output_gap_segment": segment,
                        "output_gap_lower": str(EPSILON),
                        "output_gap_upper": GAP_UPPER[i],
                    }
                else:
                    kernel = {
                        "family": "weighted_count_marginal",
                        "weight": ("plus_" + role) if positive else "zero",
                        "input_gap": argument,
                    }
                kernel["channel"] = ACTIONS[action]
                kernels.append(kernel)
                last_segment[action] = segment
                positive_mask &= ~(1 << action)
                if positive:
                    positive_mask |= 1 << action
            if skeleton["termination"] == "paid_stop":
                probabilities.append(policy_factor(
                    skeleton["legal_history"][-1], 4, positive_mask, target))
            terms.append({
                "actions": skeleton["actions"],
                "termination": skeleton["termination"],
                "latest_count_groups_in_refinement_order": flags,
                "policy_factors": probabilities,
                "kernels": kernels,
                "fee_exponential_argument": str(
                    Fraction(7 * skeleton["extra_fee_units"], 1000)),
                "continuous_dimension": skeleton["continuous_dimension"],
            })
    if len(terms) != 129:
        raise ArithmeticError("frozen grouped term count changed")
    return terms


def prospective_cdf_query_plan(level):
    """Count cached CDF INTERVAL requests only, without evaluating any of them.

    The grid is exact and nested: b*j/2**level plus epsilon, 15, and 29.
    This is a work estimate, not a selected integration precision or runtime cap.
    A future adaptive mesh can request fewer rows, but must retain outward bounds.
    """
    if type(level) is not int or not 0 <= level <= 4:
        raise ValueError("only the five prospective planning levels are admitted")
    step = BARRIER / (1 << level)
    points = {EPSILON, Fraction(15), Fraction(29)}
    index = 1
    while index * step < 29:
        point = index * step
        if point > EPSILON:
            points.add(point)
        index += 1
    points = sorted(points)
    c_args, d_args = set(), set()
    for endpoint in points:
        for n in range(8):
            if n == 0 or endpoint <= BARRIER:
                c_args.add(endpoint + n * BARRIER)
                d_args.add(endpoint - n * BARRIER)
            if n >= 1 and endpoint >= BARRIER:
                c_args.add(endpoint + n * BARRIER)
                c_args.add(endpoint + (n - 2) * BARRIER)
    for n in range(8):
        c_args.add(n * BARRIER)
        d_args.add(-n * BARRIER)
    bins_15 = sum(point <= 15 for point in points) - 1
    bins_29 = len(points) - 1
    row = len(c_args) + len(d_args)
    # Initial row and every input bin up to 15 need joint masses. Their marginal
    # CDFs are already cached; only the remaining terminal bins need 16 extras.
    per_prompt = (bins_15 + 1) * row + 16 * (bins_29 - bins_15)
    return {
        "level": level,
        "bins_to_15": bins_15,
        "bins_to_29": bins_29,
        "cached_C_offsets": len(c_args),
        "cached_D_offsets": len(d_args),
        "full_row_CDF_interval_requests": row,
        "per_prompt_CDF_interval_requests_upper": per_prompt,
        "one_16_prompt_grid_requests_upper": 16 * per_prompt,
        "both_grids_requests_upper": 32 * per_prompt,
        "scalar_CDF_endpoint_evaluations_upper_per_prompt": 2 * per_prompt,
        "excludes": ["primitive internal iterations", "other elementary functions",
                     "interval arithmetic", "row-mass optimization", "serialization"],
        "CDF_or_integral_evaluated": False,
        "positive_gain_proved": False,
    }
