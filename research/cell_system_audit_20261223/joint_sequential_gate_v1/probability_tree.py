"""Exact finite null trees and counterexamples; no model or held-out data."""

from fractions import Fraction as F

from reference import Q, encode_observation, update


def ratio(value):
    return [value.numerator, value.denominator]


def null_tree(horizon, k, policy, require):
    levels = [dict(mass=F(0), wealth=F(0), crossed=F(0), nodes=0) for _ in range(horizon + 1)]
    first = [F(0) for _ in levels]
    transitions = 0
    max_drift = None

    def visit(depth, wealth, stopped, mass, path):
        nonlocal transitions, max_drift
        row = levels[depth]
        row["mass"] += mass
        row["wealth"] += mass * F(wealth, Q)
        row["crossed"] += mass * stopped
        row["nodes"] += 1
        if depth == horizon:
            return
        if policy == "fair":
            p = F(1, 2)
            low, high = F(-1), F(1)
        else:
            p = F(1, 4) if path.bit_count() % 2 else F(3, 4)
            scale = F(1) if policy == "predictable" else F(1, 2)
            low, high = (-scale, scale * p / (1 - p)) if p <= F(1, 2) else (-scale * (1 - p) / p, scale)
        require(p * low + (1 - p) * high == 0, "exact predictable null")
        observations = [encode_observation(low), encode_observation(high)]
        require(p * F(observations[0] - Q, Q) + (1 - p) * F(observations[1] - Q, Q) <= 0,
                "downward quantization preserves the null")
        outcomes = []
        for observation in observations:
            if stopped:
                outcomes.append([1, depth + 1, wealth, 1])
            else:
                outcomes.append(update([1, depth, wealth, k, Q, observation, 0, 0]))
                transitions += 1
        drift = p * outcomes[0][2] + (1 - p) * outcomes[1][2] - wealth
        require(drift <= 0, "each actual rounded transition is a supermartingale")
        max_drift = drift if max_drift is None else max(max_drift, drift)
        for bit, probability in enumerate((p, 1 - p)):
            child = outcomes[bit]
            if child[3] and not stopped:
                first[depth + 1] += mass * probability
            visit(depth + 1, child[2], child[3], mass * probability, path * 2 + bit)

    visit(0, Q, 0, F(1), 0)
    for depth, row in enumerate(levels):
        require(row["mass"] == 1 and row["wealth"] <= 1, "full level probability and wealth")
        require(row["crossed"] == sum(first[:depth + 1]) <= F(1, k), "first crossing bound")
        require(row["nodes"] == 1 << depth, "complete binary level")
    return dict(policy=policy, horizon=horizon, k=k,
                enumerated_nodes=sum(row["nodes"] for row in levels),
                nonabsorbed_reference_transitions=transitions,
                max_conditional_wealth_drift_q24=ratio(max_drift),
                first_crossing_probability=ratio(levels[-1]["crossed"]),
                levels=[dict(depth=i, nodes=row["nodes"], probability_mass=ratio(row["mass"]),
                             expected_wealth=ratio(row["wealth"]), crossed=ratio(row["crossed"]),
                             first_crossing_mass=ratio(first[i])) for i, row in enumerate(levels)])


def qualify_probability(require, record):
    trees = []
    for horizon, k, policy in ((16, 2, "fair"), (16, 16, "fair"),
                               (10, 2, "predictable"), (10, 2, "predictable-half")):
        row = null_tree(horizon, k, policy, require)
        record(len(trees), row)
        trees.append(row)
    p = F(*trees[0]["first_crossing_probability"])
    reset_error = 1 - (1 - p) ** 16
    require(reset_error > F(1, 2), "unbudgeted independent restarts exceed single-test error")
    lower = (F(0) + F(1)) / 2
    upper = (F(1) + F(2)) / 2
    require(lower <= 1 < upper, "upward rounding counterexample")
    parent, cost = F(3, 5), F(1, 20)
    children = ((F(2, 5), F(1)), (F(1), F(2, 5)))
    means = [sum(child) / 2 for child in children]
    bad_joint = (children[0][0] + children[1][1]) / 2 - cost
    good_joint = (children[1][0] + children[0][1]) / 2 - cost
    require(all(mean > parent for mean in means) and bad_joint < parent < good_joint,
            "individual means cannot qualify a joint router")
    allocated = sum(F(1, 256) for _ in range(8))
    require(allocated <= F(1, 20), "declared eight-candidate union bound")
    return dict(schema="hepta.joint-sequential.exact-probability.v1", trees=trees,
                reference_only_native_calls=0, model_or_T_C_S_D_E_reads=0,
                reset_counterexample=dict(single_stream_error=ratio(p), independent_restarts=16,
                                          family_error_without_budget=ratio(reset_error),
                                          falsely_reused_single_alpha=[1, 2]),
                upward_rounding_counterexample=dict(previous_q24_units=1,
                    down_rounded_expected_units=ratio(lower), up_rounded_expected_units=ratio(upper)),
                router_counterexample=dict(parent=ratio(parent), child_means=[ratio(x) for x in means],
                    per_run_extra_cost=ratio(cost), bad_joint_gain=ratio(bad_joint-parent),
                    good_joint_gain=ratio(good_joint-parent)),
                example_family_alpha=ratio(allocated))
