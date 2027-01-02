"""Exact saved-word checks for one fixed machine mixture; no optimization."""
from fractions import Fraction as F
from math import isqrt
import struct
from saved_reconstruction_words import UNIT, SQUARE_UNIT, scaled_word, scalar
from machine_mix_common import require, failure

BITS = 16384


def checked(value, row, name):
    row["current_exact_result"] = dict(name=name, value=value)
    require(type(value) is F and max(abs(value.numerator).bit_length(),
                                    value.denominator.bit_length()) <= BITS,
            "exact postprocessing rational bit cap")
    return value


def audit_group(kind, words, weight, curves, row, guard):
    """Raw references are owned by the caller before any arithmetic starts."""
    require(type(row) is dict and not row, "fresh group arithmetic journal")
    row.update(status="STARTED", rows=[], current=None, maximum_integer_bits=0)
    try:
        require(kind in ("image", "speech") and type(weight) is F and 0 <= weight <= 1,
                "fixed modality weight")
        count = 784 if kind == "image" else 4096
        alpha = F(1) if kind == "image" else F(1, 2)
        required = {"old", "new", "target", "mask", "delta", "scaled", "mixed",
                    "mixed_mse", "mixed_y", "weight_word", "lengths"}
        require(type(words) is dict and set(words) == required, "complete machine word fields")
        for name in ("old", "new", "target", "delta", "scaled", "mixed"):
            require(type(words[name]) is bytes and len(words[name]) == 64 * count * 8,
                    "complete fixed binary64 output")
        require(type(words["mask"]) is bytes and len(words["mask"]) == 64 * count,
                "complete original mask")
        require(len(words["mixed_mse"]) == len(words["mixed_y"]) == 512
                and len(words["weight_word"]) == 8, "complete machine scalar words")
        lengths = ([count] * 64 if kind == "image" else list(struct.unpack("<64q", words["lengths"])))
        require(all(type(n) is int and 1 <= n <= count for n in lengths), "original valid lengths")
        wf = scalar(words["weight_word"], 0)
        wi = scaled_word(words["weight_word"], 0)
        require(0 <= wf <= 1, "rounded weight in the legal interval")
        row.update(weight_exact=weight, weight_machine=wf, weight_hex=words["weight_word"].hex(),
                   weight_conversion_error=wf - weight, alpha=alpha, elements_per_row=count)
        maxima = dict.fromkeys(("subtraction", "multiplication", "addition", "total_mix"), 0)
        row["maxima_integer_numerators"] = maxima
        row["maxima_witnesses"] = {}
        y_machine, y_real, y_ideal, mse_machine = [], [], [], []
        row["prepared_result"] = dict(machine_terminal=y_machine, machine_output_real=y_real,
                                      ideal_frozen_weight=y_ideal, machine_mse=mse_machine)
        for index, valid in enumerate(lengths):
            child = dict(index=index, valid=valid, completed_elements=0,
                         sums=dict(old=0, new=0, mixed=0, diversity=0), current=None)
            row["rows"].append(child)
            row["current"] = dict(row=index, stage="ELEMENTS")
            sums = child["sums"]
            for column in range(count):
                if column % 256 == 0:
                    guard()
                offset = index * count + column
                current = dict(column=column, absolute_index=offset, phase="DECODE", decoded={})
                child["current"] = current
                flag = words["mask"][offset]
                require(flag in (0, 1) and flag == int(column < valid), "original prefix mask")
                for name in ("old", "new", "target", "delta", "scaled", "mixed"):
                    current["field"] = name
                    current["decoded"][name] = scaled_word(words[name], offset)
                a = current["decoded"]
                lower = 0 if kind == "image" else -UNIT
                require(all(lower <= a[name] <= UNIT for name in ("old", "new", "target", "mixed")),
                        "finite original decoder range")
                require(abs(a["delta"]) <= 2 * UNIT and abs(a["scaled"]) <= 2 * UNIT,
                        "finite fixed arithmetic intermediate range")
                if not flag:
                    require(a["target"] == 0, "original zero padded target")
                errors = dict(subtraction=a["delta"] - (a["new"] - a["old"]),
                              multiplication=a["scaled"] * UNIT - wi * a["delta"],
                              addition=a["mixed"] - (a["old"] + a["scaled"]),
                              total_mix=(a["mixed"] - a["old"]) * weight.denominator
                                        - weight.numerator * (a["new"] - a["old"]))
                current.update(phase="ROUNDING", errors=errors)
                for name, value in errors.items():
                    if abs(value) > maxima[name]:
                        maxima[name] = abs(value)
                        row["maxima_witnesses"][name] = dict(row=index, column=column,
                                                             numerator=value, decoded=dict(a))
                if flag:
                    for name, difference in (("old", a["old"] - a["target"]),
                                             ("new", a["new"] - a["target"]),
                                             ("mixed", a["mixed"] - a["target"]),
                                             ("diversity", a["new"] - a["old"])):
                        current.update(phase="SQUARE", sum_field=name,
                                       difference=difference, previous_sum=sums[name])
                        square = difference * difference
                        current["square"] = square
                        added = sums[name] + square
                        current["sum_result"] = added
                        row["maximum_integer_bits"] = max(row["maximum_integer_bits"], added.bit_length())
                        require(added.bit_length() <= 2200, "row square integer cap")
                        sums[name] = added
                child["completed_elements"] = column + 1
            result = {}
            child["result"] = result
            for name in ("old", "new", "mixed"):
                result[name + "_mse_real"] = checked(F(sums[name], valid * SQUARE_UNIT), child, name + "_mse")
                result[name + "_real"] = checked(-F(1, 4) - alpha * result[name + "_mse_real"],
                                                 child, name + "_real")
            result["diversity"] = checked(alpha * F(sums["diversity"], valid * SQUARE_UNIT), child, "diversity")
            for name in ("old_real", "new_real", "diversity"):
                require(result[name] == curves[name][index], "same saved exact reconstruction curve")
            result["ideal_y"] = checked(result["old_real"] +
                (result["new_real"] - result["old_real"] + result["diversity"]) * weight
                - result["diversity"] * weight * weight, child, "fixed_curve_value")
            result["machine_y"] = scalar(words["mixed_y"], index)
            result["machine_mse"] = scalar(words["mixed_mse"], index)
            result["output_rounding_payoff_difference"] = result["mixed_real"] - result["ideal_y"]
            result["terminal_scalar_rounding_difference"] = result["machine_y"] - result["mixed_real"]
            result["total_machine_to_curve_difference"] = result["machine_y"] - result["ideal_y"]
            require(-F(9, 4) <= result["machine_y"] <= -F(1, 4) and 0 <= result["machine_mse"] <= 4,
                    "machine terminal range")
            y_machine.append(result["machine_y"])
            y_real.append(result["mixed_real"])
            y_ideal.append(result["ideal_y"])
            mse_machine.append(result["machine_mse"])
            child.update(status="COMPLETE", current=None, current_exact_result=None)
        result = row["prepared_result"]
        result["maximum_errors"] = dict(
            subtraction=F(maxima["subtraction"], UNIT),
            multiplication=F(maxima["multiplication"], SQUARE_UNIT),
            addition=F(maxima["addition"], UNIT),
            total_mix=F(maxima["total_mix"], UNIT * weight.denominator))
        result["maximum_terminal_to_curve"] = max(abs(x - y) for x, y in zip(y_machine, y_ideal))
        result["mean_machine_mse"] = sum(mse_machine, F(0)) / 64
        row.update(status="COMPLETE", current=None)
        return result
    except BaseException as error:
        row.update(status="FAILED", first_error=failure(error))
        raise


