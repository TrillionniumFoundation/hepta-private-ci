"""Qualification-only independent exact enumeration of all small polytope vertices."""
from fractions import Fraction as F
from itertools import product


def number(pair):
    return F(pair[0], pair[1])


def enumerate_vertices(raw):
    """No production admission, grouping, arithmetic wrapper, sorting or LP solver call."""
    rows, cap, budget = raw["contexts"], raw["cap"], number(raw["budget"])
    groups = []
    for i, row in enumerate(rows):
        feature = tuple(number(x) for x in row["visible"])
        matches = [g for g in groups if g["visible"] == feature]
        if matches:
            matches[0]["rows"].append(i)
        else:
            groups.append({"visible": feature, "rows": [i]})
    forced, free = {}, []
    for index, group in enumerate(groups):
        allowed = [name for name in ("stop", "query") if all(
            name in rows[i]["actions"] and rows[i]["actions"][name]["max_work"] <= cap
            for i in group["rows"])]
        group["allowed"] = allowed
        if not allowed:
            return {"status": "no_admissible_shared_action", "groups": groups,
                    "vertex_attempts": 0, "vertices": []}
        if len(allowed) == 1:
            forced[index] = F(allowed[0] == "query")
        else:
            free.append(index)
    if len(free) > 6:
        raise ValueError("The independent vertex oracle is limited to six free coordinates")

    def values(coordinates):
        policy = dict(forced)
        policy.update(zip(free, coordinates))
        a, e, work = F(0), F(0), 0
        for g, group in enumerate(groups):
            q = policy[g]
            for i in group["rows"]:
                row, weight = rows[i], number(rows[i]["weight"])
                for name, p in (("stop", 1-q), ("query", q)):
                    if p == 0:
                        continue
                    action = row["actions"][name]
                    a += weight*p*number(action["ndu"])
                    e += weight*p*number(action["external"])
                    work = max(work, action["max_work"])
        return a, e, work

    n = len(free)
    origin = tuple(F(0) for _ in range(n))
    _, e0, _ = values(origin)
    coefficients = []
    for j in range(n):
        point = list(origin); point[j] = F(1)
        coefficients.append(values(point)[1]-e0)
    candidates, attempts = set(), 0
    for corner in product((F(0), F(1)), repeat=n):
        attempts += 1; candidates.add(corner)
    for j in range(n):
        if coefficients[j] == 0:
            continue
        others = [i for i in range(n) if i != j]
        for choices in product((F(0), F(1)), repeat=n-1):
            attempts += 1
            point = [F(0)]*n
            for i, choice in zip(others, choices):
                point[i] = choice
            point[j] = (budget-e0-sum(coefficients[i]*point[i] for i in others))/coefficients[j]
            if 0 <= point[j] <= 1:
                candidates.add(tuple(point))
    vertices = []
    for point in sorted(candidates):
        a, e, work = values(point)
        vertices.append({"free_q": point, "A": a, "E": e, "max_work": work,
                         "feasible": e <= budget and work <= cap})
    feasible = [v for v in vertices if v["feasible"]]
    return {"status": "optimal" if feasible else "infeasible_moment_budget",
            "groups": groups, "free_groups": free, "forced_q": forced,
            "vertex_attempts": attempts, "vertices": vertices,
            "minimum_A": min((v["A"] for v in feasible), default=None),
            "minimum_E": min(v["E"] for v in vertices)}
