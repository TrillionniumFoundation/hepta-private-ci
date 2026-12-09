"""Finite-history actor distillation certificates with exact law evaluation.

Only the actor rows may change. The encoder, generator, legal support, target,
kernel, and recursive preference remain bound to one finite model.
"""

from fractions import Fraction as F
from math import isqrt

from certified_intervals import Interval, log_scalar
from harmonic_grid import require, risk, psd_witness, transform


def square_root_upper(value, bits=192):
    value = F(value)
    require(value >= 0, "Negative square-root argument")
    scale = 1 << bits
    integer = value.numerator * scale * scale // value.denominator
    root = isqrt(integer)
    if F(root * root, scale * scale) < value:
        root += 1
    return F(root, scale)


def validate_policy(model, policy):
    require(set(policy) == set(model.decisions), "Every history needs a legal row")
    for key in model.decisions:
        row = policy[key]
        require(len(row) == len(model.nodes[key]["actions"])
                and all(isinstance(x, F) and x >= 0 for x in row)
                and sum(row) == 1, "Illegal policy row")


def evaluate(model, policy):
    validate_policy(model, policy)
    values, laws, costs, path_costs = {}, {}, {}, {}
    occupancy = {key: F(0) for key in model.nodes}
    occupancy[model.root] = F(1)
    for key in model.order:
        node = model.nodes[key]
        if "output" in node:
            continue
        for pa, action in zip(policy[key], node["actions"], strict=True):
            for child, probability in action["transitions"]:
                occupancy[child] += occupancy[key] * pa * probability
    for key in reversed(model.order):
        node = model.nodes[key]
        if "output" in node:
            values[key] = node["inverse"]
            laws[key] = tuple(F(int(j == node["output"]))
                              for j in range(len(model.outputs)))
            costs[key] = (F(0),) * model.resources
            path_costs[key] = tuple((F(0), F(0)) for _ in range(model.resources))
            continue
        mean, law = F(0), [F(0)] * len(model.outputs)
        cost = [F(0)] * model.resources
        legal_costs = [[] for _ in range(model.resources)]
        for pa, action in zip(policy[key], node["actions"], strict=True):
            for coordinate, amount in enumerate(action["cost"]):
                cost[coordinate] += pa * amount
            for child, probability in action["transitions"]:
                mass = pa * probability
                mean += mass * values[child]
                for j, amount in enumerate(laws[child]):
                    law[j] += mass * amount
                for j, amount in enumerate(costs[child]):
                    cost[j] += mass * amount
                if probability:
                    for j, (lo, hi) in enumerate(path_costs[child]):
                        legal_costs[j].append((action["cost"][j] + lo,
                                              action["cost"][j] + hi))
        values[key] = transform(mean, node["income"], node["beta"])
        laws[key], costs[key] = tuple(law), tuple(cost)
        path_costs[key] = tuple((min(lo for lo, _ in pairs), max(hi for _, hi in pairs))
                               for pairs in legal_costs)
    return {"values": values, "laws": laws, "costs": costs,
            "occupancy": occupancy, "path_costs": path_costs}


def common_envelopes(model):
    """Policy-independent bounds; this API requires one common finite horizon."""
    horizon = max(node["depth"] for node in model.nodes.values())
    require(all(("output" in node) == (node["depth"] == horizon)
                for node in model.nodes.values()), "Pad STOP with an explicit absorbing horizon")
    bounds = [None] * (horizon + 1)
    terminal = [node["inverse"] for node in model.nodes.values() if "output" in node]
    bounds[horizon] = min(terminal), max(terminal)
    lipschitz = [None] * horizon
    for depth in range(horizon - 1, -1, -1):
        lo, hi = bounds[depth + 1]
        nodes = [node for node in model.nodes.values() if node["depth"] == depth]
        bounds[depth] = (
            min(transform(lo, node["income"], node["beta"]) for node in nodes),
            max(transform(hi, node["income"], node["beta"]) for node in nodes),
        )
        lipschitz[depth] = max(node["beta"] /
                               (node["income"] * lo + node["beta"]) ** 2 for node in nodes)
    coefficients, product = [], F(1)
    for depth, constant in enumerate(lipschitz):
        product *= constant
        lo, hi = bounds[depth + 1]
        coefficients.append(product * (hi - lo))
    return bounds, lipschitz, coefficients


def relative_entropy(left, right):
    require(len(left) == len(right), "KL row shape")
    total = Interval(0)
    for p, q in zip(left, right, strict=True):
        if p:
            require(q > 0, "Positive teacher mass has zero student mass: infinite KL")
            total += p * log_scalar(p / q)
    return Interval(max(F(0), total.lo), max(F(0), total.hi))