def risk_interval(values, beta, row, guard):
    """One exact F enclosure, delta=1, root width at most 2**-64."""
    require(type(row) is dict and not row, "fresh risk point journal")
    row.update(status="STARTED", values=values, beta=beta, sums=[F(0), F(0)],
               completed_values=0, current=None, isqrt_entered=False, isqrt_returned=False)
    try:
        require(type(values) is list and len(values) in (64, 128)
                and type(beta) is F and 0 <= beta <= F(1, 2), "fixed risk point")
        for index, value in enumerate(values):
            guard()
            row["current"] = dict(index=index, value=value, phase="ADMISSION")
            require(type(value) is F and -F(9, 4) <= value <= -F(1, 4), "common payoff box")
            row["sums"][0] = checked(row["sums"][0] + value, row, "sum")
            square = checked(value * value, row, "square")
            row["sums"][1] = checked(row["sums"][1] + square, row, "second")
            row["completed_values"] = index + 1
        n = len(values)
        mean = checked(row["sums"][0] / n, row, "mean")
        second = checked(row["sums"][1] / n, row, "second_mean")
        variance = checked(second - mean * mean, row, "variance")
        row.update(mean=mean, second=second, variance=variance)
        require(variance >= 0, "nonnegative exact variance")
        radicand = checked(1 + variance, row, "radicand")
        scaled_numerator = radicand.numerator << 128
        row["root"] = dict(radicand=radicand, scaled_numerator=scaled_numerator,
                           denominator=radicand.denominator, precision=64)
        require(scaled_numerator.bit_length() <= BITS + 128, "root integer cap")
        quotient = scaled_numerator // radicand.denominator
        row["root"]["integer_quotient"] = quotient
        row["isqrt_entered"] = True
        k = isqrt(quotient)
        row["isqrt_returned"] = True
        row["root"]["integer_root"] = k
        low_square, high_square = k * k * radicand.denominator, (k + 1) ** 2 * radicand.denominator
        row["root"].update(low_square=low_square, high_square=high_square)
        require(low_square <= scaled_numerator < high_square, "exact root inequalities")
        lo = F(k, 1 << 64)
        hi = lo if low_square == scaled_numerator else F(k + 1, 1 << 64)
        result = dict(mean=mean, second=second, variance=variance,
                      lower=mean - beta * (hi - 1), upper=mean - beta * (lo - 1))
        row["prepared_result"] = result
        row.update(status="COMPLETE", current=None, current_exact_result=None)
        return result
    except BaseException as error:
        row.update(status="FAILED", first_error=failure(error))
        raise


def signed_h_gain(lower, upper, a, b):
    require(type(a) is F and type(b) is F and a > abs(b), "same strictly monotone H")
    m, M = a - abs(b), a + abs(b)
    return dict(lower=lower / (M if lower >= 0 else m),
                upper=upper / (m if upper >= 0 else M),
                slope_lower=m, slope_upper=M, H_evaluations=0,
                scope="same exact-real H and common fee; not old 80-step FP solver")

