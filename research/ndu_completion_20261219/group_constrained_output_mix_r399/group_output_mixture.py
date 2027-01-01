"""Two observable task groups, exact output curves, and a concave portfolio bound.

The inputs describe saved outputs. This module neither calls a model nor averages
network parameters. Validation constraints do not assert population guarantees.
"""
from fractions import Fraction as F
from output_mixture_optimizer import Arithmetic, HIGH, LOW, N, maximize_output_mixture
from saved_output_point import evaluate_at

GROUPS = ("image", "speech")
GROUP_SIZE = 64


def value_at(a, endpoint, amplitude, weight, work):
    linear = work.op("+", work.op("-", endpoint, a), amplitude)
    return work.polynomial((a, linear, -amplitude), weight)


def prepare(old, new, diversity, beta, journal):
    work = Arithmetic(journal)
    if any(type(x) is not tuple or len(x) != N for x in (old, new, diversity)):
        raise ValueError("three exact 128-tuples in image then speech order")
    work.number(beta)
    if not 0 <= beta <= F(1, 2):
        raise ValueError("fixed monotone concave profile beta")
    journal.update(atoms_checked=0, current_atom=None, group_constraints={})
    for index, (a, endpoint, amplitude) in enumerate(zip(old, new, diversity)):
        journal["current_atom"] = index
        for item in (a, endpoint, amplitude):
            work.number(item)
        if not LOW <= a <= HIGH or not LOW <= endpoint <= HIGH or amplitude < 0:
            raise ValueError("supported concave output curve")
        linear = work.op("+", work.op("-", endpoint, a), amplitude)
        if amplitude and 0 < linear < 2 * amplitude:
            vertex = work.op("/", linear, work.op("*", F(2), amplitude))
            if value_at(a, endpoint, amplitude, vertex, work) > HIGH:
                raise ValueError("whole output curve exceeds common support")
        journal["atoms_checked"] += 1
    limits = []
    for group, name in enumerate(GROUPS):
        difference, amplitude = F(0), F(0)
        for index in range(group * GROUP_SIZE, (group + 1) * GROUP_SIZE):
            difference = work.op("+", difference, work.op("-", new[index], old[index]))
            amplitude = work.op("+", amplitude, diversity[index])
        difference = work.op("/", difference, F(GROUP_SIZE))
        amplitude = work.op("/", amplitude, F(GROUP_SIZE))
        linear = work.op("+", difference, amplitude)
        if not amplitude:
            limit = F(1) if difference >= 0 else F(0)
        elif linear <= 0:
            limit = F(0)
        else:
            limit = min(F(1), work.op("/", linear, amplitude))
        limits.append(limit)
        journal["group_constraints"][name] = dict(mean_endpoint_change=difference,
            mean_diversity=amplitude, mean_linear=linear, lower=F(0), upper=limit)
    journal.update(current_atom=None, status="COMPLETE")
    return tuple(limits)


