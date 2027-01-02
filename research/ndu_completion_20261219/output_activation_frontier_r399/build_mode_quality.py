"""Complete decoder-activation quality menu from fixed validation curves only."""
from fractions import Fraction as F
from activation_frontier import modes
from group_output_mixture import GROUP_SIZE, maximize_group_mixture, prepare


def build_mode_quality(old, new, diversity, beta, journal):
    if type(journal) is not dict or journal:
        raise ValueError("fresh complete-mode quality journal")
    journal.update(schema="hepta.output-activation-quality-menu.v1", status="STARTED",
                   admission={}, modes=[], calls_entered=0, calls_returned=0,
                   first_error=None, model_calls=0,
                   input_scope="caller must bind these curves to validation before execution")
    try:
        limits = prepare(old, new, diversity, beta, journal["admission"])
        names = modes(limits)
        results = []
        for name in names:
            row = dict(mode=name, status="STARTED", optimizer={})
            journal["modes"].append(row)
            left, right, amplitude = [], [], []
            for index, (a, b, curve) in enumerate(zip(old, new, diversity)):
                kind = name[index // GROUP_SIZE]
                left.append(b if kind == "N" else a)
                right.append(a if kind == "O" else b)
                amplitude.append(curve if kind == "D" else F(0))
            journal["calls_entered"] += 1
            answer = maximize_group_mixture(tuple(left), tuple(right), tuple(amplitude),
                                            beta, row["optimizer"], sweeps=8,
                                            tolerance=F(1, 10**10))
            journal["calls_returned"] += 1
            weights = tuple(F(0) if kind == "O" else F(1) if kind == "N"
                            else answer["weights"][index] for index, kind in enumerate(name))
            if any(not 0 <= weight <= limit for weight, limit in zip(weights, limits)):
                raise ArithmeticError("translated weight outside original constraints")
            result = dict(mode=name, weights=weights, lower=answer["lower"],
                          upper=answer["upper"], optimal_upper=answer["optimal_value_upper"],
                          mode_gap_upper=answer["gap_upper"])
            row.update(status="COMPLETE", result=result)
            results.append(result)
        answer = dict(limits=limits, mode_order=names, rows=tuple(results),
                      source_scope="fixed validation law; no priced or test selection")
        journal.update(status="COMPLETE", result=answer)
        return answer
    except BaseException as error:
        journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
        raise
