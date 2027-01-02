"""Strict exact-rational bytes; reader never invokes writer or scientific statistics."""
import json

from finite_common import (
    Field, PROFILE, SAVED_BITS, MAX_BYTES, MAX_GRID_BITS, budget_only,
)
from finite_inputs import validate_field

FORMAT = "semantic-exponential-finite-rational-field-v1"
KEYS = {"format", "profile", "dimensions", "B_grid_bits",
        "H", "beta", "B", "T", "sigma", "nu", "delta"}
MAX_DEPTH, MAX_TOKENS = 12, 8192
MAX_STRING = 4 + (SAVED_BITS + 3) // 4


def _pair(value, b):
    b.number(value, SAVED_BITS)
    return [hex(value.numerator), hex(value.denominator)]


def _encoded_size(value, b):
    b.check(True, "json_size_visit")
    if type(value) is str:
        b.check(len(value) <= MAX_STRING and all(32 <= ord(c) <= 126 and c not in '"\\'
                                               for c in value), "json_string")
        return len(value) + 2
    if type(value) is int:
        b.check(0 <= value <= MAX_GRID_BITS, "json_small_integer")
        return len(str(value))
    if type(value) is list:
        return 2 + max(0, len(value) - 1) + sum(_encoded_size(x, b) for x in value)
    if type(value) is dict:
        return 2 + max(0, len(value) - 1) + sum(
            _encoded_size(k, b) + 1 + _encoded_size(v, b) for k, v in value.items())
    b.refuse("json_value_type")


def _canonical(value, b):
    size = _encoded_size(value, b)
    b.check(size <= MAX_BYTES, "encoded_bytes_limit", "budget")
    b.reserve_bytes(size)
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")
    b.check(len(raw) == size, "encoded_size_mismatch")
    b.complete_bytes(size)
    return raw


def write_field_bytes(field, budget):
    b = budget_only(budget)
    shape = validate_field(field, b)
    b.check(shape["alignment_bits"] <= MAX_GRID_BITS, "saved_B_grid_bits", "budget")
    payload = {
        "format": FORMAT, "profile": PROFILE,
        "dimensions": [shape["d"], shape["K"], shape["V"]],
        "B_grid_bits": shape["alignment_bits"],
        "H": [[_pair(x, b) for x in row] for row in field.H],
        "beta": [_pair(x, b) for x in field.beta],
        "B": [[_pair(x, b) for x in row] for row in field.B],
        "T": _pair(field.T, b), "sigma": _pair(field.sigma, b),
        "nu": _pair(field.nu, b), "delta": _pair(field.delta, b),
    }
    raw = _canonical(payload, b)
    return {"data": raw, "field": field, "budget": b.record(),
            "disk_readback_performed": False, "external_origin_authenticated": False,
            "binary64_representation_claimed": False}


def _preflight(raw, b):
    b.check(type(raw) is bytes, "explicit_bytes_required")
    b.check(0 < len(raw) <= MAX_BYTES, "input_bytes_limit", "budget")
    b.reserve_bytes(len(raw))
    depth = tokens = length = 0
    quoted = False
    for ch in raw:
        b.check(True, "json_scan_byte")
        b.check(32 <= ch <= 126, "canonical_ascii_required")
        if quoted:
            if ch == 34:
                quoted = False
                tokens += 1
            else:
                b.check(ch != 92, "json_escapes_forbidden")
                length += 1
                b.check(length <= MAX_STRING, "json_string_limit", "budget")
        elif ch == 34:
            quoted, length = True, 0
        elif ch in (91, 123):
            depth += 1
            tokens += 1
            b.check(depth <= MAX_DEPTH, "json_depth_limit", "budget")
        elif ch in (93, 125):
            depth -= 1
            b.check(depth >= 0, "json_depth")
        else:
            b.check(ch != 32, "noncanonical_whitespace")
            if ch not in (44, 58):
                tokens += 1  # Overcount literal characters; never omit numeric tokens.
        b.check(tokens <= MAX_TOKENS, "json_token_limit", "budget")
    b.check(not quoted and depth == 0, "incomplete_json")
    b.complete_bytes(len(raw))


def _parse_fraction(pair, b):
    b.check(type(pair) is list and len(pair) == 2, "fraction_pair")
    values = []
    for text in pair:
        b.check(type(text) is str and 3 <= len(text) <= MAX_STRING, "hex_integer_string")
        try:
            value = int(text, 16)
        except ValueError:
            b.refuse("hex_integer_syntax")
        b.check(abs(value).bit_length() <= SAVED_BITS, "saved_integer_bits", "budget")
        b.check(hex(value) == text, "canonical_hex_integer")
        values.append(value)
    b.check(values[1] > 0, "positive_fraction_denominator")
    result = b.fraction(values[0], values[1])
    b.check(hex(result.numerator) == pair[0] and hex(result.denominator) == pair[1],
            "unreduced_fraction_pair")
    return result


def read_field_bytes(raw, budget):
    b = budget_only(budget)
    _preflight(raw, b)

    def pairs(items):
        output = {}
        for key, value in items:
            b.check(type(key) is str and key not in output, "duplicate_json_key")
            output[key] = value
        return output

    def small_integer(text):
        b.check(len(text) <= 5, "json_integer_limit", "budget")
        return int(text)

    def forbidden_number(text):
        b.refuse("json_float_or_constant")

    try:
        payload = json.loads(raw.decode("ascii"), object_pairs_hook=pairs,
                             parse_int=small_integer, parse_float=forbidden_number,
                             parse_constant=forbidden_number)
    except (json.JSONDecodeError, UnicodeError):
        b.refuse("invalid_json")
    b.check(type(payload) is dict and set(payload) == KEYS, "field_schema_keys")
    b.check(payload["format"] == FORMAT and payload["profile"] == PROFILE, "field_format")
    dims = payload["dimensions"]
    b.check(type(dims) is list and len(dims) == 3
            and all(type(x) is int and 1 <= x <= 8 for x in dims), "declared_dimensions")
    d, K, V = dims
    b.check(type(payload["B_grid_bits"]) is int
            and 0 <= payload["B_grid_bits"] <= MAX_GRID_BITS, "declared_B_grid")
    b.check(type(payload["H"]) is list and len(payload["H"]) == d, "stored_H_rows")
    b.check(type(payload["B"]) is list and len(payload["B"]) == K, "stored_B_rows")
    b.check(type(payload["beta"]) is list and len(payload["beta"]) == K, "stored_beta_shape")

    def matrix(value, rows, cols):
        b.check(len(value) == rows, "stored_matrix_rows")
        output = []
        for row in value:
            b.check(type(row) is list and len(row) == cols, "stored_matrix_columns")
            output.append(tuple(_parse_fraction(x, b) for x in row))
        return tuple(output)

    field = Field(
        matrix(payload["H"], d, V),
        tuple(_parse_fraction(x, b) for x in payload["beta"]),
        matrix(payload["B"], K, V),
        _parse_fraction(payload["T"], b), _parse_fraction(payload["sigma"], b),
        _parse_fraction(payload["nu"], b), _parse_fraction(payload["delta"], b),
    )
    shape = validate_field(field, b)
    b.check(shape["alignment_bits"] == payload["B_grid_bits"], "stored_B_grid_mismatch")
    b.check(_canonical(payload, b) == raw, "noncanonical_field_bytes")
    return {"field": field, "budget": b.record(), "canonical_bytes_checked": True,
            "disk_readback_performed": False, "external_origin_authenticated": False,
            "binary64_representation_claimed": False}
