"""Fixed hand-declared boundaries; SOURCE_ONLY until a separately frozen owner runs it."""
from integer_fp32_dyadic_mix import mix_fp32_word

SUCCESS = (
    ("Z_SIGNED", 0x80000000, 0, 1, 1, 0, "exact_zero", None, None),
    ("W_ZERO_K0", 0x3E800000, 0x3F800000, 0, 0, 0x3E800000, "normal", "exact", False),
    ("W_ONE_K64", 0, 0x3F800000, 1 << 64, 64, 0x3F800000, "one", "exact", False),
    ("SUB_HALF_TO_ZERO", 0, 1, 1, 1, 0, "rounded_zero", "tie", False),
    ("SUB_HALF_ODD", 1, 2, 1, 1, 2, "subnormal", "tie", False),
    ("SUB_HALF_EVEN", 2, 3, 1, 1, 2, "subnormal", "tie", False),
    ("SUB_TO_NORMAL", 0x007FFFFF, 0x00800000, 1, 1, 0x00800000, "normal", "tie", False),
    ("MIN_NORMAL_HALF", 0x00800000, 0x00800001, 1, 1, 0x00800000, "normal", "tie", False),
    ("NORMAL_HALF_EVEN", 0x3F000000, 0x3F000001, 1, 1, 0x3F000000, "normal", "tie", False),
    ("NORMAL_HALF_ODD", 0x3F000001, 0x3F000002, 1, 1, 0x3F000002, "normal", "tie", False),
    ("CARRY_TO_HALF", 0x3EFFFFFF, 0x3F000000, 1, 1, 0x3F000000, "normal", "tie", True),
    ("CARRY_TO_ONE", 0x3F7FFFFF, 0x3F800000, 1, 1, 0x3F800000, "one", "tie", True),
    ("BELOW_HALF", 0x3F000000, 0x3F000001, 1, 2, 0x3F000000, "normal", "below_half", False),
    ("ABOVE_HALF", 0x3F000000, 0x3F000001, 3, 2, 0x3F000001, "normal", "above_half", False),
    ("K64_TINY_WEIGHT", 0, 0x3F800000, 1, 64, 0x1F800000, "normal", "exact", False),
    ("K64_NEAR_ONE", 0, 0x3F800000, (1 << 64) - 1, 64, 0x3F800000, "one", "above_half", True),
)

REFUSALS = (
    ("WORD_BOOL", True, 0, 0, 0, "TypeError", "c_word must be a plain int"),
    ("WORD_RANGE", 1 << 32, 0, 0, 0, "ValueError", "c_word outside u32"),
    ("UNUSED_F_NAN", 0x3F800000, 0x7FC00000, 0, 0, "ValueError", "f_word is nonfinite"),
    ("NEGATIVE_WORD", 0xBF800000, 0, 0, 0, "ValueError", "c_word is negative"),
    ("ABOVE_ONE_WORD", 0x3F800001, 0, 0, 0, "ValueError", "c_word exceeds one"),
    ("FLOAT_P", 0, 0, 0.5, 0, "TypeError", "p must be a plain int"),
    ("BOOL_K", 0, 0, 0, True, "TypeError", "k must be a plain int"),
    ("K65", 0, 0, 0, 65, "ValueError", "k outside 0..64"),
    ("NEGATIVE_P", 0, 0, -1, 0, "ValueError", "p outside dyadic interval"),
    ("P_EXCEEDS_SCALE", 0, 0, 2, 0, "ValueError", "p outside dyadic interval"),
)


def _describe(value):
    if type(value) is float:
        return {"input_type": "float", "repr": repr(value)}
    return {"input_type": type(value).__name__, "value": value}


def plain_evidence(value):
    """Data conversion only; no candidate bit/operation checks during retention."""
    if type(value) is float:
        return {"rejected_input_type": "float", "repr": repr(value)}
    if type(value) in (int, str, bool) or value is None:
        return value
    if type(value) in (tuple, list):
        return [plain_evidence(item) for item in value]
    if type(value) is dict:
        if any(type(key) is not str for key in value):
            raise TypeError("string evidence keys required")
        return {key: plain_evidence(item) for key, item in value.items()}
    raise TypeError("unsupported evidence type")


