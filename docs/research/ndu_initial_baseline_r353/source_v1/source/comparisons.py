"""Exact endpoint arithmetic for all predeclared candidate-minus-theta0 gains."""
from protocol import ARMS, RADIUS_POWERS, CONTEXTS, pair, wire, classify


def seed_gains(seed, previous, initials, work):
    context_rows, split_rows = [], []
    for arm in ARMS:
        for power in RADIUS_POWERS:
            group = []
            for context in CONTEXTS:
                case_id = "s" + str(seed) + "-" + arm + "-r" + str(power) + "-" + context
                proposal, initial = previous[case_id], initials[context]
                pl, pu = pair(proposal["optimal_value_interval"])
                il, iu = pair(initial["optimal_value_interval"])
                work.hit("initial_context_gain_operands", pl, pu, il, iu)
                low, high = pl - iu, pu - il
                work.hit("initial_context_gain_endpoints", low, high)
                row = {"seed": seed, "arm": arm, "radius_power": power,
                       "context_id": context, "proposal_case_id": case_id,
                       "proposal": proposal, "initial": initial,
                       "optimal_value_gain": wire(low, high),
                       "classification": classify(low, high),
                       "zero_included": low <= 0 <= high,
                       "new_proposal_NN_or_forward": 0,
                       "adopt": False, "physical_costs_calibrated": False}
                context_rows.append(row)
                group.append(row)
            for split, subset in (("train", group[:2]), ("eval", group[2:])):
                endpoints = [pair(row["optimal_value_gain"]) for row in subset]
                work.hit("initial_split_gain_operands", *(v for p in endpoints for v in p))
                low, high = endpoints[0][0] + endpoints[1][0], endpoints[0][1] + endpoints[1][1]
                work.hit("initial_split_gain_endpoints", low, high)
                split_rows.append({"seed": seed, "arm": arm, "radius_power": power,
                                   "split": split, "context_ids": [row["context_id"] for row in subset],
                                   "equal_weight_mean_gain": wire(low, high, 161),
                                   "classification": classify(low, high),
                                   "zero_included": low <= 0 <= high,
                                   "public_eval_already_observed": True,
                                   "all_radii_and_outcomes_retained": True, "adopt": False})
    if len(context_rows) != 32 or len(split_rows) != 16:
        raise ValueError("complete fixed seed gain menu")
    return {"seed": seed, "contexts": context_rows, "splits": split_rows}
