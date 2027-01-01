"""Exact dyadic selection for a fixed finite concave quadratic payoff law.

Real-lift mathematics only: no target loader, model, sqrt, H or filesystem IO.
"""
from dataclasses import dataclass
from fractions import Fraction

MAX_EVENTS = 64
INPUT_BITS = 4096
WORK_BITS = 32768
WORK_OPERATIONS = 100000


class SelectionRefusal(ValueError):
    pass


class RationalWork:
    def __init__(self):
        self.operations = 0
        self.maximum_integer_bits = 0

    def keep(self, value, input_value=False):
        if type(value) is not Fraction:
            raise SelectionRefusal("exact Fraction required")
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        if bits > (INPUT_BITS if input_value else WORK_BITS):
            raise SelectionRefusal("declared rational size exceeded")
        self.maximum_integer_bits = max(self.maximum_integer_bits, bits)
        return value

    def op(self, operator, left, right):
        self.keep(left)
        self.keep(right)
        if self.operations >= WORK_OPERATIONS:
            raise SelectionRefusal("bounded rational work exhausted")
        self.operations += 1
        if operator == "add":
            value = left + right
        elif operator == "sub":
            value = left - right
        elif operator == "mul":
            value = left * right
        elif operator == "div" and right:
            value = left / right
        else:
            raise SelectionRefusal("invalid rational operation")
        return self.keep(value)

    def add(self, x, y):
        return self.op("add", x, y)

    def sub(self, x, y):
        return self.op("sub", x, y)

    def mul(self, x, y):
        return self.op("mul", x, y)

    def div(self, x, y):
        return self.op("div", x, y)

    def square(self, x):
        return self.mul(x, x)

    def horner(self, coefficients, x):
        value = Fraction(0)
        for coefficient in reversed(coefficients):
            value = self.add(self.mul(value, x), coefficient)
        return value


@dataclass(frozen=True)
class QuadraticEvent:
    probability: Fraction
    a: Fraction
    b: Fraction
    c: Fraction


def sign(value):
    return (value > 0) - (value < 0)


class FixedQuadraticLaw:
    """Y_i(t)=c_i+b_i*t-a_i*t*t; fixed law and complete common payoff box."""
    def __init__(self, events, beta, delta, lower, upper, work):
        if type(work) is not RationalWork:
            raise SelectionRefusal("explicit bounded work")
        if (type(events) is not tuple or not 1 <= len(events) <= MAX_EVENTS
                or any(type(e) is not QuadraticEvent for e in events)):
            raise SelectionRefusal("bounded immutable event tuple")
        for value in (beta, delta, lower, upper):
            work.keep(value, input_value=True)
        if beta < 0 or delta <= 0 or lower > upper:
            raise SelectionRefusal("positive delta and ordered complete box")
        if work.mul(beta, work.sub(upper, lower)) > 1:
            raise SelectionRefusal("complete monotone box requires beta*D<=1")
        zero, one, two = Fraction(0), Fraction(1), Fraction(2)
        total = zero
        mu, second = [zero] * 3, [zero] * 5
        max_a, max_gradient = zero, zero
        for event in events:
            for value in (event.probability, event.a, event.b, event.c):
                work.keep(value, input_value=True)
            p, a, b, c = event.probability, event.a, event.b, event.c
            if not zero <= p <= one or a < 0:
                raise SelectionRefusal("probability and pointwise concavity")
            total = work.add(total, p)
            endpoint = work.sub(work.add(c, b), a)
            peak = max(c, endpoint)
            two_a = work.mul(two, a)
            if a > 0 and 0 < b < two_a:
                peak = work.add(c, work.div(work.square(b), work.mul(Fraction(4), a)))
            if min(c, endpoint) < lower or peak > upper:
                raise SelectionRefusal("quadratic leaves the complete payoff box")
            coefficients = (c, b, -a)
            for i in range(3):
                mu[i] = work.add(mu[i], work.mul(p, coefficients[i]))
                for j in range(3):
                    term = work.mul(p, work.mul(coefficients[i], coefficients[j]))
                    second[i+j] = work.add(second[i+j], term)
            max_a = max(max_a, a)
            max_gradient = max(max_gradient, abs(b), abs(work.sub(b, two_a)))
        if total != one:
            raise SelectionRefusal("exact probability normalization")
        variance = list(second)
        for i in range(3):
            for j in range(3):
                variance[i+j] = work.sub(variance[i+j], work.mul(mu[i], mu[j]))
        self.events, self.beta, self.delta = events, beta, delta
        self.lower, self.upper, self.work = lower, upper, work
        self.mu, self.variance = tuple(mu), tuple(variance)
        self.mu_prime = tuple(work.mul(Fraction(i), mu[i]) for i in range(1, 3))
        self.var_prime = tuple(work.mul(Fraction(i), variance[i]) for i in range(1, 5))
        self.smoothness = work.add(work.mul(two, max_a),
                                   work.mul(beta, work.square(max_gradient)))

    def moments(self, t):
        self.work.keep(t)
        if not 0 <= t <= 1:
            raise SelectionRefusal("control in closed unit interval")
        mu = self.work.horner(self.mu, t)
        variance = self.work.horner(self.variance, t)
        if variance < 0:
            raise ArithmeticError("exact variance cannot be negative")
        radical = self.work.add(Fraction(1), self.work.div(variance, self.delta))
        return mu, variance, radical

    def derivative_sign(self, t, journal):
        w = self.work
        _, variance, radical = self.moments(t)
        a = w.horner(self.mu_prime, t)
        b = w.div(w.mul(self.beta, w.horner(self.var_prime, t)), Fraction(2))
        sa, sb = sign(a), sign(b)
        discriminant = None
        if sa == 0:
            result, branch = -sb, "ZERO_MEAN_DERIVATIVE"
        elif sb == 0:
            result, branch = sa, "ZERO_VARIANCE_DERIVATIVE"
        elif sa != sb:
            result, branch = sa, "OPPOSITE_SIGNS"
        else:
            discriminant = w.sub(w.mul(w.square(a), radical), w.square(b))
            result, branch = sa * sign(discriminant), "SAME_SIGN_SQUARED_COMPARISON"
        journal.append(dict(t=t, mu_prime=a, beta_var_prime_over_two=b,
                            variance=variance, radical=radical,
                            discriminant=discriminant, branch=branch, sign=result))
        return result

    def compare(self, left_t, right_t, journal):
        """Sign of F(left_t)-F(right_t), using rational sign-safe squaring."""
        w = self.work
        left_mu, left_var, left_c = self.moments(left_t)
        right_mu, right_var, right_c = self.moments(right_t)
        difference = w.sub(left_mu, right_mu)
        row = dict(left_t=left_t, right_t=right_t, mean_difference=difference,
                   left_variance=left_var, right_variance=right_var,
                   left_radical=left_c, right_radical=right_c)
        if self.beta == 0:
            result = sign(difference)
            row["branch"] = "ZERO_BETA"
        else:
            m = w.div(difference, w.mul(self.beta, self.delta))
            row["scaled_mean_difference"] = m
            if m == 0:
                result = sign(w.sub(right_c, left_c))
                row["branch"] = "ZERO_MEAN_DIFFERENCE"
            else:
                direction = sign(m)
                if direction < 0:
                    m, left_c, right_c = -m, right_c, left_c
                row["sign_symmetry"] = direction
                if left_c <= right_c:
                    result = direction
                    row["branch"] = "POSITIVE_MEAN_AND_FAVORABLE_VARIANCE"
                else:
                    square_m = w.square(m)
                    d = w.sub(w.sub(left_c, right_c), square_m)
                    row["D"] = d
                    if d <= 0:
                        result = direction
                        row["branch"] = "NONPOSITIVE_D"
                    else:
                        discriminant = w.sub(
                            w.mul(w.mul(Fraction(4), square_m), right_c), w.square(d))
                        result = direction * sign(discriminant)
                        row["discriminant"] = discriminant
                        row["branch"] = "POSITIVE_D_SQUARED_COMPARISON"
        row["sign"] = result
        journal.append(row)
        return result


