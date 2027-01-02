"""Deterministic fee ACT R1 panel construction; no fit, RNG or native call.

The 8,525 saved entries retain their exact rational probabilities and original
Q16 actions. Only this new qualification converts those probabilities to
binary64 with an explicit integer round-to-nearest/even operation.
"""
import hashlib
import json
from fractions import Fraction

K = 1 << 16
F = 10000
FEES = (0, 1, 5, 10, 50)
MIN_BITS = 0x3F80000000000000
MAX_BITS = 0x3FEFC00000000000
ADJACENT_PIN = (5042773, "b92c17b80dd501511547e751d4b8548a3c36f9c383496ac59780b199526cd8ad")
FORECAST_CAPTURE_PIN = (2569944, "69d7ca007d3d8d6ff59190632fdf249f215378a2da07c4f82104490dfc45e232")
FORECAST_ROWS = (
    (0, "000000000000e03f", "4cfa5b42ca669328764e67cd9a34bb8f90b16ed7ca8d85e8443783d7ccce15ed"),
    (2, "acaaaaaaaaaada3f", "4bd1a7f9d5a6fd39b8951e41227104982891247dd703f795534606a15c07899a"),
    (4, "c36156d3f40f9f3f", "2b679309786513af299c285f44077179e620c42a2988411fbd51916cc8ab3086"),
)
GROUP_COUNTS = {
    "saved_rational": 8525, "original_forecast": 15,
    "domain_neighbors": 30, "deadzone_neighbors": 19,
    "signed_brackets": 12, "bad_probability": 14, "bad_fee": 5,
    "bad_header": 3, "core_length": 7, "abi_extent": 2, "abi_alias": 1,
}
TOTAL_CASES = 8633
ABI_ONLY = 3
EXPECTED_EVALUATIONS_PER_REFERENCE = 8630
NUMERIC_INPUTS = 8591
SAVED_SUCCESS_REQUIRED = 8525
FORECAST_SUCCESS_REQUIRED = 15
EPSILON = Fraction(53176125677117479943179517,
                   170141183460469231731687303715884105728)


def need(ok, message):
    if type(ok) is not bool or not ok:
        raise ValueError(message)


def strict_json(raw):
    need(type(raw) is bytes, "JSON raw byte input")
    def pairs(items):
        out = {}
        for key, value in items:
            need(type(key) is str and key not in out, "unique JSON keys")
            out[key] = value
        return out
    def bad(value):
        raise ValueError("non-finite JSON constant: " + value)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=bad)


def ratio(value):
    need(type(value) is list and len(value) == 2
         and all(type(x) is str and len(x) <= 80 for x in value),
         "two exact integer strings")
    n, d = (int(x) for x in value)
    need(str(n) == value[0] and str(d) == value[1] and d > 0,
         "canonical integer strings")
    out = Fraction(n, d)
    need(out.numerator == n and out.denominator == d, "reduced rational input")
    return out


def decode_probability(bits):
    need(type(bits) is int and 0 < bits < 0x3FF0000000000000,
         "positive normal probability word")
    exponent, fraction = (bits >> 52) & 2047, bits & ((1 << 52)-1)
    need(1 <= exponent <= 1022, "finite normal probability")
    return Fraction((1 << 52)+fraction, 1 << (1075-exponent))


def enclosing_binary64(q):
    """Return exact downward/upward binary64 words, then the RNE word."""
    need(type(q) is Fraction and Fraction(1, 128) <= q <= Fraction(127, 128),
         "rational qualification domain")
    n, d = q.numerator, q.denominator
    exponent = n.bit_length()-d.bit_length()
    if exponent >= 0:
        if n < d << exponent:
            exponent -= 1
    elif n << (-exponent) < d:
        exponent -= 1
    need(-7 <= exponent <= -1, "binary64 normal exponent")
    mantissa, remainder = divmod(n << (52-exponent), d)
    need(1 << 52 <= mantissa < 1 << 53, "unrounded significand")
    down = ((exponent+1023) << 52)+(mantissa-(1 << 52))
    up = down+int(remainder != 0)
    nearest = down+int(2*remainder > d or (2*remainder == d and bool(mantissa & 1)))
    need(decode_probability(down) <= q <= decode_probability(up),
         "rational inside adjacent binary64 words")
    if remainder:
        need(up == down+1, "adjacent floating words")
    need(abs(decode_probability(nearest)-q) <= EPSILON,
         "RNE projection inside the separately saved conditional probability bound")
    return down, up, nearest


