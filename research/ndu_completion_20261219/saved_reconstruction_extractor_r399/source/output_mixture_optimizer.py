"""Exact concave search over two saved reconstruction outputs on one 128-atom law."""
from fractions import Fraction as F
from math import isqrt

N = 128
LOW, HIGH = F(-9, 4), F(-1, 4)
BITS, OPERATIONS = 8192, 20000


class Arithmetic:
    def __init__(self, journal):
        if type(journal) is not dict or journal:
            raise ValueError("fresh journal required")
        self.journal = journal
        journal.update(status="STARTED", phase="inputs", current_index=None,
                       operations=0, maximum_bits=0, square_root_calls=0,
                       square_root_returns=0, current_operation=None,
                       last_completed_operation=None, search=[], first_error=None, model_calls=0)

    def number(self, value):
        if type(value) is not F:
            raise TypeError("exact Fraction required")
        bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
        self.journal["maximum_bits"] = max(self.journal["maximum_bits"], bits)
        if bits > BITS:
            raise ValueError("fraction bit budget exceeded")
        return value

    def op(self, kind, left, right):
        current = dict(kind=kind, stage="left_admission", left=None, right=None)
        self.journal["current_operation"] = current
        self.number(left)
        current.update(left=left, stage="right_admission")
        self.number(right)
        current.update(right=right, stage="calculation")
        self.journal["operations"] += 1
        if self.journal["operations"] > OPERATIONS:
            raise ValueError("arithmetic operation budget exceeded")
        if kind == "+":
            out = left + right
        elif kind == "-":
            out = left - right
        elif kind == "*":
            out = left * right
        elif kind == "/":
            out = left / right
        else:
            raise ValueError("arithmetic operation")
        current["stage"] = "result_admission"
        self.number(out)
        self.journal["last_completed_operation"] = dict(kind=kind, value=out)
        self.journal["current_operation"] = None
        return out

    def polynomial(self, coefficients, point):
        out = F(0)
        for value in reversed(coefficients):
            out = self.op("+", self.op("*", out, point), value)
        return out


def sign(value):
    return (value > 0) - (value < 0)


