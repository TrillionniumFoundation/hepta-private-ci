"""Exact dyadic convex mixing followed by one binary32 ties-to-even rounding.

No float, Fraction, NumPy, Torch, pickle, or candidate encoder is used.
Inputs and output are integer IEEE binary32 bit patterns.
"""
MAX_INTEGER_BITS = 224
MAX_CHECKED_OPERATIONS = 64
ONE_WORD = 0x3F800000
FRACTION_MASK = 0x007FFFFF


class _IntegerWork:
    def __init__(self, journal):
        self.journal = journal
        self.count = 0
        self.maximum_bits = 0

    def op(self, operation, a, b=None):
        row = {"stage": self.journal["stage"], "operation": operation,
               "operands": (a,) if b is None else (a, b), "status": "ENTERED"}
        self.journal["integer_operations"].append(row)
        self.journal["current_operation"] = row
        self.count += 1
        self.journal["checked_operations"] = self.count
        if self.count > MAX_CHECKED_OPERATIONS:
            raise ValueError("checked integer operation cap")
        for value in row["operands"]:
            self._check(value)
        if operation == "add":
            result = a + b
        elif operation == "sub":
            result = a - b
        elif operation == "mul":
            result = a * b
        elif operation == "shl":
            if not 0 <= b <= 223:
                raise ValueError("bounded left shift required")
            result = a << b
        elif operation == "shr":
            if not 0 <= b <= 223:
                raise ValueError("bounded right shift required")
            result = a >> b
        elif operation == "and":
            result = a & b
        elif operation == "or":
            result = a | b
        elif operation == "divmod":
            if b <= 0:
                raise ValueError("positive integer divisor required")
            result = divmod(a, b)
        elif operation == "bit_length":
            result = a.bit_length()
        elif operation == "abs":
            result = abs(a)
        else:
            raise ValueError("unknown checked integer operation")
        row["returned_value"] = result
        for value in (result if type(result) is tuple else (result,)):
            self._check(value)
        row["status"] = "RETURNED"
        return result

    def _check(self, value):
        if type(value) is not int:
            raise TypeError("plain integer arithmetic required")
        bits = abs(value).bit_length()
        self.maximum_bits = max(self.maximum_bits, bits)
        self.journal["maximum_integer_bits"] = self.maximum_bits
        if bits > MAX_INTEGER_BITS:
            raise ValueError("integer bit cap")


def _decode(word, name, work, journal):
    row = {"raw_word": word, "status": "ENTERED"}
    journal["decoded"][name] = row
    journal["stage"] = "decode_" + name
    if type(word) is not int:
        raise TypeError(name + " must be a plain int")
    if not 0 <= word <= 0xFFFFFFFF:
        raise ValueError(name + " outside u32")
    row["sign"] = work.op("shr", word, 31)
    row["shifted_exponent"] = work.op("shr", word, 23)
    row["exponent"] = work.op("and", row["shifted_exponent"], 255)
    row["fraction"] = work.op("and", word, FRACTION_MASK)
    exponent, fraction = row["exponent"], row["fraction"]
    if exponent == 255:
        raise ValueError(name + " is nonfinite")
    if row["sign"] and (exponent or fraction):
        raise ValueError(name + " is negative")
    if exponent > 127 or (exponent == 127 and fraction):
        raise ValueError(name + " exceeds one")
    row["negative_zero"] = word == 0x80000000
    if exponent == 0:
        units = fraction
        row["class"] = "zero" if fraction == 0 else "subnormal"
    else:
        row["significand"] = work.op("add", 1 << 23, fraction)
        row["unit_shift"] = work.op("sub", exponent, 1)
        units = work.op("shl", row["significand"], row["unit_shift"])
        row["class"] = "normal"
    row["units_2_minus_149"] = units
    row["status"] = "RETURNED"
    return units