def request(bits, fee, version=1, magic=b"FEEINR01"):
    need(type(bits) is type(fee) is type(version) is int
         and 0 <= bits < 1 << 64 and 0 <= fee < 1 << 64
         and 0 <= version < 1 << 64 and type(magic) is bytes and len(magic) == 8,
         "complete raw input words")
    return magic+version.to_bytes(8, "little")+bits.to_bytes(8, "little")+fee.to_bytes(8, "little")


def build(adjacent_raw, forecast_raw):
    need((len(adjacent_raw), hashlib.sha256(adjacent_raw).hexdigest()) == ADJACENT_PIN,
         "exact original saved probability input")
    saved = strict_json(adjacent_raw)
    records = saved["records"]
    need(type(records) is list and len(records) == 8525, "all original 8,525 records")
    need(saved["conditional_only_not_new_forecast_or_native_qualification"] is True,
         "preserve original conditional scope")
    forecast = strict_json(forecast_raw)
    need(forecast["schema"] == "fee-act.three-original-forecast-inputs.r0"
         and forecast["source_capture"] == {"bytes": FORECAST_CAPTURE_PIN[0],
                                            "sha256": FORECAST_CAPTURE_PIN[1]},
         "original forecast capture identity")
    rows = forecast["cases"]
    need(type(rows) is list and len(rows) == 3, "three original forecasts")
    cases = []
    def add(group, source, requirement, origin, output_bytes=96, workspace_bytes=0,
            layout="disjoint"):
        need(type(source) is bytes and len(source) <= 98
             and type(output_bytes) is int and 0 <= output_bytes <= 98
             and type(workspace_bytes) is int and 0 <= workspace_bytes <= 1,
             "bounded panel buffers")
        ordinal = len(cases)
        output = bytes((0xA5+ordinal+7*j) & 255 for j in range(output_bytes))
        workspace = bytes((0x5A+ordinal+j) & 255 for j in range(workspace_bytes))
        cases.append({"ordinal": ordinal, "group": group, "requirement": requirement,
                      "layout": layout, "source": source,
                      "output_before": output, "workspace_before": workspace,
                      "origin": origin})
    identities = set()
    probability_by_prefix = {}
    for index, row in enumerate(records):
        word, depth, prefix, action = (row[k] for k in ("word", "depth", "prefix", "stored_action"))
        need(all(type(x) is int for x in (word, depth, prefix, action))
             and (1 << 22) <= word <= 3*(1 << 22) and 0 <= depth <= 4
             and 0 <= prefix < 1 << depth and -K < action < K,
             "original parameter/prefix/action types and ranges")
        fee_exact, q = ratio(row["fee"]), ratio(row["exact_probability"])
        fee_scaled = fee_exact*F
        need(fee_scaled.denominator == 1 and fee_scaled.numerator in FEES,
             "one of five exact fee values")
        fee = fee_scaled.numerator
        identity = (word, depth, prefix, fee)
        need(identity not in identities, "no lost or duplicated saved record")
        identities.add(identity)
        key = (word, depth, prefix)
        if key in probability_by_prefix:
            need(probability_by_prefix[key] == q, "same saved probability across fees")
        probability_by_prefix[key] = q
        need(row["conditional_unique_grid_optimum"] is True, "original conditional action record")
        down, up, bits = enclosing_binary64(q)
        add("saved_rational", request(bits, fee), "success",
            {"original_index": index, "word": word, "depth": depth, "prefix": prefix,
             "exact_probability": row["exact_probability"], "stored_action": action,
             "projection_down_bits_hex": format(down, "016x"),
             "projection_up_bits_hex": format(up, "016x"),
             "projection_rne_bits_hex": format(bits, "016x")})
    words = sorted({x[0] for x in identities})
    need(len(words) == 55 and len(probability_by_prefix) == 1705, "55 by 31 prefixes")
    need(identities == {(word, depth, prefix, fee) for word in words
                        for depth in range(5) for prefix in range(1 << depth) for fee in FEES},
         "complete fixed 55 by 31 by 5 saved panel")
    for row, (ordinal, raw_hex, raw_sha) in zip(rows, FORECAST_ROWS):
        need(row["original_ordinal"] == ordinal and type(row["original_ordinal"]) is int
             and row["repeat"] == 0 and type(row["repeat"]) is int,
             "original forecast ordinal/repeat")
        raw = bytes.fromhex(row["output_after_hex"])
        payload = bytes.fromhex(row["payload_hex"])
        need(len(raw) == 72 and raw[:32] == raw[40:] == b"\xc7"*32
             and raw[32:40] == payload and payload.hex() == raw_hex
             and len(payload) == 8 and hashlib.sha256(payload).hexdigest() == raw_sha,
             "unaltered original 72-byte capture and 8-byte forecast")
        bits = int.from_bytes(payload, "little")
        need(MIN_BITS <= bits <= MAX_BITS, "actual original forecast inside new R1 domain")
        for fee in FEES:
            add("original_forecast", request(bits, fee), "success",
                {"original_ordinal": ordinal, "repeat": 0, "payload_sha256": raw_sha,
                 "raw_probability_bits_hex": format(bits, "016x")})
    for bits in (MIN_BITS-1, MIN_BITS, MIN_BITS+1, MAX_BITS-1, MAX_BITS, MAX_BITS+1):
        for fee in FEES:
            add("domain_neighbors", request(bits, fee),
                "numeric" if MIN_BITS <= bits <= MAX_BITS else "core_refusal",
                {"raw_probability_bits_hex": format(bits, "016x")})
    half = 0x3FE0000000000000
    for bits in (half-1, half, half+1):
        add("deadzone_neighbors", request(bits, 0), "numeric", {"fee": 0, "half_relation": bits-half})
    for fee in FEES[1:]:
        for direction in (-1, 1):
            threshold = Fraction(F+direction*fee, 2*F)
            down, up, _ = enclosing_binary64(threshold)
            need(down != up, "positive-fee threshold is non-dyadic, never invent an exact tie")
            for label, bits in (("below", down), ("above", up)):
                add("deadzone_neighbors", request(bits, fee), "numeric",
                    {"fee": fee, "direction": direction, "relation": label,
                     "threshold": [str(threshold.numerator), str(threshold.denominator)]})
    for center in (0x3FD0000000000000, 0x3FE8000000000000):
        for bits in (center-1, center, center+1):
            for fee in (0, 50):
                add("signed_brackets", request(bits, fee), "numeric",
                    {"center_bits_hex": format(center, "016x"), "ulp_offset": bits-center})
    bad_words = (0, 1 << 63, 1, (1 << 52)-1, 1 << 52,
                 0xBFE0000000000000, 0x3FF0000000000000, 0x3FF0000000000001,
                 0x7FEFFFFFFFFFFFFF, 0x7FF0000000000000, 0xFFF0000000000000,
                 0x7FF8000000000001, 0x7FF0000000000001, 0xFFF8000000000001)
    for bits in bad_words:
        add("bad_probability", request(bits, 0), "core_refusal", {"raw_bits_hex": format(bits, "016x")})
    for fee in (2, 49, 51, 10000, (1 << 64)-1):
        add("bad_fee", request(half, fee), "core_refusal", {"raw_fee": str(fee)})
    for version, magic in ((1, b"GEEINR01"), (0, b"FEEINR01"), (2, b"FEEINR01")):
        add("bad_header", request(half, 0, version, magic), "core_refusal",
            {"version": version, "magic_hex": magic.hex()})
    ordinary = request(half, 0)
    for n in (0, 31, 33):
        add("core_length", (ordinary+b"\x5c")[:n], "core_refusal", {"source_bytes": n})
    for n in (0, 95, 97):
        add("core_length", ordinary, "core_refusal", {"output_bytes": n}, output_bytes=n)
    add("core_length", ordinary, "core_refusal", {"workspace_bytes": 1}, workspace_bytes=1)
    add("abi_extent", ordinary+b"\x5c"*66, "abi_refusal", {"source_bytes": 98})
    add("abi_extent", ordinary, "abi_refusal", {"output_bytes": 98}, output_bytes=98)
    add("abi_alias", ordinary, "abi_refusal", {"source_offset": 0, "output_offset": 8},
        layout="source_output_overlap")
    observed = {group: sum(c["group"] == group for c in cases) for group in GROUP_COUNTS}
    need(observed == GROUP_COUNTS and len(cases) == TOTAL_CASES, "frozen complete panel count")
    need(sum(c["requirement"] == "abi_refusal" for c in cases) == ABI_ONLY
         and sum(c["requirement"] in ("success", "numeric") for c in cases) == NUMERIC_INPUTS,
         "separate Core numerical, Core refusal and ABI-only scopes")
    return cases
