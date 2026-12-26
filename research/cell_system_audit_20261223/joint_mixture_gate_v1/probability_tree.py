"""Exact finite null trees and constructive floor-aware power inequalities."""

from fractions import Fraction as F

from reference import Q, observation, update


def ratio(value):
    return [value.numerator, value.denominator]


def null_tree(horizon, k, policy, require):
    levels = [dict(mass=F(0), wealth=F(0), crossed=F(0), nodes=0) for _ in range(horizon + 1)]
    first = [F(0) for _ in levels]
    transitions, max_drift = 0, None

    def visit(depth, wealth, stopped, mass, path):
        nonlocal transitions, max_drift
        row = levels[depth]
        row["mass"] += mass
        row["wealth"] += mass * F(sum(wealth), 8 * Q)
        row["crossed"] += mass * stopped
        row["nodes"] += 1
        if depth == horizon:
            return
        if policy == "fair":
            p, low, high = F(1, 2), F(-1), F(1)
        else:
            p = F(1, 4) if path.bit_count() % 2 else F(3, 4)
            scale = F(1) if policy == "predictable" else F(1, 2)
            low, high = (-scale, scale * p / (1-p)) if p <= F(1, 2) else (-scale * (1-p) / p, scale)
        require(p * low + (1-p) * high == 0, "exact conditional mathematical null")
        encoded = [observation(low), observation(high)]
        require(p * F(encoded[0]-Q, Q) + (1-p) * F(encoded[1]-Q, Q) <= 0,
                "quantization retains the null")
        outcomes = []
        for value in encoded:
            if stopped:
                outcomes.append((wealth, stopped))
            else:
                state = update([1, depth, k, Q, value, 0, 0, 0, *wealth])
                outcomes.append((state[4:], state[3]))
                transitions += 1
        drift = p * sum(outcomes[0][0]) + (1-p) * sum(outcomes[1][0]) - sum(wealth)
        require(drift <= 0, "rounded conditional total wealth is nonincreasing")
        max_drift = drift if max_drift is None else max(max_drift, drift)
        for bit, probability in enumerate((p, 1-p)):
            values, hit = outcomes[bit]
            if hit and not stopped:
                first[depth+1] += mass * probability
            visit(depth+1, values, hit, mass * probability, path*2+bit)

    visit(0, [Q]*8, 0, F(1), 0)
    previous_wealth = F(1)
    for depth, row in enumerate(levels):
        require(row["mass"] == 1 and 0 <= row["wealth"] <= previous_wealth,
                "complete level mass and stopped mixture wealth")
        previous_wealth = row["wealth"]
        require(row["crossed"] == sum(first[:depth+1]) <= F(1, k), "first crossing bound")
        require(row["nodes"] == 1 << depth, "complete binary level")
    return dict(policy=policy, horizon=horizon, k=k,
                enumerated_nodes=sum(row["nodes"] for row in levels),
                nonabsorbed_reference_vector_transitions=transitions,
                max_conditional_total_wealth_drift_q24=ratio(max_drift),
                first_crossing_probability=ratio(levels[-1]["crossed"]),
                levels=[dict(depth=i, nodes=row["nodes"], probability_mass=ratio(row["mass"]),
                             expected_wealth=ratio(row["wealth"]), crossed=ratio(row["crossed"]),
                             first_crossing_mass=ratio(first[i])) for i, row in enumerate(levels)])


def qualify_probability(require, record):
    old_ratio = F(15, 16)**9 * F(5, 4)**2
    new_ratio = F(63, 64)**9 * F(9, 8)**2
    round_loss = sum(F(9, 8)**j for j in range(20))
    guaranteed = F(109, 100)**64 * (Q - F(8000, 9)) + F(8000, 9)
    require(old_ratio < 1 < F(109, 100) < new_ratio, "opposite exact period growth")
    require(round_loss < 80 and guaranteed > 128*Q, "floor-aware 1280-step crossing bound")
    prefixes, value = [], F(1)
    for x in [1, -1]*9 + [1, 1]:
        value *= 1 + F(x, 4)
        prefixes.append(value)
    require(max(prefixes) == F(5, 4) < 2, "single-rate prefixes never reach K>=2")
    trees = []
    for horizon, k, policy in ((14, 2, "fair"), (14, 4, "fair"),
                               (10, 2, "predictable"), (10, 2, "predictable-half")):
        row = null_tree(horizon, k, policy, require)
        record(len(trees), row)
        trees.append(row)
    require(sum(tree["enumerated_nodes"] for tree in trees) == 69628, "frozen tree nodes")
    return dict(schema="hepta.joint-mixture.exact-probability.v1", trees=trees,
                reference_only_native_calls=0, model_or_T_C_S_D_E_reads=0,
                constructive_path=dict(single_period_ratio=ratio(old_ratio),
                    mixture_component_s3_period_ratio=ratio(new_ratio),
                    component_integer_loss_per_period_upper=ratio(round_loss),
                    component_wealth_after64_periods_lower=ratio(guaranteed),
                    single_maximum_unrounded_prefix=ratio(max(prefixes)),
                    maximum_mixture_steps_to_k16=1280,
                    scope="exact deterministic construction, not a sampled performance claim"))
