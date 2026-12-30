"""Independent Decimal objective; never import the candidate or its derivatives."""
from decimal import Decimal, localcontext
import math

PRECISION = 100
BISECTIONS = 320
MAXIMUM_ROOTS = 512


def decimal(value):
    if type(value) is Decimal:
        return value
    if type(value) is not float or not math.isfinite(value):
        raise ValueError("finite binary64 input or Decimal required")
    return Decimal.from_float(value)


class ReferenceTrace:
    def __init__(self):
        self.roots = []

    def begin(self):
        if len(self.roots) >= MAXIMUM_ROOTS:
            raise RuntimeError("reference root budget exhausted")
        row = dict(status="STARTED", iterations=0)
        self.roots.append(row)
        return row


def backup(y, logits, rate, profile, trace):
    row = trace.begin()
    try:
        with localcontext() as context:
            context.prec = PRECISION
            y, logits = list(map(decimal, y)), list(map(decimal, logits))
            rate = decimal(rate)
            delta, rho, lam, beta, bound = [decimal(profile[k])
                for k in ("delta", "rho", "lam", "beta", "bound")]
            assert len(y) == len(logits) and len(y) > 0
            normalizer = sum(v.exp() for v in logits)
            probabilities = [v.exp() / normalizer for v in logits]
            mean = sum(p * v for p, v in zip(probabilities, y))
            variance = sum(p * (v - mean) ** 2 for p, v in zip(probabilities, y))
            rhs = mean - beta * delta * ((1 + variance / delta).sqrt() - 1) + delta * rate

            def equation(value):
                log_cosh = ((value.exp() + (-value).exp()) / 2).ln()
                return (1 + delta * rho) * value + delta * lam * log_cosh - rhs

            low, high = -bound, Decimal(0)
            assert equation(low) <= Decimal("1e-90") and equation(high) >= Decimal("-1e-90")
            for _ in range(BISECTIONS):
                middle = (low + high) / 2
                if equation(middle) < 0:
                    low = middle
                else:
                    high = middle
                row["iterations"] += 1
            result = (low + high) / 2
            residual = abs(equation(result))
            if residual > Decimal("1e-85"):
                raise ArithmeticError("independent root residual")
            row.update(status="SUCCEEDED", residual=str(residual), atoms=len(y))
            return +result
    except Exception as error:
        row.update(status="FAILED", error_type=type(error).__name__)
        raise


def finite_difference(function, vector):
    with localcontext() as context:
        context.prec = PRECISION
        values = list(map(decimal, vector))
        step = Decimal("1e-20")
        derivatives = []
        for index in range(len(values)):
            plus, minus = list(values), list(values)
            plus[index] += step
            minus[index] -= step
            derivatives.append((function(plus) - function(minus)) / (2 * step))
        return derivatives


def shared_parameter_objective(theta, profile, trace):
    with localcontext() as context:
        context.prec = PRECISION
        t = list(map(decimal, theta))
        d = decimal
        last = backup(
            [d(-0.7) + d(0.1)*t[0], d(-1.1) + d(0.15)*t[1], d(-0.2) - d(0.05)*t[2]],
            [t[0], -t[1], d(0.2)*t[2]], d(-0.01) + d(0.002)*t[2], profile, trace)
        middle = backup([last, d(-0.6) + d(0.08)*t[0]],
            [d(0.1)*t[1], -d(0.2)*t[2]], d(-0.008) + d(0.001)*t[1], profile, trace)
        return backup([middle, d(-0.4) + d(0.05)*t[2]],
            [-d(0.3)*t[0], d(0.25)*t[1]], d(-0.006) + d(0.001)*t[0], profile, trace)
