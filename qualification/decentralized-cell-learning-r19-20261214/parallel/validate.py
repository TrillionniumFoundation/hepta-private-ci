"""Frozen exact finite qualification; no model execution or empirical samples."""

import argparse
import hashlib
import itertools
import json
import platform
import sys
import time
from fractions import Fraction as F
from pathlib import Path

from exact_budget import allocate, verify_allocation


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def exact_json(value):
    if isinstance(value, F):
        return {"numerator": value.numerator, "denominator": value.denominator}
    raise TypeError(type(value).__name__)


def all_set_functions():
    pairs = ((0, 1), (0, 2), (1, 2))
    counts = dict(functions=0, subset_checks=0, marginal_checks=0,
                  tight_subset_bounds=0)
    for values in itertools.product((-1, 0, 1), repeat=8):
        gains = [values[1 << i] - values[0] for i in range(3)]
        bounds = {}
        for i, j in pairs:
            pair_mask = (1 << i) | (1 << j)
            mixed = [values[a | pair_mask] - values[a | (1 << i)]
                     - values[a | (1 << j)] + values[a]
                     for a in range(8) if a & pair_mask == 0]
            bounds[(i, j)] = max(0, -min(mixed))
        for selected in range(1, 8):
            lower = sum(gains[i] for i in range(3) if selected & (1 << i))
            lower -= sum(b for (i, j), b in bounds.items()
                         if selected & (1 << i) and selected & (1 << j))
            actual = values[selected] - values[0]
            require(actual >= lower, ("subset", values, selected, bounds))
            counts["subset_checks"] += 1
            counts["tight_subset_bounds"] += actual == lower
        for i in range(3):
            for a in range(8):
                if a & (1 << i):
                    continue
                loss = sum(bounds[tuple(sorted((i, j)))] for j in range(3)
                           if a & (1 << j))
                actual = values[a | (1 << i)] - values[a]
                require(actual >= gains[i] - loss, ("marginal", values, i, a))
                counts["marginal_checks"] += 1
        counts["functions"] += 1
    require(counts["functions"] == 6561, "function count")
    require(counts["subset_checks"] == 45927, "subset count")
    require(counts["marginal_checks"] == 78732, "marginal count")
    return counts


def flow_and_cuts():
    grid = (F(0), F(1, 2), F(1))
    pairs = ((0, 1), (0, 2), (1, 2))
    counts = dict(systems=0, cut_checks=0, feasible=0,
                  infeasible=0, verified_allocations=0)
    for values in itertools.product(grid, repeat=6):
        capacities = values[:3]
        demands = dict(zip(pairs, values[3:]))
        accepted = True
        for selected in range(1, 8):
            available = sum(capacities[i] for i in range(3)
                            if selected & (1 << i))
            internal = sum(value for (i, j), value in demands.items()
                           if selected & (1 << i) and selected & (1 << j))
            accepted = accepted and internal <= available
            counts["cut_checks"] += 1
        allocation = allocate(capacities, demands)
        require((allocation is not None) == accepted,
                ("flow versus cuts", capacities, demands))
        if allocation is not None:
            require(verify_allocation(capacities, demands, allocation),
                    "independent endpoint allocation verification")
            counts["feasible"] += 1
            counts["verified_allocations"] += 1
        else:
            counts["infeasible"] += 1
        counts["systems"] += 1
    require(counts["systems"] == 729, "budget system count")
    require(counts["cut_checks"] == 5103, "cut count")
    return counts


def counterexamples():
    values = [F(1 + mask.bit_count() - 4 * (mask == 7), 3)
              for mask in range(8)]
    require(all(F(0) <= x <= F(1) for x in values), "bounded utility")
    gains = [values[1 << i] - values[0] for i in range(3)]
    base_pairs = [values[(1 << i) | (1 << j)] - values[1 << i]
                  - values[1 << j] + values[0]
                  for i, j in ((0, 1), (0, 2), (1, 2))]
    require(gains == [F(1, 3)] * 3 and base_pairs == [F(0)] * 3,
            "positive singleton gains and zero base pair differences")
    require(values[7] - values[0] == F(-1, 3), "negative combined gain")

    sequential = [F(0), F(3, 5), F(3, 5), F(1, 5)]
    allocation = {(0, 1): (F(1, 2), F(1, 2))}
    require(verify_allocation([F(3, 5)] * 2, {(0, 1): F(1)}, allocation),
            "batch budget certificate")
    require(sequential[3] - sequential[0] == F(1, 5), "positive batch gain")
    require(sequential[3] - sequential[1] == F(-2, 5),
            "negative second visible increment")

    def first(x, y):
        return (2 * y, y)

    def second(x, y):
        return (x, 2 * x)

    orders = (second(*first(1, 1)), first(*second(1, 1)))
    frozen = (first(1, 1)[0], second(1, 1)[1])
    require(orders == ((2, 4), (4, 2)) and frozen == (2, 2),
            "disjoint writes do not imply commuting reads")
    return dict(higher_order=dict(values=values, singleton_gains=gains,
                                 base_pair_differences=base_pairs,
                                 full_gain=values[7] - values[0]),
                batch_vs_sequential=dict(values=sequential,
                                         batch_gain=F(1, 5),
                                         second_increment=F(-2, 5)),
                noncommuting=dict(orders=orders, frozen_parent=frozen))


