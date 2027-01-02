"""Strict bounded bytes representation for the exponential semantic field.

No inference, fitting, disk I/O, or scientific computation runs at import.
Reader does not invoke writer; shared validation and Fraction are disclosed.
"""
import json
from fractions import Fraction as F

from semantic_exponential_profile import Field, PROFILE

FORMAT = "semantic-feedback-exponential-field-bytes-v1"
MAX_BYTES, MAX_DEPTH, MAX_TOKENS, MAX_STRING = 65536, 12, 4096, 80
MAX_BITS, MAX_WORK = 128, 500000
TOP_KEYS = {"format", "profile", "dimensions", "p", "H", "beta", "B",
            "T", "sigma", "nu", "delta"}


class StorageRefusal(ValueError):
    def __init__(self, code, budget, category="input"):
        super().__init__(code)
        self.code, self.category, self.receipt = code, category, budget.record()


class StorageBudget:
    def __init__(self, limit=200000):
        if type(limit) is not int or not 1 <= limit <= MAX_WORK:
            raise ValueError("storage limit must be an int in [1, 500000]")
        self.limit, self.used, self.counts = limit, 0, {}

    def charge(self, name, amount=1):
        self.used += amount
        self.counts[name] = self.counts.get(name, 0)+amount
        if self.used > self.limit:
            raise StorageRefusal("storage_work_budget", self, "budget")

    def record(self):
        return {"limit": self.limit, "used": self.used, "counts": dict(self.counts)}


def _budget(budget):
    if budget is None:
        return StorageBudget()
    if type(budget) is not StorageBudget:
        raise TypeError("budget must be StorageBudget")
    return budget


def _need(ok, code, work, category="input"):
    work.charge("storage_check")
    if not ok:
        raise StorageRefusal(code, work, category)


def _fraction(value, work):
    _need(type(value) is F, "explicit_fraction_required", work)
    _need(max(abs(value.numerator).bit_length(), value.denominator.bit_length())
          <= MAX_BITS, "fraction_bits", work, "budget")
    return value


def _validate(field, work):
    _need(type(field) is Field, "field_type", work)
    _need(type(field.B) is tuple and 1 <= len(field.B) <= 8, "basis_shape", work)
    _need(type(field.B[0]) is tuple and 1 <= len(field.B[0]) <= 8, "class_shape", work)
    k, v = len(field.B), len(field.B[0])
    _need(type(field.H) is tuple and 1 <= len(field.H) <= 8, "H_shape", work)
    d = len(field.H)
    _need(type(field.beta) is tuple and len(field.beta) == k, "beta_shape", work)
    _need(type(field.p) is int and 1 <= field.p <= 53, "storage_precision", work)
    for name in ("T", "sigma", "nu", "delta"):
        value = _fraction(getattr(field, name), work)
        _need(value > 0, "positive_parameter", work)
    _need(field.delta < F(1, v), "delta_domain", work)
    for row in field.H:
        _need(type(row) is tuple and len(row) == v, "H_rectangular", work)
        for value in row:
            _fraction(value, work)
    for value in field.beta:
        _fraction(value, work)
    for row in field.B:
        _need(type(row) is tuple and len(row) == v, "B_rectangular", work)
        for value in row:
            _fraction(value, work)
            _need(value >= field.delta, "B_floor", work)
            _need((1 << field.p) % value.denominator == 0, "B_grid", work)
        work.charge("simplex_sum", v)
        _need(sum(row, F(0)) == 1, "B_simplex", work)
    return k, v, d


def _pair(value, work):
    work.charge("rational_encoding")
    return [str(value.numerator), str(value.denominator)]


def _hex(value, work):
    work.charge("binary64_encoding")
    floating = float(value)
    _need(F(*floating.as_integer_ratio()) == value, "B_binary64_not_exact", work)
    return floating.hex()


def _canonical(document, work):
    encoder = json.JSONEncoder(sort_keys=True, separators=(",", ":"),
                               ensure_ascii=True, allow_nan=False)
    chunks, total = [], 0
    for chunk in encoder.iterencode(document):
        part = chunk.encode("ascii")
        total += len(part)
        work.charge("json_encoding_byte", len(part))
        _need(total <= MAX_BYTES, "byte_budget", work, "budget")
        chunks.append(part)
    return b"".join(chunks)


def write_field_bytes(field, *, budget=None):
    """Emit canonical bytes; B is exact binary64, beta remains exact n/d."""
    work = _budget(budget)
    k, v, d = _validate(field, work)
    document = {
        "format": FORMAT, "profile": PROFILE,
        "dimensions": {"basis": k, "classes": v, "state": d}, "p": field.p,
        "H": [[_pair(x, work) for x in row] for row in field.H],
        "beta": [_pair(x, work) for x in field.beta],
        "B": [[{"q": _pair(x, work), "binary64_hex": _hex(x, work)}
               for x in row] for row in field.B],
    }
    for name in ("T", "sigma", "nu", "delta"):
        document[name] = _pair(getattr(field, name), work)
    raw = _canonical(document, work)
    return {"format": FORMAT, "data": raw, "byte_length": len(raw),
            "B_binary64_exact": True, "beta_representation": "exact_n_over_d",
            "stored_bytes_authenticated": False, "disk_readback_performed": False,
            "budget": work.record()}


