"""One bounded dyadic proposal from the already retained joint76 multipliers.

No model, floating arithmetic, matrix solve, or candidate search is performed.
"""
import hashlib
import json
import math
import re

SOURCE_BYTES = 2778927
SOURCE_SHA = "7dabb75f9ca4d16675b3b6fda055dc914668eedbdc5d1797c8dcabed1d4b3031"
SOURCE_BLOB = "6934367c8e3eef6d619513bc5095032826b6e3d8"
INPUT_SHA = "72f9c02af86a475055e34025f993fbc1145aac04396d433923d771f08cf50e6b"
CAPSULE_SHA = "77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8"
INPUT_BITS = 5906
TEMP_BITS = 6000
GRID = 1 << 48
MAX_ABS = 1 << 40
HEX = re.compile(r"(?:0|[1-9a-f][0-9a-f]*|-[1-9a-f][0-9a-f]*)\Z")
DEN = re.compile(r"[1-9a-f][0-9a-f]*\Z")

def require(ok, message):
    if not ok:
        raise ValueError(message)

class GridConverter:
    def __init__(self):
        self.counts = {k: 0 for k in (
            "source_fractions_parsed", "source_integer_parses", "canonical_gcd_calls",
            "grid_conversions", "grid_divmods", "ties", "round_up",
            "quantized_gcd_calls", "rounding_error_checks", "mapped_sign_changes")}
        self.max_source_bits = self.max_temporary_bits = 0

    def temporary(self, value):
        bits = abs(value).bit_length()
        require(bits <= TEMP_BITS, "TEMPORARY_BITS")
        self.max_temporary_bits = max(self.max_temporary_bits, bits)
        return value

    def parse(self, record):
        require(type(record) is dict and set(record) == {"numerator_hex", "denominator_hex"},
                "SOURCE_FRACTION_FIELDS")
        a, b = record["numerator_hex"], record["denominator_hex"]
        require(type(a) is str and type(b) is str and
                len(a) <= (INPUT_BITS + 3) // 4 + 1 and
                len(b) <= (INPUT_BITS + 3) // 4 and
                HEX.fullmatch(a) is not None and DEN.fullmatch(b) is not None,
                "SOURCE_FRACTION_TEXT")
        n, d = int(a, 16), int(b, 16)
        self.counts["source_integer_parses"] += 2
        bits = max(abs(n).bit_length(), d.bit_length())
        require(d > 0 and bits <= INPUT_BITS and
                format(n, "x") == a and format(d, "x") == b,
                "SOURCE_FRACTION_BOUND")
        self.counts["canonical_gcd_calls"] += 1
        require(math.gcd(n, d) == 1, "SOURCE_FRACTION_NOT_CANONICAL")
        self.max_source_bits = max(self.max_source_bits, bits)
        self.counts["source_fractions_parsed"] += 1
        return n, d

    def convert(self, n, d):
        require(type(n) is int and type(d) is int and d > 0 and
                max(abs(n).bit_length(), d.bit_length()) <= INPUT_BITS,
                "GRID_INPUT_BOUND")
        require(abs(n) <= self.temporary(MAX_ABS * d), "COEFFICIENT_MAGNITUDE")
        scaled = self.temporary(n * GRID)
        quotient, remainder = divmod(scaled, d)
        self.counts["grid_divmods"] += 1
        twice_remainder = self.temporary(2 * remainder)
        tie = twice_remainder == d
        increment = twice_remainder > d or (tie and quotient % 2 != 0)
        self.counts["ties"] += int(tie)
        self.counts["round_up"] += int(increment)
        if increment:
            quotient = self.temporary(quotient + 1)
        error = self.temporary(scaled - self.temporary(quotient * d))
        require(self.temporary(2 * abs(error)) <= d, "ROUNDING_HALF_GRID_ERROR")
        self.counts["rounding_error_checks"] += 1
        self.counts["quantized_gcd_calls"] += 1
        common = math.gcd(quotient, GRID)
        qn, qd = quotient // common, GRID // common
        require(abs(qn).bit_length() <= 89 and qd.bit_length() <= 49 and
                GRID % qd == 0 and abs(qn) <= MAX_ABS * qd,
                "CANONICAL_DYADIC_OUTPUT_BOUND")
        self.counts["grid_conversions"] += 1
        return {"n": str(qn), "d": str(qd)}

    def snapshot(self):
        return dict(self.counts, max_source_bits=self.max_source_bits,
                    max_temporary_bits=self.max_temporary_bits,
                    counts_are_not_CPU_or_all_integer_instructions=True)