def _check(report, name, passed):
    item = {"id": name, "passed": type(passed) is bool and passed}
    report["checks"].append(item)
    if not item["passed"]:
        raise AssertionError(name)


def _units(word):
    """Independent value formula; no candidate decoding or rounding call."""
    magnitude = word & 0x7FFFFFFF
    if magnitude < 0x00800000:
        return magnitude
    exponent, fraction = divmod(magnitude, 0x00800000)
    return (0x00800000 + fraction) * (2 ** (exponent - 1))


def _reference(row, c, f, p, k, expected):
    reference = {"status": "ENTERED", "neighbors": []}
    row["reference"] = reference
    reference["c_units"] = _units(c)
    reference["f_units"] = _units(f)
    reference["scale"] = 2 ** k
    reference["left"] = (reference["scale"] - p) * reference["c_units"]
    reference["right"] = p * reference["f_units"]
    reference["numerator"] = reference["left"] + reference["right"]
    reference["expected_units"] = _units(expected)
    reference["scaled_expected"] = reference["expected_units"] * reference["scale"]
    reference["error"] = abs(reference["scaled_expected"] - reference["numerator"])
    reference["error_bound_lhs"] = reference["error"] * (2 ** 25)
    reference["error_bound_rhs"] = 2 ** (149 + k)
    for neighbor in (expected - 1, expected + 1):
        if not 0 <= neighbor <= 0x3F800000:
            continue
        item = {"word": neighbor, "status": "ENTERED"}
        reference["neighbors"].append(item)
        item["units"] = _units(neighbor)
        item["distance"] = abs(item["units"] * reference["scale"] - reference["numerator"])
        item["nearest"] = reference["error"] <= item["distance"]
        item["tie_even"] = reference["error"] != item["distance"] or expected % 2 == 0
        item["status"] = "RETURNED"
    reference["status"] = "RETURNED"
    return reference


def _refresh(report):
    journals = [row["journal"] for row in report["cases"]]
    report["checked_operations"] = sum(j.get("checked_operations", 0) for j in journals)
    report["maximum_integer_bits"] = max(
        (j.get("maximum_integer_bits", 0) for j in journals), default=0)
    report["maximum_operations_per_call"] = max(
        (j.get("checked_operations", 0) for j in journals), default=0)


