"""Fixed-weight exact value evaluation; deliberately contains no weight optimizer."""
from fractions import Fraction as F
from math import isqrt
from output_mixture_optimizer import Arithmetic, N, LOW, HIGH


def evaluate_at(old, new, diversity, beta, weight, journal, precision=64):
    work = Arithmetic(journal)
    journal.update(point_evaluations_entered=1, point_evaluations_returned=0,
                   optimizer_calls=0, values=[], current_atom=None)
    try:
        if any(type(x) is not tuple or len(x) != N for x in (old, new, diversity)):
            raise ValueError("three exact fixed 128-tuples")
        for value in (beta, weight):
            work.number(value)
        if not 0 <= beta <= F(1, 2) or not 0 <= weight <= 1:
            raise ValueError("fixed beta and weight support")
        if type(precision) is not int or not 8 <= precision <= 80:
            raise ValueError("root precision bound")
        mean_sum, second_sum = F(0), F(0)
        journal["accumulator"] = dict(mean_sum=mean_sum, second_sum=second_sum, completed=0)
        for index, (a, endpoint, amplitude) in enumerate(zip(old, new, diversity)):
            row = dict(index=index, phase="admission", input={})
            journal["current_atom"] = row
            for key, value in (("old", a), ("new", endpoint), ("diversity", amplitude)):
                row["current_field"] = key
                work.number(value)
                row["input"][key] = value
            if not LOW <= a <= HIGH or not LOW <= endpoint <= HIGH or amplitude < 0:
                raise ValueError("fixed-point input support")
            linear = work.op("+", work.op("-", endpoint, a), amplitude)
            coefficients = (a, linear, -amplitude)
            row["coefficients"] = coefficients
            if amplitude > 0 and 0 < linear < 2 * amplitude:
                vertex = work.op("/", linear, work.op("*", F(2), amplitude))
                row["vertex"] = vertex
                if work.polynomial(coefficients, vertex) > HIGH:
                    raise ValueError("complete quadratic support")
            value = work.polynomial(coefficients, weight)
            row["value"] = value
            if not LOW <= value <= HIGH:
                raise ArithmeticError("fixed-point exact support")
            journal["values"].append(value)
            mean_sum = work.op("+", mean_sum, value)
            journal["accumulator"]["mean_sum"] = mean_sum
            second_sum = work.op("+", second_sum, work.op("*", value, value))
            journal["accumulator"].update(second_sum=second_sum, completed=index + 1)
        journal.update(current_atom=None, phase="moments")
        answer = dict(weight=weight, optimizer_calls=0)
        journal["prepared_result"] = answer
        mean = work.op("/", mean_sum, F(N))
        answer["mean"] = mean
        second = work.op("/", second_sum, F(N))
        answer["second"] = second
        variance = work.op("-", second, work.op("*", mean, mean))
        answer["variance"] = variance
        if variance < 0:
            raise ArithmeticError("nonnegative exact variance")
        target = work.op("+", F(1), variance)
        scale = 1 << precision
        scaled = target.numerator * scale * scale
        witness = dict(target=target, scale=scale, scaled_numerator=scaled,
                       operand=scaled // target.denominator, root_returned=False)
        answer["root_witness"] = witness
        journal["square_root_calls"] += 1
        integer = isqrt(witness["operand"])
        journal["square_root_returns"] += 1
        witness.update(root_returned=True, floor=integer)
        exact = integer * integer * target.denominator == scaled
        witness["exact_square"] = exact
        lo, hi = F(integer, scale), F(integer if exact else integer + 1, scale)
        if not lo * lo <= target <= hi * hi:
            raise ArithmeticError("outward root square witness")
        answer.update(root_lower=lo, root_upper=hi)
        answer["lower"] = work.op("-", mean, work.op("*", beta, work.op("-", hi, F(1))))
        answer["upper"] = work.op("-", mean, work.op("*", beta, work.op("-", lo, F(1))))
        journal.update(status="COMPLETE", phase="complete", point_evaluations_returned=1)
        return answer
    except BaseException as error:
        journal.update(status="FAILED", first_error=dict(type=type(error).__name__, message=str(error)))
        raise