def literal_controls():
    """Fixed hand-specified integer controls; no real source is read."""
    tests = [
        (0, 1, "0", "1"),
        (1, 1 << 49, "0", "1"), (-1, 1 << 49, "0", "1"),
        (3, 1 << 49, "1", "140737488355328"),
        (-3, 1 << 49, "-1", "140737488355328"),
        (5, 1 << 49, "1", "140737488355328"),
        (-5, 1 << 49, "-1", "140737488355328"),
        (1, 1 << 48, "1", "281474976710656"),
        (-1, 1 << 48, "-1", "281474976710656"),
        (1 << 40, 1, "1099511627776", "1"),
        (-(1 << 40), 1, "-1099511627776", "1"),
        (1, 3, "93824992236885", "281474976710656"),
        (-1, 3, "-93824992236885", "281474976710656"),
    ]
    converter = GridConverter()
    for n, d, qn, qd in tests:
        require(converter.convert(n, d) == {"n": qn, "d": qd}, "LITERAL_GRID_CONTROL")
    bad = [(1, 0, "GRID_INPUT_BOUND"), (True, 1, "GRID_INPUT_BOUND"),
           ((1 << 40) + 1, 1, "COEFFICIENT_MAGNITUDE"),
           (1 << INPUT_BITS, 1, "GRID_INPUT_BOUND")]
    for n, d, message in bad:
        try:
            converter.convert(n, d)
        except ValueError as error:
            require(str(error) == message, "LITERAL_REFUSAL_REASON")
        else:
            raise ValueError("LITERAL_REFUSAL_MISSING")
    return {"accepted_literal_cases": len(tests), "specified_refusals": len(bad),
            "counts": converter.snapshot(), "real_source_read": False}

def propose(raw):
    require(type(raw) is bytes and len(raw) == SOURCE_BYTES and
            hashlib.sha256(raw).hexdigest() == SOURCE_SHA, "FROZEN_SCHUR_BYTES")
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "DUPLICATE_SOURCE_KEY")
            result[key] = value
        return result
    def bad_constant(_):
        raise ValueError("NONFINITE_SOURCE_JSON")
    source = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs,
                        parse_constant=bad_constant)
    require(source["schema"] == "pft.incremental-schur.witness.v1" and
            source["status"] == "completed_compatible" and
            source["contract"] == "original44 frozen exact D plus exact parent scores on exposed32",
            "SOURCE_CONTRACT")
    lineage = source["input_lineage"]
    require(lineage["capsule"] == {"bytes": 42008, "sha256": CAPSULE_SHA} and
            lineage["exposed_new_call_ids"] == list(range(1, 33)) and
            source["original_context"]["head_row_ids"] == [0, 2502, 4797],
            "SOURCE_LINEAGE")
    old = lineage["old_order"]
    require(type(old) is list and len(old) == 44 and
            [x["call_id"] for x in old] == list(range(77, 109)) + list(range(65, 77)) and
            [x["role"] for x in old] == ["kl_protect"] * 32 + ["kl_teacher"] * 12,
            "SOURCE_COLUMN_ORDER")
    dual = source["joint_dual"]
    require(type(dual) is list and len(dual) == 3 and
            all(type(row) is list and len(row) == 76 for row in dual), "SOURCE_DUAL_SHAPE")
    converter = GridConverter()
    Lambda, Z = [], []
    for row in dual:
        converted = []
        for j, record in enumerate(row):
            n, d = converter.parse(record)
            if j < 32 or j >= 44:
                n = -n
                converter.counts["mapped_sign_changes"] += 1
            converted.append(converter.convert(n, d))
        Lambda.append(converted[32:44])
        Z.append(converted[:32] + converted[44:])
    require(converter.counts["source_fractions_parsed"] == 228 and
            converter.counts["grid_conversions"] == 228 and
            converter.counts["mapped_sign_changes"] == 192 and
            converter.counts["rounding_error_checks"] == 228, "FINITE_PROPOSAL_COUNTS")
    bundle = {
        "schema": "pft.same-target-one-reused-dual.v1",
        "source_input_sha256": INPUT_SHA, "capsule_sha256": CAPSULE_SHA,
        "row_ids": [0, 2502, 4797], "teacher_call_ids": list(range(65, 77)),
        "protect_call_ids": list(range(77, 109)), "parent_new32_call_ids": list(range(1, 33)),
        "candidate": {"candidate_id": "reused-joint76-v1", "kind": "DUAL_LOWER",
                      "Lambda": Lambda, "Z": Z},
    }
    receipt = {
        "schema": "pft.reused-joint76-dyadic-proposal.v1", "status": "PROPOSED_NOT_VERIFIED",
        "source": {"bytes": SOURCE_BYTES, "sha256": SOURCE_SHA, "git_blob": SOURCE_BLOB},
        "old_source_columns": "protect32, teacher12, exposed32",
        "mapping": {"Lambda": "old columns 32:44",
                    "Z": "negative old columns 0:32 followed by 44:76"},
        "quantization": "exact integer divmod; nearest 2^-48; ties to even",
        "coefficient_absolute_bound": "1099511627776",
        "limits": {"source_integer_bits": INPUT_BITS, "temporary_integer_bits": TEMP_BITS},
        "counts": converter.snapshot(), "candidate_count": 1,
        "old_target_or_objective_consumed": False,
        "new_T_N_S_or_dual_lower_computed": False,
        "model_forwards": 0, "Gram_calls": 0, "QR_calls": 0, "linear_solves": 0,
        "search_iterations": 0, "F32_or_F64_decodes": 0,
        "mathematical_conclusion": "NOT_VERIFIED",
    }
    return bundle, receipt