def transfer_certificate(model, teacher, student, target, gram):
    psd_witness(gram)
    require(all(0 <= x <= 1 for row in gram for x in row), "Bounded kernel required")
    teacher_result, student_result = evaluate(model, teacher), evaluate(model, student)
    bounds, lipschitz, coefficients = common_envelopes(model)
    entropy = [Interval(0) for _ in lipschitz]
    for key in model.decisions:
        mass = teacher_result["occupancy"][key]
        if mass:
            entropy[model.nodes[key]["depth"]] += mass * relative_entropy(teacher[key], student[key])
    total_entropy = sum(entropy, Interval(0))
    leaves = [key for key in model.order if "output" in model.nodes[key]]
    path_entropy = relative_entropy(
        [teacher_result["occupancy"][key] for key in leaves],
        [student_result["occupancy"][key] for key in leaves])
    require(max(path_entropy.lo, total_entropy.lo) <= min(path_entropy.hi, total_entropy.hi),
            "Chain rule enclosures do not overlap")
    total_variation_bound = min(F(1), square_root_upper(total_entropy.hi / 2))
    value_bound = sum(c * min(F(1), square_root_upper(d.hi / 2))
                      for c, d in zip(coefficients, entropy, strict=True))
    root = model.root
    value_bound = min(bounds[0][1] - bounds[0][0], value_bound)
    risk_bound = min(F(2), 4 * total_variation_bound)
    cost_bounds = tuple((hi - lo) * total_variation_bound
                        for lo, hi in teacher_result["path_costs"][root])
    teacher_risk = risk(teacher_result["laws"][root], target, gram)
    student_risk = risk(student_result["laws"][root], target, gram)
    require(abs(student_result["values"][root] - teacher_result["values"][root]) <= value_bound,
            "Harmonic transfer inequality failed")
    require(abs(student_risk - teacher_risk) <= risk_bound, "Risk transfer inequality failed")
    require(all(abs(a - b) <= r for a, b, r in zip(student_result["costs"][root],
                                                  teacher_result["costs"][root], cost_bounds,
                                                  strict=True)), "Cost inequality failed")
    return {
        "model_sha256": model.sha256,
        "bindings": model.bindings,
        "teacher_rows": {key: list(map(str, teacher[key])) for key in model.decisions},
        "student_rows": {key: list(map(str, student[key])) for key in model.decisions},
        "target": list(map(str, target)), "gram": [list(map(str, row)) for row in gram],
        "teacher_inverse": str(teacher_result["values"][root]),
        "student_inverse": str(student_result["values"][root]),
        "teacher_law": list(map(str, teacher_result["laws"][root])),
        "student_law": list(map(str, student_result["laws"][root])),
        "teacher_cost": list(map(str, teacher_result["costs"][root])),
        "student_cost": list(map(str, student_result["costs"][root])),
        "teacher_risk": str(teacher_risk), "student_risk": str(student_risk),
        "per_depth_kl": [entry.record() for entry in entropy],
        "path_kl": path_entropy.record(), "sum_kl": total_entropy.record(),
        "common_inverse_bounds": [list(map(str, pair)) for pair in bounds],
        "lipschitz": list(map(str, lipschitz)), "coefficients": list(map(str, coefficients)),
        "inverse_error_bound": str(value_bound),
        "utility_error_bound": str(value_bound / bounds[0][0] ** 2),
        "risk_error_bound": str(risk_bound), "cost_error_bounds": list(map(str, cost_bounds)),
        "all_exact_error_checks_passed": True,
        "neural_paths": 0, "optimizer_updates": 0,
    }


def representation_projection(model, teacher, representation, action_alignment):
    """Best unconstrained shared actor row, in teacher-occupancy forward KL."""
    validate_policy(model, teacher)
    require(set(representation) == set(model.decisions), "Incomplete representation")
    require(set(action_alignment) == set(model.decisions), "Explicit action alignment required")
    occupancy = evaluate(model, teacher)["occupancy"]
    groups = {}
    for key in model.decisions:
        node = model.nodes[key]
        group = representation[key]
        labels = tuple(action_alignment[key])
        require(len(labels) == len(teacher[key]) and len(set(labels)) == len(labels),
                "Invalid action alignment")
        signature = (node["depth"], labels)
        if group in groups:
            require(groups[group]["depth"] == node["depth"] and
                    groups[group]["action_alignment"] == labels, "Group support mismatch")
        else:
            groups[group] = {"depth": signature[0], "mass": F(0),
                             "action_alignment": labels,
                             "weighted": [F(0)] * len(teacher[key]), "histories": []}
        record = groups[group]
        record["mass"] += occupancy[key]
        record["histories"].append(key)
        for action, p in enumerate(teacher[key]):
            record["weighted"][action] += occupancy[key] * p
    policy, divergence = {}, Interval(0)
    for group, record in groups.items():
        mass = record["mass"]
        n = len(record["weighted"])
        row = tuple(x / mass for x in record["weighted"]) if mass else (F(1, n),) * n
        for key in record["histories"]:
            policy[key] = row
            if occupancy[key]:
                divergence += occupancy[key] * relative_entropy(teacher[key], row)
        record["row"] = list(map(str, row))
        record["mass"] = str(mass)
        record["weighted"] = list(map(str, record["weighted"]))
    return policy, {"groups": groups, "irreducible_kl": divergence.record()}