def qualify(report):
    if type(report) is not dict or report:
        raise ValueError("fresh caller-owned qualification report required")
    report.update({"schema": "hepta.integer-fp32-dyadic-mix.fixed26.v1",
                   "status": "ENTERED", "cases": [], "checks": [],
                   "entered": 0, "returned": 0, "expected_refusals": 0,
                   "reference_calls": 0, "current_case": None,
                   "first_error": None, "secondary_errors": [],
                   "float_arithmetic_calls": 0, "torch_calls": 0,
                   "isqrt_calls": 0, "model_calls": 0, "optimizer_calls": 0})
    pending = None
    try:
        for fixture in SUCCESS:
            identity, c, f, p, k, expected, category, relation, carry = fixture
            row = {"id": identity, "mode": "success", "journal": {},
                   "input": {name: _describe(value) for name, value in
                             zip(("c_word", "f_word", "p", "k"), (c, f, p, k))},
                   "expected_word": expected, "status": "ENTERED"}
            report["cases"].append(row)
            report["current_case"] = identity
            report["entered"] += 1
            result = mix_fp32_word(c, f, p, k, journal=row["journal"])
            row["returned_word"], row["status"] = result, "RETURNED"
            report["returned"] += 1
            _check(report, identity + ".literal_word", result == expected)
            reference = _reference(row, c, f, p, k, expected)
            report["reference_calls"] += 1
            _check(report, identity + ".independent_nearest_even",
                   all(item["nearest"] and item["tie_even"]
                       for item in reference["neighbors"]))
            _check(report, identity + ".uniform_error",
                   reference["error_bound_lhs"] <= reference["error_bound_rhs"])
            journal, rounding = row["journal"], row["journal"]["rounding"]
            _check(report, identity + ".class", rounding["class"] == category)
            _check(report, identity + ".relation", rounding.get("relation") == relation)
            _check(report, identity + ".carry", rounding.get("normal_carry") == carry)
            _check(report, identity + ".exact_input_mix",
                   journal["mixture"]["numerator"] == reference["numerator"])
            _check(report, identity + ".output_value",
                   rounding["output_units"] == reference["expected_units"])
            _check(report, identity + ".error_witness",
                   journal["error_witness"]["absolute_numerator"] == reference["error"]
                   and journal["error_witness"]["denominator_power"] == 149 + k)
            _check(report, identity + ".prefix_complete",
                   journal["status"] == "COMPLETE" and journal["first_error"] is None
                   and journal["returned_word"] == expected
                   and all(op["status"] == "RETURNED" for op in journal["integer_operations"])
                   and len(journal["integer_operations"]) == journal["checked_operations"])
            _check(report, identity + ".proved_resources",
                   journal["checked_operations"] <= 41
                   and journal["maximum_integer_bits"] <= 214)
            if identity == "NORMAL_HALF_EVEN":
                _check(report, identity + ".sharp_half_ulp",
                       reference["error_bound_lhs"] == reference["error_bound_rhs"])
            if identity == "SUB_TO_NORMAL":
                _check(report, identity + ".subnormal_carry",
                       rounding["truncated_significand"] == (1 << 23) - 1
                       and rounding["rounded_before_normalization"] == 1 << 23)
            if identity == "W_ONE_K64":
                _check(report, identity + ".p_needs_65_bits", p == 1 << 64)
            if identity == "Z_SIGNED":
                _check(report, identity + ".canonical_zero",
                       journal["decoded"]["c_word"]["negative_zero"] is True and result == 0)
            report["current_case"] = None
        for fixture in REFUSALS:
            identity, c, f, p, k, expected_type, expected_message = fixture
            row = {"id": identity, "mode": "refusal", "journal": {},
                   "input": {name: _describe(value) for name, value in
                             zip(("c_word", "f_word", "p", "k"), (c, f, p, k))},
                   "expected_error": {"type": expected_type, "message": expected_message},
                   "status": "ENTERED"}
            report["cases"].append(row)
            report["current_case"] = identity
            report["entered"] += 1
            try:
                result = mix_fp32_word(c, f, p, k, journal=row["journal"])
            except BaseException as error:
                row["error"] = {"type": type(error).__name__, "message": str(error)}
                row["status"] = "REFUSED"
                _check(report, identity + ".exact_error", row["error"] == row["expected_error"])
                _check(report, identity + ".first_error_prefix",
                       row["journal"]["status"] == "FAILED"
                       and row["journal"]["first_error"] == row["error"]
                       and "returned_word" not in row["journal"])
                if identity == "UNUSED_F_NAN":
                    _check(report, identity + ".unused_input_still_validated",
                           row["journal"]["decoded"]["c_word"]["status"] == "RETURNED"
                           and row["journal"]["decoded"]["f_word"]["status"] == "ENTERED"
                           and row["journal"]["stage"] == "decode_f_word"
                           and "mixture" not in row["journal"])
                report["expected_refusals"] += 1
            else:
                row["returned_word"], row["status"] = result, "UNEXPECTED_RETURN"
                report["returned"] += 1
                raise AssertionError(identity + ".required_refusal")
            report["current_case"] = None
        _refresh(report)
        _check(report, "fixed_counts", (report["entered"], report["returned"],
               report["expected_refusals"], report["reference_calls"]) == (26, 16, 10, 16))
        _check(report, "bounded_all_checked_work", report["checked_operations"] <= 26 * 64)
        report["status"] = "COMPLETE"
        return report
    except BaseException as error:
        pending = error
        report["status"] = "FAILED"
        report["first_error"] = {"type": type(error).__name__, "message": str(error)}
        raise
    finally:
        try:
            _refresh(report)
        except BaseException as error:
            row = {"type": type(error).__name__, "message": str(error), "phase": "refresh"}
            report["status"] = "FAILED"
            if report["first_error"] is None:
                report["first_error"] = row
            else:
                report["secondary_errors"].append(row)
            if pending is None:
                raise