def smooth_quadratic():
    hessian = ((2, 1, 0), (1, 2, 1), (0, 1, 2))
    step = F(1, 4)

    def utility(z):
        return sum(z) - sum(z[i] * hessian[i][j] * z[j]
                            for i in range(3) for j in range(3)) / 2

    zero = (F(0),) * 3
    gains = []
    for i in range(3):
        point = tuple(step if j == i else F(0) for j in range(3))
        gains.append(utility(point) - utility(zero))
    bounds = {(i, j): abs(hessian[i][j]) * step * step
              for i, j in ((0, 1), (0, 2), (1, 2))}
    require(gains == [F(3, 16)] * 3, "quadratic individual gains")
    subset_checks = 0
    for selected in range(1, 8):
        point = tuple(step if selected & (1 << i) else F(0) for i in range(3))
        lower = sum(gains[i] for i in range(3) if selected & (1 << i))
        lower -= sum(b for (i, j), b in bounds.items()
                     if selected & (1 << i) and selected & (1 << j))
        require(utility(point) - utility(zero) == lower, "tight quadratic bound")
        subset_checks += 1
    staleness_checks = 0
    for drift in itertools.product((F(-1, 8), F(0), F(1, 8)), repeat=3):
        for i in range(3):
            edited = tuple(drift[j] + (step if j == i else 0) for j in range(3))
            current_gain = utility(edited) - utility(drift)
            error_bound = step * sum(abs(hessian[i][j]) * abs(drift[j])
                                     for j in range(3))
            require(abs(current_gain - gains[i]) <= error_bound,
                    ("staleness", drift, i))
            staleness_checks += 1
    full_gain = utility((step,) * 3) - utility(zero)
    require(full_gain == F(7, 16), "quadratic full gain")
    require(full_gain - F(1, 16) == F(3, 8), "quadratic net lower bound")
    require(staleness_checks == 81, "staleness check count")
    return dict(singleton_gains=gains, interaction_bounds=[
                dict(endpoints=pair, bound=value) for pair, value in bounds.items()],
                full_gain=full_gain, cost=F(1, 16), net_lower_bound=F(3, 8),
                subset_checks=subset_checks, staleness_checks=staleness_checks)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    root = Path(__file__).resolve().parent
    sources = {}
    for name in ("PROTOCOL.md", "THEORY.zh-CN.md", "exact_budget.py", "validate.py"):
        data = (root / name).read_bytes()
        sources[name] = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    result = dict(schema="hepta.r19.parallel-edit-exact-qualification.v1",
                  complete=False, evidence_kind="finite_exact_arithmetic",
                  model_executed=False, empirical_samples=0, sources=sources,
                  environment=dict(python=sys.version, platform=platform.platform()))
    try:
        result["set_functions"] = all_set_functions()
        result["edge_budgets"] = flow_and_cuts()
        result["counterexamples"] = counterexamples()
        result["smooth_quadratic"] = smooth_quadratic()
        result["complete"] = True
    except Exception as error:
        result["error"] = dict(type=type(error).__name__, message=str(error))
        raise
    finally:
        result["cpu_seconds"] = time.process_time() - started_cpu
        result["wall_seconds"] = time.perf_counter() - started_wall
        with args.output.open("x", encoding="utf-8") as stream:
            json.dump(result, stream, indent=2, sort_keys=True, default=exact_json)
            stream.write("\n")
        print(json.dumps(dict(complete=result["complete"], output=str(args.output),
                              cpu_seconds=result["cpu_seconds"],
                              wall_seconds=result["wall_seconds"])), flush=True)


if __name__ == "__main__":
    main()
