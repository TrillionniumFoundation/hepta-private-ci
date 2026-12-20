"""Exact finite checks of a separate data-independent sampling allocation.

Uses only rational arithmetic for budgets, integer allocations and objective
comparisons. Floating point is display-only. No models or labels are accessed.
"""

import argparse
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import platform
import time


ROOT_SCALE = 10**12


def validate(weights, costs, budget):
    if not weights or len(weights) != len(costs):
        raise ValueError("nonempty equal-length weights and costs required")
    if any(w < 0 for w in weights) or any(c <= 0 for c in costs) or budget < 0:
        raise ValueError("nonnegative weights/budget and positive costs required")


def root_interval(value):
    scaled = value.numerator * ROOT_SCALE**2
    k = math.isqrt(scaled // value.denominator)
    lower = Fraction(k, ROOT_SCALE)
    upper = (
        lower
        if k * k * value.denominator == scaled
        else lower + Fraction(1, ROOT_SCALE)
    )
    assert lower * lower <= value <= upper * upper
    return lower, upper


def objective(weights, counts):
    if any(w > 0 and n < 1 for w, n in zip(weights, counts)):
        raise ValueError("positive-weight strata need at least one sample")
    return sum((w * w / n for w, n in zip(weights, counts) if w), Fraction())


def spend(costs, counts):
    return sum((c * n for c, n in zip(costs, counts)), Fraction())


def reserve_ceil(weights, costs, budget):
    validate(weights, costs, budget)
    active = [i for i, w in enumerate(weights) if w]
    minimum = sum((costs[i] for i in active), Fraction())
    cap = sum((weights[i] ** 2 for i in active), Fraction())
    if budget < minimum:
        raise ValueError("budget below one sample per positive-weight stratum")
    counts = [int(w > 0) for w in weights]
    if not active or budget == minimum:
        return tuple(counts), cap
    remainder = budget - minimum
    direction = {i: weights[i] / root_interval(costs[i])[1] for i in active}
    normalizer = sum((costs[i] * direction[i] for i in active), Fraction())
    for i in active:
        x = remainder * direction[i] / normalizer
        counts[i] = (x.numerator + x.denominator - 1) // x.denominator
    bound = (
        normalizer
        * sum((weights[i] ** 2 / direction[i] for i in active), Fraction())
        / remainder
    )
    assert spend(costs, counts) < budget
    assert objective(weights, counts) <= min(cap, bound)
    return tuple(counts), min(cap, bound)


def density_fill(weights, costs, budget, initial):
    counts = list(initial)
    remaining = budget - spend(costs, counts)
    while True:
        affordable = [i for i, w in enumerate(weights) if w and costs[i] <= remaining]
        if not affordable:
            return tuple(counts)
        index = max(
            affordable,
            key=lambda i: (
                weights[i] ** 2 / (counts[i] * (counts[i] + 1) * costs[i]),
                -i,
            ),
        )
        counts[index] += 1
        remaining -= costs[index]


def feasible_vectors(weights, costs, budget):
    def visit(index, remaining, prefix):
        if index == len(weights):
            yield tuple(prefix)
            return
        if weights[index] == 0:
            yield from visit(index + 1, remaining, prefix + [0])
            return
        later_minimum = sum(
            (costs[j] for j in range(index + 1, len(weights)) if weights[j]),
            Fraction(),
        )
        maximum = (remaining - later_minimum) // costs[index]
        for n in range(1, maximum + 1):
            yield from visit(index + 1, remaining - n * costs[index], prefix + [n])

    yield from visit(0, budget, [])


def check_case(name, raw_weights, raw_costs, raw_budget, retain_vectors=False):
    weights, costs = tuple(map(Fraction, raw_weights)), tuple(map(Fraction, raw_costs))
    budget = Fraction(raw_budget)
    validate(weights, costs, budget)
    active = [i for i, w in enumerate(weights) if w]
    minimum = sum((costs[i] for i in active), Fraction())
    record = dict(
        name=name,
        weights=list(map(str, weights)),
        costs=list(map(str, costs)),
        budget=str(budget),
        active_strata=active,
        normalized_nonzero_target=sum(weights) == 1,
        minimum_cost=str(minimum),
    )
    if budget < minimum:
        try:
            reserve_ceil(weights, costs, budget)
        except ValueError:
            return dict(record, status="INFEASIBLE_CORRECTLY_REJECTED")
        raise AssertionError("infeasible allocation was accepted")
    vectors = list(feasible_vectors(weights, costs, budget))
    exact_values = {n: objective(weights, n) for n in vectors}
    optimum = min(vectors, key=lambda n: (exact_values[n], spend(costs, n), n))
    best = exact_values[optimum]
    rounded, conservative_bound = reserve_ceil(weights, costs, budget)
    ones = tuple(int(w > 0) for w in weights)
    m = len(active)
    methods = {
        "reserve_ceil": rounded,
        "reserve_ceil_density_fill": density_fill(weights, costs, budget, rounded),
        "density_greedy_from_one": density_fill(weights, costs, budget, ones),
        "equal_sample_floor": tuple(int(budget // minimum) if w else 0 for w in weights)
        if active
        else ones,
        "equal_remaining_cost_after_minimum": tuple(
            1 + int((budget - minimum) // (m * c)) if w else 0
            for w, c in zip(weights, costs)
        ),
        "equal_total_cost_floor": tuple(
            int(budget // (m * c)) if w else 0 for w, c in zip(weights, costs)
        ),
    }
    rows = {}
    for method, counts in methods.items():
        used = spend(costs, counts)
        assert used <= budget and all(type(n) is int and n >= 0 for n in counts)
        assert all(n == 0 for w, n in zip(weights, counts) if w == 0)
        row = dict(counts=counts, cost=str(used), unused_budget=str(budget - used))
        if any(w > 0 and n == 0 for w, n in zip(weights, counts)):
            rows[method] = dict(row, status="INVALID_ZERO_ACTIVE_SAMPLE")
            continue
        value = objective(weights, counts)
        assert value >= best
        rows[method] = dict(
            row,
            status="FEASIBLE",
            objective_exact=str(value),
            objective_float=float(value),
            equals_exact_integer_optimum=value == best,
            objective_ratio_to_integer_optimum=float(value / best) if best else None,
            radius_B1_M3_alpha005_float=math.sqrt(2 * math.log(60) * float(value)),
        )
    assert objective(weights, methods["reserve_ceil_density_fill"]) <= objective(
        weights, rounded
    )
    roots = [root_interval(c) for c in costs]
    lower_s = sum((w * pair[0] for w, pair in zip(weights, roots)), Fraction())
    upper_s = sum((w * pair[1] for w, pair in zip(weights, roots)), Fraction())
    lower_v = lower_s**2 / budget if active else Fraction()
    upper_v = upper_s**2 / budget if active else Fraction()
    assert all(value >= lower_v for value in exact_values.values())
    s_float = math.fsum(float(w) * math.sqrt(float(c)) for w, c in zip(weights, costs))
    enumeration = [dict(counts=n, objective=str(exact_values[n])) for n in vectors]
    record.update(
        status="CHECKED" if active else "TRIVIAL_ZERO_TARGET_NOT_NORMALIZED_RISK",
        methods=rows,
        exact_optimum=dict(
            counts=optimum, cost=str(spend(costs, optimum)), objective=str(best)
        ),
        number_of_optima=sum(value == best for value in exact_values.values()),
        feasible_vector_count=len(vectors),
        enumeration_sha256=hashlib.sha256(
            json.dumps(enumeration, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        conservative_rounding_bound_exact=str(conservative_bound),
        continuous_lower_bound_enclosure=list(map(str, (lower_v, upper_v))),
        continuous_relaxation=dict(
            objective_float=s_float * s_float / float(budget) if active else 0.0,
            counts_float=[
                float(budget) * float(w) / (s_float * math.sqrt(float(c))) if w else 0.0
                for w, c in zip(weights, costs)
            ],
            equal_samples_objective_exact=str(
                sum(w * w for w in weights) * minimum / budget
            )
            if active
            else "0",
            equal_cost_objective_exact=str(
                m * sum(w * w * c for w, c in zip(weights, costs)) / budget
            )
            if active
            else "0",
        ),
    )
    if retain_vectors:
        record["complete_feasible_vectors"] = enumeration
    return record


def run_checks():
    named = [
        ("rounding_can_waste_budget", ("1/2", "1/2"), (1, 1), 4),
        ("unequal_weight_square_cost", ("4/5", "1/5"), (1, 4), 40),
        ("three_strata", ("1/2", "1/3", "1/6"), (1, 4, 9), 40),
        ("zero_weight_expensive_stratum", (0, "1/4", "3/4"), (1000, 1, 4), 25),
        ("rational_costs", ("1/3", "2/3"), ("1/2", "3/2"), "9/2"),
        ("minimum_budget_tiny_weight", ("1/1000", "999/1000"), (1, 5), 6),
        ("zero_target_zero_budget", (0, 0), (2, 9), 0),
        ("below_minimum", ("1/2", "1/2"), (1, 3), 3),
        ("density_greedy_counterexample", ("2/5", "3/5"), (1, 3), 7),
        ("non_square_costs", ("1/2", "1/3", "1/6"), (2, 3, 5), 25),
        ("just_above_minimum", ("1/2", "1/2"), (1, 5), "6001/1000"),
    ]
    cases = [
        check_case(*case, retain_vectors=case[0] == "density_greedy_counterexample")
        for case in named
    ]
    for c1, c2 in itertools.product((1, 2, 3), repeat=2):
        for w1 in (Fraction(1, 4), Fraction(1, 2), Fraction(3, 4)):
            for extra in (0, 1, 3, 6):
                cases.append(
                    check_case(
                        f"grid_c{c1}_{c2}_w{w1}_extra{extra}",
                        (w1, 1 - w1),
                        (c1, c2),
                        c1 + c2 + extra,
                    )
                )
    counter = next(c for c in cases if c["name"] == "density_greedy_counterexample")
    assert counter["methods"]["density_greedy_from_one"]["counts"] == (4, 1)
    assert counter["methods"]["density_greedy_from_one"]["objective_exact"] == "2/5"
    assert counter["exact_optimum"]["counts"] == (1, 2)
    assert counter["exact_optimum"]["objective"] == "17/50"
    invalid = [((1,), (0,), 1), ((1,), (-1,), 1), ((-1,), (1,), 1), ((1,), (1,), -1)]
    for weights, costs, budget in invalid:
        try:
            reserve_ceil(
                tuple(map(Fraction, weights)),
                tuple(map(Fraction, costs)),
                Fraction(budget),
            )
        except ValueError:
            continue
        raise AssertionError("invalid input was accepted")
    checked = [c for c in cases if "methods" in c]
    method_summary = {}
    for method in checked[0]["methods"]:
        feasible = [
            c["methods"][method]
            for c in checked
            if c["methods"][method]["status"] == "FEASIBLE"
        ]
        method_summary[method] = dict(
            feasible_cases=len(feasible),
            exactly_optimal_cases=sum(
                r["equals_exact_integer_optimum"] for r in feasible
            ),
            strictly_suboptimal_cases=sum(
                not r["equals_exact_integer_optimum"] for r in feasible
            ),
        )
    return dict(
        schema="hepta.fresh-gate-allocation-check.v1",
        cases=cases,
        named_case_count=len(named),
        complete_grid_case_count=108,
        case_count=len(cases),
        feasible_vector_count=sum(c.get("feasible_vector_count", 0) for c in cases),
        invalid_input_rejections=len(invalid),
        failed_checks=0,
        method_summary=method_summary,
        naive_ceiling_counterexample=dict(
            weights=["1/2", "1/2"],
            costs=[1, 1],
            budget=3,
            continuous_counts=["3/2", "3/2"],
            ceiling_counts=[2, 2],
            ceiling_cost=4,
        ),
        root_enclosure_scale=ROOT_SCALE,
        arithmetic="Fraction/isqrt exact for all feasibility/objective comparisons; floats are display only",
        cost_scope="Deterministic abstract evaluation work units; not wall time, system total cost, or energy",
        scope="Finite design checks only; no efficacy, sampled-data coverage, or universal discrete-greedy optimality claim",
        training_performed=False,
        labels_generated=False,
        confirmation_seeds_accessed=False,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    report = run_checks()
    report.update(
        wall_seconds=time.perf_counter() - started_wall,
        process_cpu_seconds=time.process_time() - started_cpu,
        python=platform.python_version(),
        script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    )
    cases = report.pop("cases")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        stream.write(
            json.dumps(
                dict(record_type="summary", **report), sort_keys=True, allow_nan=False
            )
            + "\n"
        )
        for case in cases:
            stream.write(
                json.dumps(
                    dict(record_type="case", **case), sort_keys=True, allow_nan=False
                )
                + "\n"
            )
    print(json.dumps(report, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
