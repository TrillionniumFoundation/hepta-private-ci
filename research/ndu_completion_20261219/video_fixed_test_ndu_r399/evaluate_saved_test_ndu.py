"""Exact empirical NDU of two already delivered test vectors; no optimizer.

This module neither imports the producer nor reads tensors. Its caller binds
the complete producer RESULT and provenance before invoking evaluate_saved.
"""
from fractions import Fraction
from hashlib import sha256
from math import isqrt
import re

COUNT = 34
SCALARS = 12288
MSE_DENOMINATOR = 3 * (1 << 310)
PRECISION = 64
SCALE = 1 << PRECISION
BITS = 2048
INPUT_BITS = 512
BETA = Fraction(1, 4)
OFFSET = Fraction(-1, 4)
OBJECTIVE = {
    "objective_family": "global_terminal_empirical_quality",
    "law": "uniform_34_test_windows_camel17_goat17",
    "payoff": "minus_one_quarter_minus_observed_delivered_FP32_MSE",
    "beta": {"numerator": "1", "denominator": "4"},
    "d": {"numerator": "1", "denominator": "1"},
    "includes_computation_fees": False,
    "recursive_H36_objective": False,
}


class Rejected(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise Rejected(message)


def failure(error):
    text = str(error)
    raw = text.encode("utf-8", errors="surrogatepass")
    return {"type": type(error).__name__, "message_prefix": text[:2048],
            "message_utf8_bytes": len(raw), "message_sha256": sha256(raw).hexdigest(),
            "message_complete": len(text) <= 2048}


def rational(record, label):
    require(type(record) is dict and set(record) == {"numerator", "denominator"},
            label + ": exact rational object")
    n, d = record["numerator"], record["denominator"]
    require(type(n) is str and type(d) is str and len(n) <= 156 and len(d) <= 155,
            label + ": bounded decimal strings")
    require(re.fullmatch(r"0|-?[1-9][0-9]*", n) is not None
            and re.fullmatch(r"[1-9][0-9]*", d) is not None,
            label + ": canonical decimal integers")
    numerator, denominator = int(n), int(d)
    require(max(abs(numerator).bit_length(), denominator.bit_length()) <= INPUT_BITS,
            label + ": 512-bit exact input")
    value = Fraction(numerator, denominator)
    require(value.numerator == numerator and value.denominator == denominator,
            label + ": reduced rational")
    return value


def checked(value, label, journal):
    journal["last_arithmetic_result"] = {"label": label, "value": value}
    require(type(value) is Fraction, label + ": Fraction result")
    bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
    journal["maximum_fraction_bits"] = max(journal["maximum_fraction_bits"], bits)
    require(bits <= BITS, label + ": 2048-bit result")
    return value


def bounded_integer(value, label, journal):
    journal["last_integer_result"] = {"label": label, "value": value}
    require(type(value) is int and abs(value).bit_length() <= BITS,
            label + ": 2048-bit integer")
    return value


def sign(value):
    return (value > 0) - (value < 0)


def sqrt_value(mean, variance, row, journal):
    """Two exact witnesses enclose sqrt(1+variance) on a fixed dyadic grid."""
    row["radicand"] = checked(Fraction(1) + variance, "radicand", journal)
    require(Fraction(1) <= row["radicand"] <= Fraction(5, 4),
            "payoff-span variance range")
    row["precision"] = PRECISION
    row["scaled_numerator"] = bounded_integer(
        row["radicand"].numerator * SCALE * SCALE, "scaled root numerator", journal)
    row["denominator"] = row["radicand"].denominator
    row["integer_quotient"] = row["scaled_numerator"] // row["denominator"]
    row["isqrt_entered"] = True
    journal["isqrt_entered"] += 1
    k = isqrt(row["integer_quotient"])
    row["floor_integer"] = k
    row["isqrt_returned"] = True
    journal["isqrt_returned"] += 1
    row["lower_square_scaled"] = bounded_integer(k * k * row["denominator"],
                                                "lower root witness", journal)
    row["upper_square_scaled"] = bounded_integer((k + 1) * (k + 1) * row["denominator"],
                                                "upper root witness", journal)
    require(row["lower_square_scaled"] <= row["scaled_numerator"]
            < row["upper_square_scaled"], "exact floor root inequalities")
    row["exact_square"] = row["lower_square_scaled"] == row["scaled_numerator"]
    row["root_lower"] = Fraction(k, SCALE)
    row["root_upper"] = Fraction(k if row["exact_square"] else k + 1, SCALE)
    row["risk_lower"] = checked(
        mean - BETA * (row["root_upper"] - 1), "NDU lower", journal)
    row["risk_upper"] = checked(
        mean - BETA * (row["root_lower"] - 1), "NDU upper", journal)
    row["interval_width"] = row["risk_upper"] - row["risk_lower"]
    require(Fraction(0) <= row["interval_width"] <= Fraction(1, 1 << 66),
            "single NDU enclosure width")
    row["status"] = "COMPLETE"
    return row["risk_lower"], row["risk_upper"]


def evaluate_saved(exact_gain, journal):
    """Caller-owned prefix: attach each atom and each value before its work.

    COMPLETE is arithmetic completion. POSITIVE/NEGATIVE/EXACT_ZERO/INCONCLUSIVE
    is a separate result and never causes a choice or a new inference.
    """
    require(type(journal) is dict and not journal, "fresh caller-owned journal")
    journal.update(schema="hepta.saved-test-ndu.v1", status="ENTERED",
                   objective=dict(OBJECTIVE), atoms=[], values={}, current_atom=None,
                   current_value=None, last_arithmetic_result=None, last_integer_result=None,
                   isqrt_entered=0, isqrt_returned=0, maximum_fraction_bits=0,
                   first_error=None, model_calls=0, optimizer_calls=0,
                   test_selection_calls=0, tensor_loads=0, h_calls=0)
    try:
        require(type(exact_gain) is dict, "saved exact-gain object")
        rows = exact_gain.get("per_window")
        require(type(rows) is list and len(rows) == COUNT, "exactly 34 saved test windows")
        sums = {"copy": Fraction(0), "delivered": Fraction(0)}
        second = {"copy": Fraction(0), "delivered": Fraction(0)}
        mse_sums = {"copy": Fraction(0), "delivered": Fraction(0)}
        group_gains = {"camel": Fraction(0), "goat": Fraction(0)}
        journal["accumulators"] = {"payoff_sums": sums, "payoff_squares": second,
                                   "mse_sums": mse_sums, "group_gain_sums": group_gains}
        expected_keys = {"index", "capture", "window_start", "scalar_count",
                         "copy_mse", "delivered_mse", "copy_minus_delivered_mse", "sign"}
        for i, raw in enumerate(rows):
            row = {"index": i, "raw": raw, "status": "ENTERED", "parsed": {}}
            journal["atoms"].append(row)
            journal["current_atom"] = i
            require(type(raw) is dict and set(raw) == expected_keys,
                    "exact producer per-window schema")
            capture = "camel" if i < 17 else "goat"
            require(type(raw["index"]) is int and raw["index"] == i
                    and raw["capture"] == capture
                    and type(raw["window_start"]) is int and raw["window_start"] == i % 17
                    and type(raw["scalar_count"]) is int and raw["scalar_count"] == SCALARS,
                    "fixed camel17/goat17 order and 12288 scalars")
            for channel, key in (("copy", "copy_mse"), ("delivered", "delivered_mse")):
                row["phase"] = channel
                mse = rational(raw[key], key)
                row["parsed"][channel + "_mse"] = mse
                require(Fraction(0) <= mse <= Fraction(1)
                        and MSE_DENOMINATOR % mse.denominator == 0,
                        "bounded MSE on the original FP32-square lattice")
                y = checked(OFFSET - mse, channel + " payoff", journal)
                row["parsed"][channel + "_payoff"] = y
                square = checked(y * y, channel + " payoff square", journal)
                row["parsed"][channel + "_payoff_square"] = square
                sums[channel] = checked(sums[channel] + y, channel + " payoff sum", journal)
                second[channel] = checked(second[channel] + square, channel + " square sum", journal)
                mse_sums[channel] = checked(mse_sums[channel] + mse, channel + " MSE sum", journal)
                row["parsed"][channel + "_prefix"] = {
                    "payoff_sum": sums[channel], "square_sum": second[channel],
                    "mse_sum": mse_sums[channel]}
            row["phase"] = "saved_difference"
            gain = rational(raw["copy_minus_delivered_mse"], "saved row MSE difference")
            row["parsed"]["saved_gain"] = gain
            require(gain == row["parsed"]["copy_mse"] - row["parsed"]["delivered_mse"]
                    and type(raw["sign"]) is int and raw["sign"] == sign(gain),
                    "original exact per-window difference and sign")
            group_gains[capture] = checked(group_gains[capture] + gain, "group gain sum", journal)
            row["status"] = "COMPLETE"
        journal["current_atom"] = None
        aggregate = {}
        journal["aggregate_join"] = aggregate
        for channel, key in (("copy", "pooled_copy_mse"), ("delivered", "pooled_delivered_mse")):
            aggregate[key] = checked(mse_sums[channel] / COUNT, key, journal)
            require(aggregate[key] == rational(exact_gain[key], key), "original pooled MSE")
        aggregate["pooled_gain"] = aggregate["pooled_copy_mse"] - aggregate["pooled_delivered_mse"]
        require(aggregate["pooled_gain"] == rational(exact_gain["pooled"], "pooled gain")
                and type(exact_gain["pooled_sign"]) is int
                and exact_gain["pooled_sign"] == sign(aggregate["pooled_gain"]),
                "original pooled MSE difference")
        require(type(exact_gain["per_capture"]) is dict
                and set(exact_gain["per_capture"]) == {"camel", "goat"},
                "two original capture summaries")
        for capture in ("camel", "goat"):
            aggregate[capture] = checked(group_gains[capture] / 17, "capture mean gain", journal)
            require(aggregate[capture] == rational(exact_gain["per_capture"][capture], capture),
                    "original capture mean MSE difference")
        for channel in ("copy", "delivered"):
            row = {"status": "ENTERED"}
            journal["values"][channel] = row
            journal["current_value"] = channel
            row["mean"] = checked(sums[channel] / COUNT, channel + " mean", journal)
            row["second_moment"] = checked(second[channel] / COUNT, channel + " second moment", journal)
            row["mean_square"] = checked(row["mean"] * row["mean"], channel + " squared mean", journal)
            row["variance"] = checked(row["second_moment"] - row["mean_square"],
                                      channel + " variance", journal)
            require(Fraction(-5, 4) <= row["mean"] <= Fraction(-1, 4)
                    and Fraction(0) <= row["variance"] <= Fraction(1, 4),
                    "common payoff box and variance")
            sqrt_value(row["mean"], row["variance"], row, journal)
        journal["current_value"] = None
        copy, delivered = journal["values"]["copy"], journal["values"]["delivered"]
        difference = {}
        journal["difference"] = difference
        difference["lower"] = checked(delivered["risk_lower"] - copy["risk_upper"],
                                       "delivered-minus-copy lower", journal)
        difference["upper"] = checked(delivered["risk_upper"] - copy["risk_lower"],
                                       "delivered-minus-copy upper", journal)
        difference["width"] = difference["upper"] - difference["lower"]
        require(Fraction(0) <= difference["width"] <= Fraction(1, 1 << 65),
                "two-value difference enclosure width")
        lo, hi = difference["lower"], difference["upper"]
        difference["classification"] = ("POSITIVE" if lo > 0 else "NEGATIVE" if hi < 0
                                         else "EXACT_ZERO" if lo == hi == 0 else "INCONCLUSIVE")
        journal["original_mse_diagnostic_not_used_to_select"] = aggregate["pooled_gain"]
        require(journal["isqrt_entered"] == journal["isqrt_returned"] == 2,
                "exactly two outward root evaluations")
        journal.update(status="COMPLETE", last_arithmetic_result=None, last_integer_result=None)
        return journal
    except BaseException as error:
        if journal["first_error"] is None:
            journal["first_error"] = failure(error)
        journal["status"] = "FAILED"
        raise