def _round(numerator, k, work, journal):
    journal["stage"] = "round"
    row = {"numerator": numerator, "weight_power": k, "status": "ENTERED"}
    journal["rounding"] = row
    if numerator == 0:
        row.update({"class": "exact_zero", "word": 0, "output_units": 0,
                    "status": "RETURNED"})
        return 0, 0
    row["magnitude_bits"] = work.op("bit_length", numerator)
    row["top_bit"] = work.op("sub", row["magnitude_bits"], 1)
    row["candidate_discard"] = work.op("sub", row["top_bit"], 23)
    row["discard"] = max(k, row["candidate_discard"])
    row["unit_shift_before"] = work.op("sub", row["discard"], k)
    row["round_denominator"] = work.op("shl", 1, row["discard"])
    quotient, remainder = work.op("divmod", numerator, row["round_denominator"])
    row["truncated_significand"], row["remainder"] = quotient, remainder
    row["twice_remainder"] = work.op("shl", remainder, 1)
    row["truncated_lsb"] = work.op("and", quotient, 1)
    twice, divisor = row["twice_remainder"], row["round_denominator"]
    row["relation"] = ("exact" if remainder == 0 else
                       "below_half" if twice < divisor else
                       "above_half" if twice > divisor else "tie")
    increment = twice > divisor or (twice == divisor and row["truncated_lsb"] == 1)
    row["increment"] = increment
    significand = work.op("add", quotient, 1 if increment else 0)
    row["rounded_before_normalization"] = significand
    shift = row["unit_shift_before"]
    journal["stage"] = "encode"
    row["normal_carry"] = False
    if significand == 0:
        word = 0
        row["class"] = "rounded_zero"
    elif shift == 0 and significand < 1 << 23:
        word = significand
        row["class"] = "subnormal"
    else:
        if significand == 1 << 24:
            significand = work.op("shr", significand, 1)
            shift = work.op("add", shift, 1)
            row["normal_carry"] = True
        row["normalized_significand"], row["unit_shift"] = significand, shift
        if not 1 << 23 <= significand < 1 << 24:
            raise ValueError("internal normal significand")
        row["output_exponent"] = work.op("add", shift, 1)
        row["output_fraction"] = work.op("sub", significand, 1 << 23)
        if not 1 <= row["output_exponent"] <= 127:
            raise ValueError("internal normal exponent")
        row["exponent_word"] = work.op("shl", row["output_exponent"], 23)
        word = work.op("or", row["exponent_word"], row["output_fraction"])
        if word > ONE_WORD:
            raise ValueError("internal rounded value exceeds one")
        row["class"] = "one" if word == ONE_WORD else "normal"
    units = work.op("shl", significand, shift)
    row.update({"word": word, "output_units": units, "status": "RETURNED"})
    return word, units


def mix_fp32_word(c_word, f_word, p, k, *, journal):
    """Return canonical nonnegative binary32 bits; retain every checked operation."""
    if type(journal) is not dict or journal:
        raise ValueError("fresh caller-owned pixel journal required")
    journal.update({"schema": "hepta.integer-fp32-dyadic-mix.pixel.v1",
                    "status": "ENTERED", "stage": "admit_weight",
                    "input": {"c_word": c_word, "f_word": f_word, "p": p, "k": k},
                    "decoded": {}, "integer_operations": [],
                    "current_operation": None, "checked_operations": 0,
                    "maximum_integer_bits": 0, "first_error": None})
    work = _IntegerWork(journal)
    try:
        if type(p) is not int:
            raise TypeError("p must be a plain int")
        if type(k) is not int:
            raise TypeError("k must be a plain int")
        if not 0 <= k <= 64:
            raise ValueError("k outside 0..64")
        if p < 0 or p.bit_length() > 65:
            raise ValueError("p outside dyadic interval")
        scale = work.op("shl", 1, k)
        journal["weight_denominator"] = scale
        if p > scale:
            raise ValueError("p outside dyadic interval")
        c_units = _decode(c_word, "c_word", work, journal)
        f_units = _decode(f_word, "f_word", work, journal)
        journal["stage"] = "exact_mix"
        mix = {"c_units": c_units, "f_units": f_units}
        journal["mixture"] = mix
        mix["complement"] = work.op("sub", scale, p)
        mix["left_product"] = work.op("mul", mix["complement"], c_units)
        mix["right_product"] = work.op("mul", p, f_units)
        mix["numerator"] = work.op("add", mix["left_product"], mix["right_product"])
        mix["denominator_power"] = work.op("add", 149, k)
        mix["unit_interval_upper"] = work.op("shl", 1, mix["denominator_power"])
        if not 0 <= mix["numerator"] <= mix["unit_interval_upper"]:
            raise ValueError("internal exact mixture outside unit interval")
        word, units = _round(mix["numerator"], k, work, journal)
        journal["stage"] = "error_witness"
        error = {"output_units": units}
        journal["error_witness"] = error
        error["scaled_output"] = work.op("shl", units, k)
        error["signed_numerator"] = work.op("sub", error["scaled_output"], mix["numerator"])
        error["absolute_numerator"] = work.op("abs", error["signed_numerator"])
        error["denominator_power"] = mix["denominator_power"]
        error["bound_left"] = work.op("shl", error["absolute_numerator"], 25)
        error["bound_right"] = mix["unit_interval_upper"]
        if error["bound_left"] > error["bound_right"]:
            raise ValueError("uniform binary32 error witness")
        error["bound_power"] = 25
        journal["returned_word"] = word
        journal["stage"], journal["status"] = "complete", "COMPLETE"
        return word
    except BaseException as error:
        journal["status"] = "FAILED"
        journal["first_error"] = {"type": type(error).__name__, "message": str(error)}
        raise
