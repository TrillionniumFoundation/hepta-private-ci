"""Authored exact certificates for truncated-Beta Gaussian rules; no owner authority."""
import hashlib
import json
import math
import time
from fractions import Fraction

SCHEMA = "hepta.truncated-beta-gaussian.interval-candidate.r0"
MAX_N = 33
MAX_BITS = 262144
MAX_EXACT_RESULTS = 2000000
MAX_RECORD_BYTES = 8 * 1024 ** 2
ROOT_BITS = 256
MAX_BISECTIONS_PER_ROOT = 512
WEIGHT_WIDTH = Fraction(1, 1 << 128)
PROJECTION_LIMIT = Fraction(1, 1 << 48)


class Budget:
    def __init__(self, outer_deadline=None):
        if outer_deadline is not None and (
                type(outer_deadline) not in (int, float) or not math.isfinite(outer_deadline)):
            raise ValueError("finite mathematical watchdog deadline required")
        self.started = time.monotonic()
        self.deadline = min(self.started + 90.0,
                            self.started + 90.0 if outer_deadline is None else outer_deadline)
        self.results = self.maximum_bits = 0

    def keep(self, value):
        if type(value) is not Fraction:
            value = Fraction(value)
        self.results += 1
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.maximum_bits = max(self.maximum_bits, bits)
        if bits > MAX_BITS or self.results > MAX_EXACT_RESULTS:
            raise ValueError("exact arithmetic resource cap")
        if self.results % 128 == 0 and time.monotonic() >= self.deadline:
            raise TimeoutError("mathematical watchdog")
        return value

    def add(self, a, b):
        return self.keep(a + b)

    def sub(self, a, b):
        return self.keep(a - b)

    def mul(self, a, b):
        return self.keep(a * b)

    def div(self, a, b):
        if not b:
            raise ValueError("zero exact denominator")
        return self.keep(a / b)


def checked_config(alpha, beta, side, n):
    if any(type(x) is not int or not 1 <= x <= 8 for x in (alpha, beta)):
        raise ValueError("integer Beta shapes in 1..8 required")
    if type(n) is not int or not 1 <= n <= MAX_N:
        raise ValueError("bounded positive node count required")
    if side not in ("lower", "upper") or type(side) is not str:
        raise ValueError("explicit truncated side required")
    return (Fraction(0), Fraction(1, 2)) if side == "lower" else (Fraction(1, 2), Fraction(1))


def moments(alpha, beta, side, n, budget):
    def integral(power):
        u, v = alpha + power, beta
        degree = u + v - 1
        numerator = sum(math.comb(degree, j) for j in range(u))
        if side == "lower":
            numerator = (1 << degree) - numerator
        denominator = (1 << degree) * degree * math.comb(degree - 1, u - 1)
        return budget.keep(Fraction(numerator, denominator))
    scale = integral(0)
    return tuple(budget.div(integral(k), scale) for k in range(2 * n))


def inner(p, q, values, budget):
    total = Fraction()
    for i, a in enumerate(p):
        for j, b in enumerate(q):
            if a and b:
                total = budget.add(total, budget.mul(budget.mul(a, b), values[i + j]))
    return total


def polynomials(values, n, budget):
    polys = [(Fraction(1),)]
    norms = [Fraction(1)]
    alphas, betas = [], []
    for k in range(n):
        p = polys[k]
        a = budget.div(inner((Fraction(),) + p, p, values, budget), norms[k])
        b = Fraction() if k == 0 else budget.div(norms[k], norms[k - 1])
        alphas.append(a)
        betas.append(b)
        prior = () if k == 0 else polys[k - 1]
        following = []
        for j in range(k + 2):
            value = p[j - 1] if j else Fraction()
            if j < len(p):
                value = budget.sub(value, budget.mul(a, p[j]))
            if j < len(prior):
                value = budget.sub(value, budget.mul(b, prior[j]))
            following.append(value)
        if following[-1] != 1:
            raise ArithmeticError("monic recurrence")
        polys.append(tuple(following))
        if k + 1 < n:
            norm = inner(following, following, values, budget)
            if norm <= 0:
                raise ArithmeticError("positive exact Gram norm")
            norms.append(norm)
    return tuple(polys), tuple(norms), tuple(alphas), tuple(betas)


def count_at(x, alphas, betas, budget):
    previous, current = Fraction(), Fraction(1)
    last_sign, variations = 1, 0
    for a, b in zip(alphas, betas):
        following = budget.sub(budget.mul(budget.sub(x, a), current),
                               budget.mul(b, previous))
        previous, current = current, following
        if current:
            sign = 1 if current > 0 else -1
            variations += sign != last_sign
            last_sign = sign
    return len(alphas) - variations, current


