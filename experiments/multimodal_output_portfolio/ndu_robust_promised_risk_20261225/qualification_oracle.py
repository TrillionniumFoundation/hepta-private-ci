"""Full endpoint assignments and root-to-terminal atoms; no robust backup calls."""
from fractions import Fraction as F
from itertools import product
from frozen_reference import driver


def action(spec, name, action_id):
    return next(row for row in spec["nodes"][name] if row["id"] == action_id)


def plans(spec, name=None):
    name = spec["root"] if name is None else name
    result = []
    for row in spec["nodes"][name]:
        if row["kind"] == "stop":
            result.append((row["id"], ()))
        else:
            options = [((None,) if child is None else plans(spec, child)) for child in row["children"]]
            result.extend((row["id"], children) for children in product(*options))
    return tuple(result)


def layout(spec, plan):
    branches, leaves = [], []

    def walk(name, selected, path, work):
        row = action(spec, name, selected[0])
        work += row["work"]
        if row["kind"] == "stop":
            leaves.append((name, row, path, work))
            return
        branches.append((name, row))
        for bit, child in enumerate(selected[1]):
            if child is not None:
                walk(row["children"][bit], child, path+((name, bit, row["factors"][bit]),), work)
    walk(spec["root"], plan, (), 0)
    return branches, leaves


def endpoint_oracle(spec, plan):
    branches, leaves = layout(spec, plan)
    keys = [("p", name) for name, _ in branches]+[("m", name) for name, _, _, _ in leaves]
    options = [tuple(sorted({row["lower"], row["upper"]})) for _, row in branches]
    options += [tuple(sorted({row["lower"], row["upper"]})) for _, row, _, _ in leaves]
    maximum, minimum, witness, work_max, count = None, None, None, 0, 0
    for values in product(*options):
        assigned = dict(zip(keys, values))
        total, total_mass = F(0), F(0)
        for name, _, path, work in leaves:
            mass, fee = F(1), F(1)
            for ancestor, bit, factor in path:
                plus = assigned[("p", ancestor)]
                mass *= plus if bit else 1-plus
                fee *= factor
            total_mass += mass
            total += mass*fee*assigned[("m", name)]
            if mass > 0:
                work_max = max(work_max, work)
        assert total_mass == 1
        count += 1
        if maximum is None or total > maximum:
            maximum, witness = total, tuple((kind, name, str(assigned[(kind, name)])) for kind, name in keys)
        minimum = total if minimum is None else min(minimum, total)
    return {"upper": maximum, "lower": minimum, "max_work": work_max,
            "endpoint_assignments": count, "worst_law": witness}


def nominal_utility(spec, plan, name=None):
    name = spec["root"] if name is None else name
    row = action(spec, name, plan[0])
    if row["kind"] == "stop":
        return row["utility"]
    values = tuple(None if weight == 0 else nominal_utility(spec, child, row["children"][bit])
                   for bit, (weight, child) in enumerate(zip((1-row["nominal"], row["nominal"]), plan[1])))
    step = driver.implicit_bernoulli(values, row["nominal"],
        driver.coefficients_from_features(row["features"]), driver.REFERENCE_BOX)
    return step.value-row["fee"]
