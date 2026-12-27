"""Inert decoding of the fixed public B2 projection; no candidate imports."""
from fractions import Fraction as F
import hashlib
import json
import struct


def need(condition, message):
    if not condition:
        raise ValueError(message)


def word(value):
    need(type(value) is str and len(value) == 16 and all(c in "0123456789abcdef" for c in value),
         "canonical original binary64 word")
    bits = int(value, 16)
    exponent = (bits >> 52) & 2047
    need(exponent != 2047, "finite word")
    fraction = bits & ((1 << 52) - 1)
    mantissa = fraction if exponent == 0 else (1 << 52) + fraction
    power = -1074 if exponent == 0 else exponent - 1075
    exact = F(mantissa << power) if power >= 0 else F(mantissa, 1 << -power)
    return -exact if bits >> 63 else exact


def projected_float(value):
    need(type(value) is float, "stored public JSON float required")
    encoded = struct.pack(">d", value).hex()
    return {"public_JSON_value": value, "reencoded_word": encoded, "exact": word(encoded),
            "provenance": "PUBLIC_JSON_F64_PROJECTION_NOT_ORIGINAL_TYPED_CAPTURE"}


def fraction(value):
    need(type(value) is dict and set(value) == {"numerator", "denominator"}, "original Fraction projection")
    n, d = value["numerator"], value["denominator"]
    need(type(n) is str and type(d) is str and len(n) < 8192 and len(d) < 8192,
         "bounded rational strings")
    ni, di = int(n), int(d)
    need(str(ni) == n and str(di) == d and di > 0, "canonical numerator/denominator")
    value = F(ni, di)
    need(str(value.numerator) == n and str(value.denominator) == d, "reduced rational projection")
    return value


def unique_pairs(items):
    need(type(items) is list and 1 <= len(items) <= 64, "retained native list-of-pairs")
    result = {}
    for item in items:
        need(type(item) is list and len(item) == 2 and type(item[0]) is str, "pair shape")
        need(item[0] not in result, "duplicate native field")
        result[item[0]] = item[1]
    return result


def array_words(descriptor, count):
    need(type(descriptor) is dict and set(descriptor) == {
        "schema", "dtype", "shape", "bytes", "data_hex", "sha256", "typed_original_retained_separately"},
        "complete original array descriptor")
    need(descriptor["schema"] == "ndu.modal4.public-array-words.v1"
         and descriptor["dtype"] == "<f8" and descriptor["shape"] == [count]
         and descriptor["bytes"] == 8 * count and descriptor["typed_original_retained_separately"] is True,
         "fixed original little-endian array ABI")
    hx = descriptor["data_hex"]
    need(type(hx) is str and len(hx) == 16 * count
         and all(c in "0123456789abcdef" for c in hx), "complete original array hex")
    raw = bytes.fromhex(hx)
    need(hashlib.sha256(raw).hexdigest() == descriptor["sha256"], "original raw byte SHA")
    words = tuple(raw[j:j + 8][::-1].hex() for j in range(0, len(raw), 8))
    return {"original_descriptor": descriptor, "raw_bytes": raw,
            "big_endian_words": words, "exact_values": tuple(word(x) for x in words)}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                    ensure_ascii=True, allow_nan=False).encode()).hexdigest()


def fees(value, policy, visible):
    expected_fields = {"static_total", "terminal", "current", "dynamic_root", "critic",
                       "resource_policy_sha256", "old_fee_record_sha256", "hardware_time_calibrated"}
    need(type(value) is dict and set(value) == expected_fields, "full original fee mapping")
    out = {}
    for key, count in (("static_total", 16), ("terminal", 4), ("current", 4)):
        need(type(value[key]) is list and len(value[key]) == count, "original fee list")
        out[key] = tuple(fraction(x) for x in value[key])
    for key in ("dynamic_root", "critic"):
        out[key] = fraction(value[key])
    for key in ("resource_policy_sha256", "old_fee_record_sha256", "hardware_time_calibrated"):
        out[key] = value[key]
    p = F(1, 2000)
    e = F(1297036692682703, 288230376151711744)
    r = F(1297036692682703, 144115188075855872)
    extra = F(3458764513820541, 2305843009213693952)
    need(fraction(policy["emit"]) == e and fraction(policy["refine"]) == r
         and fraction(policy["extra"]) == extra, "unchanged original fee words")
    need(digest(policy["value"]) == policy["identity"], "original fee policy identity")
    common = F(1, 1024) + F(visible, 1 << 24) + extra
    expected = {"static_total": tuple(6 * p + e + common + m.bit_count() * p for m in range(16)),
                "terminal": (e + p,) * 4, "current": (r,) * 4,
                "dynamic_root": 11 * p + common, "critic": p,
                "resource_policy_sha256": policy["identity"],
                "old_fee_record_sha256": policy["value"]["old_fee_source_sha256"],
                "hardware_time_calibrated": False}
    need(out == expected, "all original fees unchanged")
    plain = {k: ([str(x) for x in v] if type(v) is tuple else str(v) if type(v) is F else v)
             for k, v in out.items()}
    return out, digest(plain)
