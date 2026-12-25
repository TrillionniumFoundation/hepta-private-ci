"""Exact finite laws, threshold and tail references, and a separate flow example."""
from fractions import Fraction as F
from itertools import combinations


def law(rows):
    result = []
    for probability, value in rows:
        assert isinstance(probability, (int, F)) and isinstance(value, (int, F))
        probability, value = F(probability), F(value)
        assert probability >= 0
        if probability:
            result.append((probability, value))
    assert sum((p for p, _ in result), F(0)) == 1
    return tuple(result)


def mean(rows):
    return sum((p * value for p, value in law(rows)), F(0))


def shifted(rows, cost):
    return law((p, value + cost) for p, value in rows)


def mixture(first, second, weight):
    assert F(0) <= weight <= F(1)
    return law([(weight * p, v) for p, v in first]
               + [((1 - weight) * p, v) for p, v in second])


def hinge(rows, eta):
    return sum((p * max(value - eta, F(0)) for p, value in law(rows)), F(0))


def threshold_cvar(rows, alpha):
    rows = law(rows)
    assert F(0) < alpha < F(1)
    candidates = [(eta + hinge(rows, eta) / (1 - alpha), eta)
                  for eta in sorted({value for _, value in rows})]
    return min(candidates)


def upper_tail_cvar(rows, alpha):
    """Independently fill exactly the upper tail mass, including partial atoms."""
    rows = law(rows)
    assert F(0) < alpha < F(1)
    remaining, weighted = 1 - alpha, F(0)
    for probability, value in sorted(rows, key=lambda row: row[1], reverse=True):
        take = min(remaining, probability)
        weighted += take * value
        remaining -= take
        if not remaining:
            break
    assert remaining == 0
    return weighted / (1 - alpha)


def witness_quantile(rows, alpha, eta):
    below = sum((p for p, value in law(rows) if value < eta), F(0))
    through = sum((p for p, value in law(rows) if value <= eta), F(0))
    return below <= alpha <= through


def paid_parts(cost):
    assert cost >= 0
    return {"root_planning": cost / 4, "branch_planning_dispatch": cost / 4,
            "stop_submission": cost / 2}


def replanning_example(cost):
    first = shifted(law([(1, 1)]), cost)
    safe = shifted(law([(1, F(3, 4))]), cost)
    risky = shifted(law([(F(3, 4), 0), (F(1, 4), 2)]), cost)
    return {"A": first, "safe": safe, "risky": risky,
            "committed": mixture(first, safe, F(1, 2)),
            "replanned": mixture(first, risky, F(1, 2)),
            "fees": paid_parts(cost)}


def terminal_atoms(cost, left_probability, right_probability):
    """Full terminal histories; probabilities may be zero, no paths are sampled."""
    assert 0 <= left_probability <= 1 and 0 <= right_probability <= 1
    atoms = []
    for branch, choose, risky_loss, quality in [
        ("L", left_probability, F(2), F(3)),
        ("R", right_probability, F(1), F(2)),
    ]:
        for selected, conditional in [(False, 1 - choose), (True, choose)]:
            badness = risky_loss if selected else F(0)
            score = quality if selected else F(0)
            parts = paid_parts(cost)
            paid = sum(parts.values(), F(0))
            atoms.append({"branch": branch, "action": "risky" if selected else "safe",
                          "probability": F(1, 2) * conditional, "fees": parts,
                          "paid": paid, "loss": badness + paid,
                          "utility": score - paid})
    return atoms


def atom_mean(atoms, key):
    return sum((row["probability"] * row[key] for row in atoms), F(0))


def atom_hinge(atoms, eta):
    return sum((row["probability"] * max(row["loss"] - eta, F(0))
                for row in atoms), F(0))


def deterministic_points(cost):
    points = []
    for left, right in [(F(0), F(0)), (F(0), F(1)), (F(1), F(0)), (F(1), F(1))]:
        atoms = terminal_atoms(cost, left, right)
        points.append({"left": left, "right": right, "atoms": atoms,
                       "risk": atom_hinge(atoms, cost),
                       "value": atom_mean(atoms, "utility")})
    return points


def policy_lp(points, budget):
    """All feasible pure points and pair/constraint intersections, no DP call."""
    options = []
    for index, point in enumerate(points):
        if point["risk"] <= budget:
            weights = tuple(F(int(j == index)) for j in range(len(points)))
            options.append({"value": point["value"], "weights": weights})
    for i, j in combinations(range(len(points)), 2):
        first, second = points[i], points[j]
        if first["risk"] == second["risk"]:
            continue
        weight = (budget - second["risk"]) / (first["risk"] - second["risk"])
        if 0 <= weight <= 1:
            weights = tuple(weight if k == i else 1 - weight if k == j else F(0)
                            for k in range(len(points)))
            options.append({"value": weight * first["value"] + (1 - weight) * second["value"],
                            "weights": weights})
    assert options
    return max(options, key=lambda item: (item["value"], item["weights"]))


def policy_dual(points, budget):
    slopes = {F(0)}
    for first, second in combinations(points, 2):
        if first["risk"] != second["risk"]:
            slope = (first["value"] - second["value"]) / (first["risk"] - second["risk"])
            if slope >= 0:
                slopes.add(slope)
    return min((slope * budget + max(p["value"] - slope * p["risk"] for p in points),
                slope) for slope in slopes)


def budget_bellman(cost, budget):
    """Optimize child risk allocations using the two child frontiers."""
    assert budget >= 0
    right_candidates = {max(F(0), min(F(1), r))
                        for r in [F(0), F(1), 2 * budget, 2 * budget - 2]}
    choices = []
    for right in right_candidates:
        if right > 2 * budget:
            continue
        left = min(F(2), 2 * budget - right)
        value = F(1, 2) * (F(3, 2) * left + 2 * right) - cost
        choices.append((value, left, right))
    value, left, right = max(choices)
    return {"value": value, "z_left": left, "z_right": right,
            "left_probability": left / 2, "right_probability": right}


def closed_value(cost, budget):
    if budget <= F(1, 2):
        return 2 * budget - cost
    if budget <= F(3, 2):
        return F(3, 2) * budget + F(1, 4) - cost
    return F(5, 2) - cost


def lottery_atoms(points, weights):
    result = []
    for index, (point, weight) in enumerate(zip(points, weights, strict=True)):
        for atom in point["atoms"]:
            row = dict(atom)
            row["mode"] = index
            row["probability"] = weight * row["probability"]
            result.append(row)
    return result


def harmonic(values, weights):
    assert all(value > 0 for value in values)
    assert sum(weights, F(0)) == 1 and all(weight >= 0 for weight in weights)
    return 1 / sum((weight / value for weight, value in zip(weights, values, strict=True)), F(0))