def point(old, new, diversity, beta, weights, limits, journal, constraint_mode="enforce"):
    work = Arithmetic(journal)
    journal.update(values=[], derivatives=[], gradient_intervals=[], group_mean_changes=[],
                   point_value_journal={}, current_atom=None, constraint_mode=constraint_mode)
    if constraint_mode not in ("enforce", "report_only"):
        raise ValueError("explicit group constraint mode")
    if type(weights) is not tuple or len(weights) != 2:
        raise ValueError("two fixed group weights")
    for weight, limit in zip(weights, limits):
        work.number(weight)
        if not 0 <= weight <= limit:
            raise ValueError("group weight inside feasible interval")
    for index, (a, endpoint, amplitude) in enumerate(zip(old, new, diversity)):
        journal["current_atom"] = index
        weight = weights[index // GROUP_SIZE]
        value = value_at(a, endpoint, amplitude, weight, work)
        derivative = work.op("-", work.op("+", work.op("-", endpoint, a), amplitude),
                             work.op("*", work.op("*", F(2), amplitude), weight))
        journal["values"].append(value)
        journal["derivatives"].append(derivative)
    values = tuple(journal["values"])
    result = evaluate_at(values, values, (F(0),) * N, beta, F(0), journal["point_value_journal"])
    journal["value"] = result
    gap = F(0)
    for group, name in enumerate(GROUPS):
        mean_prime, variance_prime, mean_change = F(0), F(0), F(0)
        for index in range(group * GROUP_SIZE, (group + 1) * GROUP_SIZE):
            derivative = journal["derivatives"][index]
            mean_prime = work.op("+", mean_prime, derivative)
            variance_prime = work.op("+", variance_prime,
                work.op("*", work.op("-", values[index], result["mean"]), derivative))
            mean_change = work.op("+", mean_change, work.op("-", values[index], old[index]))
        mean_prime = work.op("/", mean_prime, F(N))
        variance_prime = work.op("/", work.op("*", F(2), variance_prime), F(N))
        mean_change = work.op("/", mean_change, F(GROUP_SIZE))
        if mean_change < 0 and constraint_mode == "enforce":
            raise ArithmeticError("exact group validation constraint")
        journal["group_mean_changes"].append(mean_change)
        risk_prime = work.op("/", work.op("*", beta, variance_prime), F(2))
        quotients = [work.op("/", risk_prime, result[key]) for key in ("root_lower", "root_upper")]
        lower, upper = work.op("-", mean_prime, max(quotients)), work.op("-", mean_prime, min(quotients))
        contribution = max(F(0), work.op("*", -weights[group], lower),
                           work.op("*", work.op("-", limits[group], weights[group]), upper))
        gap = work.op("+", gap, contribution)
        journal["gradient_intervals"].append(dict(group=name, lower=lower, upper=upper,
            mean_prime=mean_prime, variance_prime=variance_prime, gap_upper=contribution))
    optimal_upper = work.op("+", result["upper"], gap)
    journal.update(current_atom=None, optimality_gap_upper=gap, status="COMPLETE")
    return dict(weights=weights, lower=result["lower"], upper=result["upper"], gap_upper=gap,
                optimal_value_upper=optimal_upper, group_mean_changes=tuple(journal["group_mean_changes"]),
                group_constraints_satisfied=all(x >= 0 for x in journal["group_mean_changes"]))


def maximize_group_mixture(old, new, diversity, beta, journal, sweeps=8, tolerance=F(1, 10**10)):
    if type(journal) is not dict or journal:
        raise ValueError("fresh group portfolio journal")
    journal.update(schema="hepta.group-output-mixture.v1", status="STARTED", admission={},
                   coordinates=[], initial_point={}, final_point={}, model_calls=0,
                   optimizer_calls_entered=0, optimizer_calls_returned=0, first_error=None,
                   fees_included=False, parameter_averaging=False, population_improvement_claimed=False)
    try:
        if type(sweeps) is not int or not 1 <= sweeps <= 8 or type(tolerance) is not F or tolerance <= 0:
            raise ValueError("bounded sweeps and positive rational gap target")
        limits = prepare(old, new, diversity, beta, journal["admission"])
        weights = (F(0), F(0))
        current = point(old, new, diversity, beta, weights, limits, journal["initial_point"])
        for sweep in range(sweeps):
            for group, name in enumerate(GROUPS):
                row = dict(sweep=sweep, group=name, before_weights=weights, optimizer={},
                           coordinate_build={}, point={}, status="STARTED")
                journal["coordinates"].append(row)
                if limits[group] == 0:
                    row.update(status="FIXED_ZERO", accepted=False)
                    continue
                work = Arithmetic(row["coordinate_build"])
                left, right, amplitude = [], [], []
                row.update(left=left, right=right, amplitude=amplitude)
                for index, (a, endpoint, curve) in enumerate(zip(old, new, diversity)):
                    if index // GROUP_SIZE == group:
                        left.append(a)
                        right.append(value_at(a, endpoint, curve, limits[group], work))
                        amplitude.append(work.op("*", curve, work.op("*", limits[group], limits[group])))
                    else:
                        fixed = value_at(a, endpoint, curve, weights[index // GROUP_SIZE], work)
                        left.append(fixed)
                        right.append(fixed)
                        amplitude.append(F(0))
                row["coordinate_build"]["status"] = "COMPLETE"
                journal["optimizer_calls_entered"] += 1
                chosen = maximize_output_mixture(tuple(left), tuple(right), tuple(amplitude), beta,
                                                  row["optimizer"], iterations=32, precision=64)
                journal["optimizer_calls_returned"] += 1
                proposal = list(weights)
                proposal[group] = work.op("*", limits[group], chosen["weight"])
                proposal = tuple(proposal)
                candidate = point(old, new, diversity, beta, proposal, limits, row["point"])
                row.update(candidate=candidate, strict_gain_lower=work.op("-", candidate["lower"], current["upper"]))
                row["accepted"] = candidate["lower"] >= current["upper"] and proposal != weights
                if row["accepted"]:
                    weights, current = proposal, candidate
                row.update(status="COMPLETE", after_weights=weights)
            if current["gap_upper"] <= tolerance:
                break
        answer = point(old, new, diversity, beta, weights, limits, journal["final_point"])
        answer.update(limits=limits, requested_gap=tolerance, requested_gap_met=answer["gap_upper"] <= tolerance,
                      selection_scope="fixed validation curves and two group weights")
        journal.update(status="COMPLETE", result=answer)
        return answer
    except BaseException as error:
        journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
        raise