def maximize_output_mixture(old, new, diversity, beta, journal, iterations=32, precision=64):
    """Optimize the exact-real interpretation of a fixed observed output dictionary.

    Component y(w)=old+(new-old+A)*w-A*w*w must stay in the declared box.
    beta*2<=1 gives concavity. Actual provenance, costs, rounded output mixing
    and deployment generalization remain separate from this finite-law calculation.
    """
    work = Arithmetic(journal)
    try:
        if any(type(v) is not tuple or len(v) != N for v in (old, new, diversity)):
            raise ValueError("three exact 128-tuples required")
        work.number(beta)
        if not F(0) <= beta <= F(1, 2):
            raise ValueError("beta times support diameter must not exceed one")
        if type(iterations) is not int or not 1 <= iterations <= 48:
            raise ValueError("search iteration bound")
        if type(precision) is not int or not 8 <= precision <= 80:
            raise ValueError("root precision bound")
        mean, second = [F(0)] * 3, [F(0)] * 5
        speed = F(0)
        journal["input_accumulator"] = dict(mean_sums=mean, second_sums=second,
                                            speed=speed, completed_atoms=0)
        for index, (a, endpoint, amplitude) in enumerate(zip(old, new, diversity)):
            journal["current_index"] = index
            journal["current_input"] = {}
            for field, value in (("old", a), ("new", endpoint), ("diversity", amplitude)):
                journal["current_input_field"] = field
                work.number(value)
                journal["current_input"][field] = value
            if not LOW <= a <= HIGH or not LOW <= endpoint <= HIGH or amplitude < 0:
                raise ValueError("endpoint support or nonnegative diversity")
            difference = work.op("-", endpoint, a)
            linear = work.op("+", difference, amplitude)
            coefficients = (a, linear, -amplitude)
            if amplitude > 0 and 0 < linear < 2 * amplitude:
                vertex = work.op("/", linear, work.op("*", F(2), amplitude))
                if work.polynomial(coefficients, vertex) > HIGH:
                    raise ValueError("interior reconstruction support")
            speed = max(speed, work.op("+", abs(difference), amplitude))
            journal["input_accumulator"]["speed"] = speed
            for j in range(3):
                mean[j] = work.op("+", mean[j], coefficients[j])
                for k in range(3):
                    second[j + k] = work.op("+", second[j + k],
                                            work.op("*", coefficients[j], coefficients[k]))
            journal["input_accumulator"]["completed_atoms"] = index + 1
        normalized_mean, variance, dm, dv = [], [], [], []
        journal["moment_completion"] = dict(mean=normalized_mean, variance=variance, dm=dm, dv=dv)
        for x in mean:
            normalized_mean.append(work.op("/", x, F(N)))
        mean = tuple(normalized_mean)
        for x in second:
            variance.append(work.op("/", x, F(N)))
        for j in range(3):
            for k in range(3):
                variance[j + k] = work.op("-", variance[j + k], work.op("*", mean[j], mean[k]))
        variance = tuple(variance)
        for i in range(1, 3):
            dm.append(work.op("*", F(i), mean[i]))
        for i in range(1, 5):
            dv.append(work.op("*", F(i), variance[i]))
        journal.update(phase="search", current_index=None,
                       mean_coefficients=mean, variance_coefficients=variance, derivatives=[])

        def derivative_sign(point):
            row = dict(point=point, status="STARTED")
            journal["derivatives"].append(row)
            h = work.polynomial(dm, point)
            row["mean_prime"] = h
            var_prime = work.polynomial(dv, point)
            row["variance_prime"] = var_prime
            weighted = work.op("*", beta, var_prime)
            row["weighted_variance_prime"] = weighted
            k = work.op("/", weighted, F(2))
            row["risk_term"] = k
            s = work.op("+", F(1), work.polynomial(variance, point))
            row["root_squared"] = s
            if s < 1:
                raise ArithmeticError("negative exact variance")
            if h == 0:
                direction = -sign(k)
            elif k == 0 or sign(h) != sign(k):
                direction = sign(h)
            else:
                squared = work.op("-", work.op("*", work.op("*", h, h), s), work.op("*", k, k))
                row["squared_comparison"] = squared
                direction = sign(h) * sign(squared)
            row.update(status="COMPLETE", direction=direction)
            return direction

        left, right = F(0), F(1)
        journal["search_bracket"] = [left, right]
        dleft, dright = derivative_sign(left), derivative_sign(right)
        if dleft <= 0:
            right = left
        elif dright >= 0:
            left = right
        else:
            for step in range(iterations):
                middle = work.op("/", work.op("+", left, right), F(2))
                direction = derivative_sign(middle)
                journal["search"].append(dict(step=step, left=left, right=right,
                                              point=middle, derivative_sign=direction))
                if direction == 0:
                    left = right = middle
                    break
                if direction > 0:
                    left = middle
                else:
                    right = middle
                journal["search_bracket"] = [left, right]
        journal["search_bracket"] = [left, right]
        chosen = work.op("/", work.op("+", left, right), F(2))

        def value_interval(name, point):
            row = dict(point=point, status="STARTED")
            journal["current_value"] = dict(name=name, row=row)
            mean_value = work.polynomial(mean, point)
            row["mean"] = mean_value
            var = work.polynomial(variance, point)
            row["variance"] = var
            if var < 0:
                raise ArithmeticError("negative exact variance")
            target = work.op("+", F(1), var)
            scale = 1 << precision
            scaled = target.numerator * scale * scale
            witness = dict(target=target, scale=scale, scaled_numerator=scaled,
                           operand=scaled // target.denominator, root_returned=False)
            row["root_witness"] = witness
            journal["square_root_calls"] += 1
            integer = isqrt(witness["operand"])
            journal["square_root_returns"] += 1
            witness.update(root_returned=True, floor=integer)
            exact = integer * integer * target.denominator == scaled
            witness["exact_square"] = exact
            lower_root = F(integer, scale)
            upper_root = lower_root if exact else F(integer + 1, scale)
            row.update(root_lower=lower_root, root_upper=upper_root)
            lower = work.op("-", mean_value, work.op("*", beta, work.op("-", upper_root, F(1))))
            row["lower"] = lower
            upper = work.op("-", mean_value, work.op("*", beta, work.op("-", lower_root, F(1))))
            row.update(upper=upper, status="COMPLETE")
            journal["current_value"] = None
            return row

        journal["phase"] = "value_intervals"
        values = {}
        journal["values"] = values
        for name, point in (("old", F(0)), ("new", F(1)), ("mixture", chosen)):
            values[name] = value_interval(name, point)
        lipschitz = work.op("*", work.op("+", F(1), beta), speed)
        search_gap = work.op("/", work.op("*", lipschitz, work.op("-", right, left)), F(2))
        optimum_upper = work.op("+", values["mixture"]["upper"], search_gap)
        gain_lower = work.op("-", values["mixture"]["lower"],
                             max(values["old"]["upper"], values["new"]["upper"]))
        answer = dict(weight=chosen, optimizer_interval=(left, right), values=values,
                      objective_upper=optimum_upper, discretization_error_upper=search_gap,
                      gain_over_best_endpoint_lower=gain_lower, lipschitz_upper=lipschitz,
                      actual_output_provenance_admitted=False, fees_included=False,
                      rounded_mixture_execution_admitted=False, deployment_law_admitted=False)
        journal.update(status="COMPLETE", phase="complete", result=answer)
        return answer
    except BaseException as error:
        journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
        raise