def _preflight(raw, work):
    _need(type(raw) is bytes, "bytes_required", work)
    _need(0 < len(raw) <= MAX_BYTES, "byte_budget", work, "budget")
    work.charge("json_preflight_byte", len(raw))
    depth, tokens, string_length, quoted = 0, 0, 0, False
    for value in raw:
        if value > 127:
            raise StorageRefusal("ascii_required", work)
        if quoted:
            if value == 34:
                quoted = False
                tokens += 1
            elif value == 92 or value < 32:
                raise StorageRefusal("unescaped_ascii_strings_required", work)
            else:
                string_length += 1
                if string_length > MAX_STRING:
                    raise StorageRefusal("string_budget", work, "budget")
        elif value == 34:
            quoted, string_length = True, 0
        elif value in (123, 91):
            depth, tokens = depth+1, tokens+1
            if depth > MAX_DEPTH:
                raise StorageRefusal("depth_budget", work, "budget")
        elif value in (125, 93):
            depth -= 1
            if depth < 0:
                raise StorageRefusal("json_structure", work)
        elif value == 44:
            tokens += 1
        if tokens > MAX_TOKENS:
            raise StorageRefusal("token_budget", work, "budget")
    _need(not quoted and depth == 0, "json_structure", work)

def _load_document(raw, work):
    _preflight(raw, work)

    def integer(text):
        work.charge("json_integer")
        _need(len(text) <= 3 and text.isdecimal(), "json_integer_domain", work)
        return int(text)

    def noninteger(text):
        raise StorageRefusal("json_noninteger_forbidden", work)

    def pairs(items):
        work.charge("json_object_entry", len(items))
        result = {}
        for key, value in items:
            _need(key not in result, "duplicate_key", work)
            result[key] = value
        return result

    work.charge("json_parse_byte", len(raw))
    try:
        return json.loads(raw.decode("ascii"), parse_int=integer,
                          parse_float=noninteger, parse_constant=noninteger,
                          object_pairs_hook=pairs)
    except json.JSONDecodeError as error:
        raise StorageRefusal("invalid_json", work) from error


def _keys(obj, expected, work, code):
    _need(type(obj) is dict and set(obj) == expected, code, work)


def _decode_pair(value, work):
    _need(type(value) is list and len(value) == 2
          and all(type(x) is str for x in value), "rational_pair", work)
    integers = []
    for text in value:
        work.charge("rational_decoding")
        _need(1 <= len(text) <= 40, "rational_text_budget", work, "budget")
        unsigned = text[1:] if text.startswith("-") else text
        _need(bool(unsigned) and all("0" <= x <= "9" for x in unsigned),
              "rational_decimal", work)
        integer = int(text)
        _need(str(integer) == text, "rational_decimal_canonical", work)
        _need(abs(integer).bit_length() <= MAX_BITS, "fraction_bits", work, "budget")
        integers.append(integer)
    numerator, denominator = integers
    _need(denominator > 0, "positive_denominator", work)
    value = F(numerator, denominator)
    _need((value.numerator, value.denominator) == (numerator, denominator),
          "reduced_fraction_required", work)
    return value


def _decode_hex(text, value, work):
    _need(type(text) is str and 0 < len(text) <= 32, "binary64_hex_string", work)
    work.charge("binary64_decoding")
    try:
        floating = float.fromhex(text)
        numerator, denominator = floating.as_integer_ratio()
    except (ValueError, OverflowError) as error:
        raise StorageRefusal("finite_binary64_required", work) from error
    _need(floating.hex() == text, "canonical_binary64_hex_required", work)
    _need(F(numerator, denominator) == value, "B_binary64_mismatch", work)


def read_field_bytes(raw, *, budget=None):
    """Strict reader: exact schema, canonical n/d, grid and independent hex checks."""
    work = _budget(budget)
    document = _load_document(raw, work)
    _keys(document, TOP_KEYS, work, "top_level_schema")
    _need(document["format"] == FORMAT and document["profile"] == PROFILE,
          "format_or_profile", work)
    dimensions = document["dimensions"]
    _keys(dimensions, {"basis", "classes", "state"}, work, "dimension_schema")
    for value in dimensions.values():
        _need(type(value) is int and 1 <= value <= 8, "dimension_domain", work)
    k, v, d = (dimensions[name] for name in ("basis", "classes", "state"))
    _need(type(document["p"]) is int and 1 <= document["p"] <= 53,
          "storage_precision", work)
    _need(type(document["H"]) is list and len(document["H"]) == d, "H_shape", work)
    H = []
    for row in document["H"]:
        _need(type(row) is list and len(row) == v, "H_rectangular", work)
        H.append(tuple(_decode_pair(value, work) for value in row))
    _need(type(document["beta"]) is list and len(document["beta"]) == k,
          "beta_shape", work)
    beta = tuple(_decode_pair(value, work) for value in document["beta"])
    _need(type(document["B"]) is list and len(document["B"]) == k, "B_shape", work)
    B, hex_rows = [], []
    for row in document["B"]:
        _need(type(row) is list and len(row) == v, "B_rectangular", work)
        values, hexes = [], []
        for entry in row:
            _keys(entry, {"q", "binary64_hex"}, work, "B_entry_schema")
            value = _decode_pair(entry["q"], work)
            _decode_hex(entry["binary64_hex"], value, work)
            values.append(value)
            hexes.append(entry["binary64_hex"])
        B.append(tuple(values))
        hex_rows.append(tuple(hexes))
    scalars = {name: _decode_pair(document[name], work)
               for name in ("T", "sigma", "nu", "delta")}
    field = Field(H=tuple(H), beta=beta, B=tuple(B), p=document["p"], **scalars)
    _need(_validate(field, work) == (k, v, d), "declared_shape_mismatch", work)
    _need(_canonical(document, work) == raw, "canonical_bytes_required", work)
    return {"format": FORMAT, "field": field, "canonical_bytes": raw,
            "byte_length": len(raw), "B_binary64_hex": tuple(hex_rows),
            "representation_roundtrip_verified": True,
            "stored_bytes_authenticated": False, "disk_readback_performed": False,
            "beta_representation": "exact_n_over_d", "budget": work.record()}
