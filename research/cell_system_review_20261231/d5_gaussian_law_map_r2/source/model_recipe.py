"""Versioned D5 hazard-prior recipe; pure bytes, no owner or native execution."""
from fractions import Fraction
import hashlib
import struct

PROFILE = "d5-hazard-uniform33-fresh-seed-r0"
Q24 = 1 << 24
LOW_WORD, HIGH_WORD = Q24 // 4, 3 * Q24 // 4
MODEL_BYTES = 1712
BASE_SHA256 = "49527fd80942777109b922a5168c85e4375a3e8a1cf5a543ea0aaece2c643525"
CORE_SHA256 = "522c41deeb3846e587ccc004b846cc3a1fcbfd97d794b6d45b45146002c564f4"
P_RULE_SHA256 = "b675c739c9b95aebdd95a0c9de1eb70aadb0e6a4d616154942ebcd5ca92ab5b1"
H_RULE_SHA256 = "961d9cce0831c2d17d35d167fc96a93769e598daf0059d1cb741a4aa4089a6d1"
OFFSETS = (128, 392, 656, 920, 1184, 1448)
ID_DOMAIN = b"hepta.d5-hazard.fresh-gaussian-model.r0\0"
ONE = Fraction(1)


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def positive_normal(bits):
    require(type(bits) is int and 0 <= bits < 1 << 64, "u64 word")
    exp, mantissa = (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    require(bits >> 63 == 0 and 1 <= exp <= 2046, "positive normal binary64")
    power = exp - 1075
    integer = (1 << 52) + mantissa
    return Fraction(integer << power) if power >= 0 else Fraction(integer, 1 << -power)


def round_positive_normal(q):
    """One exact rational to binary64 round-to-nearest, ties to even."""
    require(type(q) is Fraction and q > 0, "positive Fraction")
    n, d = q.numerator, q.denominator
    require(max(n.bit_length(), d.bit_length()) <= 4096, "rounding input bit cap")
    exponent = n.bit_length() - d.bit_length()
    below = (n < d << exponent) if exponent >= 0 else (n << -exponent < d)
    if below:
        exponent -= 1
    require(-1022 <= exponent <= 1023, "normal input range")
    shift = 52 - exponent
    if shift >= 0:
        n <<= shift
    else:
        d <<= -shift
    significand, remainder = divmod(n, d)
    if 2 * remainder > d or (2 * remainder == d and significand & 1):
        significand += 1
    if significand == 1 << 53:
        significand >>= 1
        exponent += 1
    require(1 << 52 <= significand < 1 << 53 and exponent <= 1023,
            "normal rounded result")
    return ((exponent + 1023) << 52) | (significand - (1 << 52))


def checked_word(word):
    require(type(word) is int and LOW_WORD <= word <= HIGH_WORD,
            "Q24 lambda word in [1/4,3/4]")
    return Fraction(word, Q24)


def density_ratio(lam, h):
    require(type(lam) is Fraction and type(h) is Fraction,
            "exact density arguments")
    require(Fraction(1, 4) <= lam <= Fraction(3, 4) and 0 <= h <= Fraction(1, 2),
            "density domain")
    # rho_lambda(h) / 2: the original h rule integrates normalized 2 dh.
    return 2 * (1 - lam) * (1 - 2 * h) + 4 * lam * h


def base_arrays(raw):
    require(type(raw) is bytes and len(raw) == MODEL_BYTES and sha(raw) == BASE_SHA256,
            "complete original base identity")
    require(raw[:8] == b"GPMODR00" and struct.unpack_from("<3Q", raw, 8) == (1, 33, 64),
            "original model header")
    require(raw[64:96].hex() == P_RULE_SHA256 and raw[96:128].hex() == H_RULE_SHA256,
            "original normalized rule identities")
    words = tuple(struct.unpack_from("<33Q", raw, offset) for offset in OFFSETS)
    values = tuple(tuple(positive_normal(x) for x in row) for row in words)
    p, pc, h, hc, wp, wh = values
    for i in range(33):
        require(Fraction(1, 2) < p[i] < 1 - Fraction(1, 2048), "p support")
        require(Fraction(1, 2048) < h[i] < Fraction(1, 2), "h support")
        require(words[1][i] == round_positive_normal(1 - p[i]) and
                words[3][i] == round_positive_normal(1 - h[i]), "RNE complements")
        require(Fraction(1, 1 << 20) <= wp[i] <= 1 and
                Fraction(1, 1 << 20) <= wh[i] <= 1, "positive ABI weights")
    return words, values


def build_model(base, word):
    """Return a new immutable model/descriptor. No existing state is accepted."""
    lam = checked_word(word)
    words, values = base_arrays(base)
    raw = bytearray(base)
    new_h = []
    for i, (h, w) in enumerate(zip(values[2], values[5])):
        factor = density_ratio(lam, h)
        require(Fraction(1, 2) <= factor <= Fraction(3, 2), "positive density factor")
        rounded = round_positive_normal(w * factor)
        require(Fraction(1, 1 << 20) <= positive_normal(rounded) <= 1,
                "new weight outside original numeric ABI")
        struct.pack_into("<Q", raw, OFFSETS[5] + 8 * i, rounded)
        new_h.append(rounded)
    raw[32:64] = b"\0" * 32
    tag = hashlib.sha256(ID_DOMAIN + PROFILE.encode("ascii") + b"\0" +
                         struct.pack("<Q", word) + bytes.fromhex(BASE_SHA256) +
                         bytes.fromhex(CORE_SHA256) + bytes(raw)).digest()
    raw[32:64] = tag
    result = bytes(raw)
    require(result[:32] == base[:32] and result[64:1448] == base[64:1448],
            "only explicit tag and hazard weights may change")
    descriptor = {
        "schema": "hepta.d5-gaussian.new-model-descriptor.r0",
        "profile": PROFILE,
        "lambda_q24_word": word,
        "lambda_denominator": Q24,
        "model_bytes": MODEL_BYTES,
        "full_model_sha256": sha(result),
        "opaque_model_tag_hex": tag.hex(),
        "base_full_model_sha256": BASE_SHA256,
        "core_source_sha256": CORE_SHA256,
        "basis_rule_sha256": [P_RULE_SHA256, H_RULE_SHA256],
        "weight_recipe": "RN64_exact_fraction(base_wh * rho_lambda(h_literal) / 2)",
        "float_weights_renormalized": False,
        "requested_initial_cursor": 0,
        "native_history_bit_order": "first_observation_is_least_significant_bit",
        "new_task_seed_only": True,
        "owner_authority_granted": False,
        "native_execution_qualified_by_constructor": False,
    }
    return result, descriptor


def exact_descriptor_equal(actual, expected):
    """No bool/int/float equivalence, subclasses, extra keys, or unknown value types."""
    if type(actual) is not type(expected):
        return False
    if type(expected) is dict:
        if any(type(k) is not str for k in actual) or any(type(k) is not str for k in expected):
            return False
        return actual.keys() == expected.keys() and all(
            exact_descriptor_equal(actual[k], expected[k]) for k in expected)
    if type(expected) is list:
        return len(actual) == len(expected) and all(
            exact_descriptor_equal(a, b) for a, b in zip(actual, expected))
    if type(expected) in (str, int, bool, type(None)):
        return actual == expected
    return False


def verify_model(raw, descriptor, *, base, word):
    expected, expected_descriptor = build_model(base, word)
    require(type(raw) is bytes and raw == expected, "complete model bytes mismatch")
    require(type(descriptor) is dict and exact_descriptor_equal(descriptor, expected_descriptor),
            "complete recipe descriptor mismatch")
    return True


def native_history_code(history):
    require(type(history) in (tuple, list) and len(history) <= 64, "bounded history")
    result = 0
    for t, sign in enumerate(history):
        require(type(sign) is int and sign in (-1, 1), "exact signed observation")
        result |= int(sign == 1) << t
    return result
