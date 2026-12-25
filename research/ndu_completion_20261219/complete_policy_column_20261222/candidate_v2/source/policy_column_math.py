"""Bounded exact folding for policy-column transport; no exp/log or effects."""
import hashlib
import json
from fractions import Fraction

SCHEMA = "hepta.complete-policy-column.v1"
MAX_BYTES = 8 * 1024 * 1024
MAX_BITS = 4096
INPUT_BITS = 2048
MAX_OPS = 250_000
Q160 = 1 << 160

class ColumnError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

def need(value, code):
    if not value:
        raise ColumnError(code)

def fields(value, names, code):
    need(type(value) is dict and set(value) == set(names.split()), code)
    return value

def ident(value):
    need(type(value) is str and 1 <= len(value) <= 128
         and value.isascii() and all(c.isalnum() or c in "._:-" for c in value),
         "invalid_identifier")
    return value

def digest(value):
    need(type(value) is str and len(value) == 64
         and all(c in "0123456789abcdef" for c in value)
         and value != "0" * 64, "invalid_digest")
    return value

def integer(value, low=0, high=(1 << 64) - 1):
    need(type(value) is int and low <= value <= high, "invalid_integer")
    return value

def decimal(value):
    need(type(value) is str and 1 <= len(value) <= 618, "integer_text_cap")
    need(value == "0" or (value[0] in "123456789" and value.isascii()
                         and value.isdigit()), "noncanonical_integer")
    n = int(value)
    need(n.bit_length() <= INPUT_BITS, "input_bit_cap")
    return n

def no_float(_):
    raise ColumnError("f64_or_nonfinite_json_not_numeric_evidence")

def parsed_int(text):
    need(len(text) <= 619, "json_integer_cap")
    n = int(text)
    need(abs(n).bit_length() <= INPUT_BITS, "input_bit_cap")
    return n

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate_json_key")
        result[key] = value
    return result

def load_frozen(raw, expected_sha):
    digest(expected_sha)
    need(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, "input_byte_cap")
    need(hashlib.sha256(raw).hexdigest() == expected_sha, "source_sha_mismatch")
    try:
        return json.loads(raw, object_pairs_hook=unique_object,
                          parse_int=parsed_int, parse_float=no_float,
                          parse_constant=no_float)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ColumnError("invalid_json") from exc

def canonical_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=True).encode("ascii")).hexdigest()

class Work:
    """Counts Fraction results, not all Python or integer operations."""
    def __init__(self):
        self.attempted = 0
        self.returned = 0
        self.maximum_bits = 0

    def result(self, operation):
        need(self.attempted < MAX_OPS, "fraction_operation_incomplete")
        self.attempted += 1
        result = operation()
        size = max(abs(result.numerator).bit_length(), result.denominator.bit_length())
        self.maximum_bits = max(self.maximum_bits, size)
        need(size <= MAX_BITS, "derived_fraction_bit_incomplete")
        self.returned += 1
        return result

    def q(self, n, d=1):
        need(type(n) is int and type(d) is int and d > 0, "fraction_input")
        need(max(abs(n).bit_length(), d.bit_length()) <= INPUT_BITS, "input_bit_cap")
        return self.result(lambda: Fraction(n, d))

    def add(self, a, b):
        return self.result(lambda: a + b)

    def mul(self, a, b):
        return self.result(lambda: a * b)

    def report(self):
        return {"fraction_attempted": self.attempted,
                "fraction_returned": self.returned,
                "maximum_returned_or_rejected_bits": self.maximum_bits,
                "operation_cap": MAX_OPS, "returned_bit_cap": MAX_BITS,
                "integer_temporary_bound_bits": 8193,
                "scope": "Fraction creation only; no claim of all CPU instructions"}

def pair(value):
    return [str(value.numerator), str(value.denominator)]

def rational(value, work, positive=False):
    need(type(value) is list and len(value) == 2, "rational_pair")
    q = work.q(decimal(value[0]), decimal(value[1]))
    need(q >= 0 and (not positive or q > 0), "nonpositive_value")
    need(pair(q) == value, "noncanonical_fraction")
    return q

def eta_bits(value):
    need(type(value) is str and len(value) == 16
         and all(c in "0123456789abcdef" for c in value), "eta_bits")
    n = int(value, 16)
    need(n >> 63 == 0 and n != 0 and ((n >> 52) & 2047) != 2047,
         "eta_not_positive_finite")
    return value

def moment(evidence, scope, return_q32, work):
    fields(evidence, "kind value return_q32 eta_bits target_sha verifier_source_sha verifier_receipt_sha",
           "moment_fields")
    need(evidence["return_q32"] == return_q32, "moment_return_binding")
    need(evidence["eta_bits"] == scope["eta_bits"]
         and evidence["target_sha"] == scope["target_sha"], "moment_target_binding")
    digest(evidence["verifier_source_sha"])
    digest(evidence["verifier_receipt_sha"])
    kind = evidence["kind"]
    if kind == "exact_rational_reference":
        q = rational(evidence["value"], work, positive=True)
        return kind, q, q
    if kind == "saved_interval160":
        value = fields(evidence["value"], "scale_bits lo hi", "interval_fields")
        need(type(value["scale_bits"]) is int and value["scale_bits"] == 160,
             "interval_scale")
        lo, hi = decimal(value["lo"]), decimal(value["hi"])
        need(0 < lo <= hi, "nonpositive_or_inverted_moment")
        return kind, work.q(lo, Q160), work.q(hi, Q160)
    raise ColumnError("unsupported_action_q_conditional_ce_or_f64_moment")

def projected_interval(lo, hi):
    # Positive exact rational bounds; retain all original leaf intervals elsewhere.
    a = (lo.numerator * Q160) // lo.denominator
    b = -((-hi.numerator * Q160) // hi.denominator)
    return {"scale_bits": 160, "lo": str(a), "hi": str(b)}

def exact_solver_tuple(column):
    """Explicit reference-only adapter; never accepts an interval, even width zero."""
    need(type(column) is dict and column.get("schema") == SCHEMA, "column_schema")
    need(column.get("status") == "bound_complete_column", "column_not_complete")
    value = column["root_moment"]
    need(value["kind"] == "exact_rational_reference", "interval_requires_new_solver_contract")
    need(column["authority"] == "deny_all"
         and column["numeric_scope"] == "conditional_on_frozen_leaf_evidence",
         "numeric_scope")
    w = Work()
    m = rational(value["value"], w, positive=True)
    c = rational(column["expected_physical_mac"], w)
    need(max(m.numerator.bit_length(), m.denominator.bit_length(),
             c.numerator.bit_length(), c.denominator.bit_length()) <= 128,
         "exact_solver_128bit_input_cap")
    return column["policy_id"], m, c
