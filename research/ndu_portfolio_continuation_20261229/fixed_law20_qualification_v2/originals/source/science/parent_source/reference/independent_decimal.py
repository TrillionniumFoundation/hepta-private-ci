"""Independent Decimal diagnostics for the preregistered synthetic qualification only.

This module does not import the optimizer, P256 arithmetic, or implicit inverse.
Its tolerance comparisons are diagnostic; they are not the outward proof.
"""
from decimal import Decimal, FloatOperation, localcontext
from fractions import Fraction

WORDS = ("3f947ae147ae147b", "3f747ae147ae147b", "3fb999999999999a")
ROOT_STEPS = 280
PRECISION = 110


def _recorded(word):
    raw = int(word, 16)
    exponent, fraction = (raw >> 52) & 2047, raw & ((1 << 52) - 1)
    sign = -1 if raw >> 63 else 1
    numerator = sign * ((1 << 52) + fraction)
    power = exponent - 1075
    return Fraction(numerator << power) if power >= 0 else Fraction(numerator, 1 << -power)


def _decimal(value):
    return Decimal(value.numerator) / Decimal(value.denominator)


def _h(value, rho, lam):
    return (1 + rho) * value + lam * (((value.exp() + (-value).exp()) / 2).ln())


def _inverse(target, rho, lam, work, check_deadline):
    lower, upper = Decimal(-4), Decimal(0)
    for _ in range(ROOT_STEPS):
        check_deadline()
        middle = (lower + upper) / 2
        work["h_evaluations"] += 1
        if _h(middle, rho, lam) < target:
            lower = middle
        else:
            upper = middle
    work["roots"] += 1
    return (lower + upper) / 2


def evaluate(problem, mask, weights, check_deadline):
    support = next(s for s in problem.supports if s.mask == mask)
    work = dict(roots=0, h_evaluations=0, leaf_logs=0)
    with localcontext() as context:
        context.prec = PRECISION
        context.traps[FloatOperation] = True
        rho, lam, beta = (_decimal(_recorded(word)) for word in WORDS)
        w = tuple(_decimal(x) for x in weights)
        values, derivatives = [], []
        for index, node in enumerate(problem.nodes):
            check_deadline()
            if hasattr(node, "context"):
                predictions = tuple(_decimal(row[node.outcome])
                                    for row in problem.predictions[node.context])
                q = sum((a * b for a, b in zip(w, predictions)), Decimal(0))
                value = q.ln()
                work["leaf_logs"] += 1
                gradient = tuple(p / q for p in predictions)
            else:
                probabilities = tuple(_decimal(p) for p in node.probabilities)
                child = tuple(values[c] for c in node.children)
                mean = sum((p * y for p, y in zip(probabilities, child)), Decimal(0))
                second = sum((p * y * y for p, y in zip(probabilities, child)), Decimal(0))
                variance = second - mean * mean
                scale = (1 + variance).sqrt()
                target = mean - beta * (scale - 1) - _decimal(support.fees[index])
                value = _inverse(target, rho, lam, work, check_deadline)
                positive, negative = value.exp(), (-value).exp()
                slope = 1 + rho + lam * (positive - negative) / (positive + negative)
                gradient = []
                for model in range(len(w)):
                    dy = tuple(derivatives[c][model] for c in node.children)
                    dmean = sum((p * z for p, z in zip(probabilities, dy)), Decimal(0))
                    dsecond = sum((2 * p * y * z for p, y, z in
                                   zip(probabilities, child, dy)), Decimal(0))
                    dvariance = dsecond - 2 * mean * dmean
                    gradient.append((dmean - beta * dvariance / (2 * scale)) / slope)
                gradient = tuple(gradient)
            values.append(value)
            derivatives.append(gradient)
        check_deadline()
        return dict(value=str(values[-1]), gradient=[str(x) for x in derivatives[-1]],
                    node_values=[str(x) for x in values], work=work)


def analytic_optimum(case_name, check_deadline):
    anchors = {
        "P01_interior": (Fraction(1, 2), Fraction(0)),
        "P02_boundary": (Fraction(3, 4), Fraction(0)),
        "P03_degenerate_tie": (Fraction(1, 2), Fraction(0)),
        "P04_paid_support": (Fraction(1, 2), Fraction(1, 128)),
        "P05_unvisited_upper": (Fraction(1, 2), Fraction(0)),
    }
    q, fee = anchors[case_name]
    work = dict(roots=0, h_evaluations=0, leaf_logs=1)
    with localcontext() as context:
        context.prec = PRECISION
        context.traps[FloatOperation] = True
        rho, lam = (_decimal(_recorded(word)) for word in WORDS[:2])
        value = _inverse(_decimal(q).ln() - _decimal(fee), rho, lam, work, check_deadline)
        check_deadline()
        return dict(value=str(value), work=work)
