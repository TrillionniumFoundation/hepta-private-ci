"""Exact cost halfspaces for a validated fixed-utility H/M witness."""

from fractions import Fraction as F
import json

import integer_odds as core


SCHEMA = "hepta.integer-odds-cost-region.v1"
CORE_SHA256 = "ebe5b2d5c9a2326a1ce05cd688f89334099a8c0adf53fa246d421981fefe46e0"


def _region(head_text, limits):
    loaded = core.load_head(head_text, limits)
    budget = core.Budget(limits)
    budget.counts.update(dict(loaded.stats))
    body = json.loads(head_text)
    cache = body["cache"]
    core.require(cache["I"], "nonempty cached interior required")
    core.require(body["task"]["utilities"] == cache["source_task"]["utilities"], "fixed source utilities required")
    model = core.Model(body["task"], budget)
    indices, channels = cache["I"], len(model.steps)
    H = [[budget.read(x) for x in row] for row in cache["H"]]
    M = [[budget.read(x) for x in row] for row in cache["M"]]
    boundary = [model.stop(k) for k in cache["Z"]]
    locations = {k: i for i, k in enumerate(cache["S"])}
    values = {}

    def affine_value(k):
        if k not in values:
            if k in locations:
                i = locations[k]
                values[k] = [budget.dot(H[i], boundary)] + [budget.sub(0, x) for x in M[i]]
            else:
                values[k] = [model.stop(k)] + [F(0)] * channels
        return values[k]

    terms, public = [], []

    def add_constraint(identifier, kind, coefficients, strict=False, **labels):
        terms.append((identifier, coefficients, strict))
        public.append(dict(id=identifier, kind=kind, relation=">" if strict else ">=",
                           constant=core.ratio(coefficients[0]),
                           coefficients=list(map(core.ratio, coefficients[1:])), **labels))

    witness = dict(zip(indices, cache["policy"]))
    for k in indices:
        value, terminal = affine_value(k), model.terminal(k)
        selected = terminal.index(max(terminal)) if witness[k] < 0 else len(terminal) + witness[k]
        actions = [[x] + [F(0)] * channels for x in terminal]
        for j in range(channels):
            transitions = model.transitions(k, j)
            q = [budget.dot([chance for _, chance in transitions],
                            [affine_value(to)[column] for to, _ in transitions])
                 for column in range(channels + 1)]
            q[j + 1] = budget.sub(q[j + 1], 1)
            actions.append(q)
        for action, q in enumerate(actions):
            coefficients = [budget.sub(a, b) for a, b in zip(value, q)]
            if action == selected:
                core.require(all(x == 0 for x in coefficients), "symbolic witness equality")
            add_constraint(f"bellman:{k}:{action}", "bellman", coefficients,
                           index=k, action=action, witness_action=action == selected)

    maxima = [max(u[h] for u in model.utilities) for h in (0, 1)]
    outside = []
    for k in (indices[0] - 1, indices[-1] + 1):
        belief = model.posterior(k)
        perfect = budget.dot([belief, budget.sub(1, belief)], maxima)
        advantage = budget.sub(perfect, model.stop(k))
        outside.append(dict(index=k, belief=core.ratio(belief), advantage=core.ratio(advantage)))
    delta = max(budget.read(x["advantage"]) for x in outside)
    core.require(delta > 0, "positive exterior advantage")
    for j in range(channels):
        coefficient = [F(0)] * (channels + 1)
        coefficient[j + 1] = F(1)
        add_constraint(f"positive_cost:{j}", "positive_cost", list(coefficient), True, channel=j)
        coefficient[0] = budget.sub(0, delta)
        add_constraint(f"envelope:{j}", "envelope", coefficient, channel=j)
    for identifier, coefficients, strict in terms:
        value = budget.add(coefficients[0], budget.dot(coefficients[1:], model.costs))
        core.require(value > 0 if strict else value >= 0, "current head outside derived region: " + identifier)
    result = dict(schema=SCHEMA, head_id=loaded.identity, core_expected_sha256=CORE_SHA256,
                  integer_grid=body["integer_grid"], source_I=indices,
                  witness_policy=cache["policy"], current_costs=body["task"]["costs"],
                  utilities=body["task"]["utilities"], exterior_points=outside,
                  envelope_threshold=core.ratio(delta), halfspaces=public,
                  meaning="constant + coefficients dot costs satisfies relation 0",
                  scope="fixed utilities and law; full cached-interior Bellman plus envelope inclusion",
                  input_representation="runtime rational and resource limits remain separate")
    return result, budget, terms, model.costs


def _finish(result, budget):
    core.require(budget.counts["linear_solves"] == 0 and
                 budget.counts["policy_evaluations"] == 0 and
                 budget.counts["cache_generations"] == 0, "unexpected solver activity")
    result["stats"] = budget.counts.copy()
    core.require(len(core.canonical(result)) <= budget.limits["head_bytes"], "region byte budget")
    return result


def cost_halfspaces(head_text, limits=None):
    result, budget, _, _ = _region(head_text, limits)
    return _finish(result, budget)


def coordinate_interval(head_text, channel, other_costs=None, limits=None):
    result, budget, terms, current = _region(head_text, limits)
    core.require(type(channel) is int and 0 <= channel < len(current), "channel")
    expected = {str(j) for j in range(len(current)) if j != channel}
    if other_costs is None:
        other_costs = {str(j): core.ratio(current[j]) for j in range(len(current)) if j != channel}
    core.require(type(other_costs) is dict and set(other_costs) == expected, "fixed-other-cost keys")
    fixed = {int(j): budget.read(value, True) for j, value in other_costs.items()}
    core.require(all(value > 0 for value in fixed.values()), "positive fixed costs")
    lower, upper, lower_closed, upper_closed = None, None, False, False
    lower_ids, upper_ids, infeasible, always_tight = [], [], [], []
    for identifier, coefficients, strict in terms:
        offset = coefficients[0]
        for j, value in fixed.items():
            offset = budget.add(offset, budget.mul(coefficients[j + 1], value))
        slope = coefficients[channel + 1]
        if slope == 0:
            if offset < 0 or (strict and offset == 0):
                infeasible.append(identifier)
            elif offset == 0:
                always_tight.append(identifier)
            continue
        endpoint = budget.div(budget.sub(0, offset), slope)
        if slope > 0:
            if lower is None or endpoint > lower:
                lower, lower_closed, lower_ids = endpoint, not strict, [identifier]
            elif endpoint == lower:
                lower_closed = lower_closed and not strict
                lower_ids.append(identifier)
        else:
            if upper is None or endpoint < upper:
                upper, upper_closed, upper_ids = endpoint, not strict, [identifier]
            elif endpoint == upper:
                upper_closed = upper_closed and not strict
                upper_ids.append(identifier)
    crossed = lower is not None and upper is not None and (
        lower > upper or (lower == upper and not (lower_closed and upper_closed)))
    result["section"] = dict(channel=channel, fixed_other_costs=dict(other_costs),
                             empty=bool(infeasible or crossed),
                             lower=None if lower is None else core.ratio(lower),
                             upper=None if upper is None else core.ratio(upper),
                             lower_closed=lower_closed, upper_closed=upper_closed,
                             binding_lower=lower_ids, binding_upper=upper_ids,
                             infeasible_fixed_constraints=infeasible,
                             always_tight=always_tight)
    return _finish(result, budget)