def select_dyadic_control(events, beta, delta, lower, upper, journal, grid_bits=16):
    """Global grid maximizer of the declared exact real law; canonical local tie."""
    if type(journal) is not dict or journal:
        raise SelectionRefusal("fresh caller-retained journal")
    journal.update(status="STARTED", derivative_queries=[], comparisons=[],
                   first_error=None, candidate_returned=False,
                   model_calls=0, H_calls=0, sqrt_calls=0,
                   source_law_is_not_machine_risk_equivalence=True)
    work = RationalWork()
    try:
        if type(grid_bits) is not int or not 0 <= grid_bits <= 16:
            raise SelectionRefusal("bounded explicit dyadic grid")
        law = FixedQuadraticLaw(events, beta, delta, lower, upper, work)
        denominator = 1 << grid_bits
        left, right = 0, denominator
        nearest = None
        while left < right:
            k = (left + right) // 2
            midpoint = Fraction(2*k+1, 2*denominator)
            direction = law.derivative_sign(midpoint, journal["derivative_queries"])
            if direction == 0:
                nearest = k
                break
            if direction > 0:
                left = k+1
            else:
                right = k
        if nearest is None:
            nearest = left
        t = Fraction(nearest, denominator)
        direction = law.derivative_sign(t, journal["derivative_queries"])
        adjacent = min(denominator, max(0, nearest + direction))
        chosen = nearest
        if adjacent != nearest:
            order = law.compare(t, Fraction(adjacent, denominator), journal["comparisons"])
            if order < 0 or order == 0 and adjacent < nearest:
                chosen = adjacent
        if len(journal["derivative_queries"]) > grid_bits+2 or len(journal["comparisons"]) > 1:
            raise ArithmeticError("finite selection count invariant")
        gap = work.div(law.smoothness, Fraction(8*denominator*denominator))
        result = dict(
            grid_index=chosen, grid_denominator=denominator,
            port_weight_numerator=chosen << (16-grid_bits), port_weight_denominator=65536,
            nearest_cell_index=nearest, derivative_query_count=len(journal["derivative_queries"]),
            exact_comparisons=len(journal["comparisons"]), global_declared_grid_optimum=True,
            RHS_continuous_gap_upper=gap, smoothness_upper=law.smoothness,
            H_gap_requires_complete_inverse_domain_lower_bound=True,
            actual_machine_optimum_established=False, learned_actor_or_generalization=False)
        journal.update(status="QUALIFIED_DECLARED_REAL_LAW", result=result,
                       candidate_returned=True, coefficients=dict(mu=law.mu, variance=law.variance))
        return result
    except BaseException as error:
        journal.update(status="FAILED_OR_REFUSED",
                       first_error=dict(type=type(error).__name__, message=str(error)))
        raise
    finally:
        journal["rational_work"] = dict(operations=work.operations,
                                        maximum_integer_bits=work.maximum_integer_bits,
                                        operation_limit=WORK_OPERATIONS, bit_limit=WORK_BITS)
