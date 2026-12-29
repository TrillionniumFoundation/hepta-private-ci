"""Two fixed comparators, on exactly the same quadratic and constraints."""
from fractions import Fraction as F
from rational import require
from solver import model, objective


def evaluate(problem, ops):
    m = model(problem, ops)
    require(all(x == 0 for x in m["lower"]), "This fixed baseline profile has zero lower bounds")
    lines = []
    for i in range(4):
        top = min(m["upper"][i], ops.div(m["budget"], m["cost"][i]))
        curvature = m["M"][i][i]
        if curvature > 0:
            amplitude = min(top, max(F(), ops.div(m["g"][i], curvature)))
        else:
            amplitude = top if m["g"][i] > 0 else F()
        r = tuple(amplitude if j == i else F() for j in range(4))
        lines.append({"mode": i, "upper_amplitude": top, "amplitude": amplitude,
                      "allocation": r, "value": objective(m, r, ops)})
    single = max(lines, key=lambda x: (x["value"], -x["mode"]))
    capacity = ops.dot(m["cost"], m["upper"])
    if m["budget"] >= capacity:
        level = max(m["upper"]); uniform = m["upper"]
    else:
        level = None; previous = F()
        for high in sorted(set(m["upper"])):
            saturated = tuple(i for i in range(4) if m["upper"][i] <= previous)
            active = tuple(i for i in range(4) if i not in saturated)
            if not active:
                break
            used = ops.dot(tuple(m["cost"][i] for i in saturated), tuple(m["upper"][i] for i in saturated))
            slope = ops.dot(tuple(m["cost"][i] for i in active), (F(1),) * len(active))
            proposed = ops.div(ops.sub(m["budget"], used), slope)
            if previous <= proposed <= high:
                level = proposed; break
            previous = high
        require(level is not None, "Finite capped-uniform level exists")
        uniform = tuple(min(u, level) for u in m["upper"])
    return {"single": single, "single_lines": tuple(lines),
            "uniform": {"level": level, "allocation": uniform, "value": objective(m, uniform, ops)},
            "single_rule": "best of four feasible one-coordinate line optima, idle permitted; ties smallest mode",
            "uniform_rule": "common nonnegative amplitude capped by each upper bound, fills budget or all capacities",
            "arithmetic_operations": ops.count}