def isolate(ordinal, domain, alphas, betas, budget):
    lower, upper = domain
    left_count, right_count = 0, len(alphas)
    for _ in range(MAX_BISECTIONS_PER_ROOT):
        middle = budget.div(budget.add(lower, upper), Fraction(2))
        count, value = count_at(middle, alphas, betas, budget)
        if value == 0 and count == ordinal:
            return middle, middle
        if count >= ordinal:
            upper, right_count = middle, count
        else:
            lower, left_count = middle, count
        if budget.sub(upper, lower) <= Fraction(1, 1 << ROOT_BITS):
            if (left_count, right_count) != (ordinal - 1, ordinal):
                raise ArithmeticError("root interval does not isolate its ordinal")
            return lower, upper
    raise ValueError("root isolation step budget")


def polynomial_interval(coefficients, lower, upper, budget):
    """Positive-domain power bounds; every endpoint is an exact Fraction."""
    lo = hi = Fraction()
    low_power = high_power = Fraction(1)
    for coefficient in coefficients:
        x = budget.mul(coefficient, low_power)
        y = budget.mul(coefficient, high_power)
        lo = budget.add(lo, min(x, y))
        hi = budget.add(hi, max(x, y))
        low_power = budget.mul(low_power, lower)
        high_power = budget.mul(high_power, upper)
    return lo, hi


def product_interval(x, y, budget):
    values = [budget.mul(a, b) for a in x for b in y]
    return min(values), max(values)


def qhex(value):
    return [format(value.numerator, "x"), format(value.denominator, "x")]


def build_rule(alpha, beta, side, n=33, *, outer_deadline=None):
    domain = checked_config(alpha, beta, side, n)
    budget = Budget(outer_deadline)
    values = moments(alpha, beta, side, n, budget)
    polys, norms, alphas, betas = polynomials(values, n, budget)
    if count_at(domain[0], alphas, betas, budget)[0] != 0:
        raise ArithmeticError("left endpoint root count")
    if count_at(domain[1], alphas, betas, budget)[0] != n:
        raise ArithmeticError("right endpoint root count")
    derivative = tuple(budget.mul(Fraction(k), polys[n][k]) for k in range(1, n + 1))
    nodes = []
    last_upper = last_projected = domain[0]
    for ordinal in range(1, n + 1):
        lower, upper = isolate(ordinal, domain, alphas, betas, budget)
        if not domain[0] < lower <= upper < domain[1] or not last_upper < lower:
            raise ArithmeticError("disjoint interior root certificates required")
        last_upper = upper
        denominator = product_interval(
            polynomial_interval(derivative, lower, upper, budget),
            polynomial_interval(polys[n - 1], lower, upper, budget), budget)
        if denominator[0] <= 0:
            raise ArithmeticError("positive weight denominator not certified")
        wlo = budget.div(norms[n - 1], denominator[1])
        whi = budget.div(norms[n - 1], denominator[0])
        if not 0 < wlo <= whi or budget.sub(whi, wlo) > WEIGHT_WIDTH:
            raise ArithmeticError("positive narrow weight interval not certified")
        x = float(budget.div(budget.add(lower, upper), Fraction(2)))
        w = float(budget.div(budget.add(wlo, whi), Fraction(2)))
        if not math.isfinite(x) or not math.isfinite(w) or w <= 0:
            raise ArithmeticError("finite positive F64 projection")
        xf, wf = budget.keep(Fraction.from_float(x)), budget.keep(Fraction.from_float(w))
        if not last_projected < xf < domain[1]:
            raise ArithmeticError("projected node order/support")
        last_projected = xf
        dx = max(abs(budget.sub(xf, lower)), abs(budget.sub(xf, upper)))
        dw = max(abs(budget.sub(wf, wlo)), abs(budget.sub(wf, whi)))
        if max(dx, dw) > PROJECTION_LIMIT:
            raise ArithmeticError("F64 projection error cap")
        nodes.append(dict(ordinal=ordinal, root=[qhex(lower), qhex(upper)],
                          weight=[qhex(wlo), qhex(whi)],
                          f64_node_hex=x.hex(), f64_weight_hex=w.hex(),
                          node_error_bound=qhex(dx), weight_error_bound=qhex(dw)))
    config = dict(alpha=alpha, beta=beta, side=side, nodes=n, root_bits=ROOT_BITS)
    problem_identity = hashlib.sha256(
        json.dumps(config, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    record = dict(schema=SCHEMA, config=config, problem_identity=problem_identity,
                  moments=[qhex(x) for x in values],
                  monic_polynomials=[[qhex(x) for x in p] for p in polys],
                  norms=[qhex(x) for x in norms],
                  jacobi_alpha=[qhex(x) for x in alphas],
                  jacobi_beta=[qhex(x) for x in betas], nodes=nodes,
                  cost=dict(guarded_fraction_results=budget.results,
                            maximum_retained_fraction_bits=budget.maximum_bits,
                            elapsed_before_encoding_seconds=time.monotonic() - budget.started),
                  authority_granted=False, f64_filter_qualified=False,
                  float_weights_renormalized=False)
    encoded = (json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if len(encoded) > MAX_RECORD_BYTES:
        raise ValueError("complete certificate encoding budget")
    if time.monotonic() >= budget.deadline:
        raise TimeoutError("certificate custody watchdog")
    return encoded
