"""Post-seal Decimal relations; never an outward-rounding proof or FD."""
from decimal import Decimal, FloatOperation, localcontext
from .q_contract import DECIMAL_TOLERANCE
from .q_points import require, ratio


def _decimal(value):
    return Decimal(value.numerator) / Decimal(value.denominator)


def compare_point(point, reference, problem, checkpoint):
    count = sum(not hasattr(n, "context") for n in problem.nodes)
    leaves = len(problem.nodes) - count
    require(reference["work"] == dict(roots=count, h_evaluations=280 * count,
        leaf_logs=leaves), "INDEPENDENT_REFERENCE_WORK")
    require(len(reference["node_values"]) == len(point["values"])
        and len(reference["gradient"]) == len(point["gradient"]), "REFERENCE_AXES")
    require(reference["value"] == reference["node_values"][-1], "REFERENCE_ROOT")
    comparisons = []
    with localcontext() as ctx:
        ctx.prec = 110
        ctx.traps[FloatOperation] = True
        slack = Decimal(DECIMAL_TOLERANCE)
        for kind, bounds, values in (
            ("node_value", point["values"], reference["node_values"]),
            ("root_gradient", point["gradient"], reference["gradient"])):
            for index, ((lo, hi), text) in enumerate(zip(bounds, values)):
                checkpoint()
                require(type(text) is str, "REFERENCE_DECIMAL_TEXT")
                v = Decimal(text)
                require(v.is_finite() and _decimal(lo) - slack <= v <= _decimal(hi) + slack,
                        "INDEPENDENT_ENCLOSURE_DIAGNOSTIC")
                comparisons.append(dict(kind=kind, index=index, reference=text, passed=True))
    return dict(passed=True, checks=comparisons, tolerance=DECIMAL_TOLERANCE,
                outward_roundoff_proof=False, finite_difference_calls=0)


def compare_anchor(case, result, reference, checkpoint):
    require(reference["work"] == dict(roots=1, h_evaluations=280, leaf_logs=1),
            "ANCHOR_REFERENCE_WORK")
    checkpoint()
    with localcontext() as ctx:
        ctx.prec = 110
        ctx.traps[FloatOperation] = True
        v, slack = Decimal(reference["value"]), Decimal(DECIMAL_TOLERANCE)
        lower, upper = ratio(result["global_lower"]), ratio(result["global_upper"])
        require(v.is_finite() and _decimal(lower) - slack <= v <= _decimal(upper) + slack,
                "ANALYTIC_OPTIMUM_IN_GLOBAL_BOUND")
        if case.name == "P02_boundary":
            require(_decimal(lower) < v - slack, "BOUNDARY_NOT_ALREADY_EXACT")
        if case.name == "P05_unvisited_upper":
            require(upper == 0 and v < -slack, "UNVISITED_UPPER_REMAINS_CONSERVATIVE")
    return dict(passed=True, analytic_case=case.name, value=reference["value"],
                tolerance=DECIMAL_TOLERANCE, outward_roundoff_proof=False)
