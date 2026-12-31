"""Exact feature-message reference. No body forward, training, or owner authority."""
from fractions import Fraction as F
import hashlib
import json
import math
import struct
import sys

DIM = 8
CLASSES = 10
CAP = 16
PACKET = struct.Struct("<4sBBBBI32sH")
STREAM_MAGIC = b"HFCSTR1\0"
U = F(1, 1 << 53)
MU = F(1, 1 << 1075)
MAX_F64 = F.from_float(sys.float_info.max)


class ContractError(ValueError):
    pass


class OutOfRange(ContractError):
    pass


def require(condition, message):
    if not condition:
        raise ContractError(message)


def rational(value):
    require(type(value) in (int, F), "exact integer/Fraction required")
    return F(value)


def exact_f64(value):
    require(type(value) is float and math.isfinite(value), "finite binary64 required")
    return F.from_float(value)


def frac_json(value):
    return [str(value.numerator), str(value.denominator)]


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def model_head(raw):
    require(len(raw) == 166 * 8, "exactly 166 binary64 parameters required")
    values = struct.unpack("<166d", raw)
    require(all(math.isfinite(x) for x in values), "nonfinite parameter")
    weights = tuple(tuple(values[76 + i * CLASSES + c] for c in range(CLASSES))
                    for i in range(DIM))
    bias = tuple(values[156 + c] for c in range(CLASSES))
    return weights, bias


def exact_parameters(weights, bias):
    return (tuple(tuple(exact_f64(x) for x in row) for row in weights),
            tuple(exact_f64(x) for x in bias))


def exact_head(features, weights, bias):
    require(len(features) == DIM, "feature width")
    return tuple(bias[c] + sum((weights[i][c] * features[i]
                               for i in range(DIM)), F(0))
                 for c in range(CLASSES))


def f64_head(features, weights, bias):
    require(len(features) == DIM and all(math.isfinite(x) for x in features),
            "finite full feature vector")
    output = []
    for c in range(CLASSES):
        value = bias[c]
        for i in range(DIM):
            product = features[i] * weights[i][c]
            value = value + product
            require(math.isfinite(product) and math.isfinite(value),
                    "binary64 head overflow/nonfinite")
        output.append(value)
    return tuple(output)


def first_argmax(scores):
    require(len(scores) == CLASSES, "score width")
    best = 0
    for c in range(1, CLASSES):
        if scores[c] > scores[best]:
            best = c
    return best


def certified_choice(scores, delta):
    best = first_argmax(scores)
    margin = min(scores[best] - scores[c] for c in range(CLASSES) if c != best)
    return best, margin, margin > 2 * delta


def uniform_roundoff(weights, bias, ranges):
    """RN binary64 bound includes half-subnormal absolute errors."""
    require(len(ranges) == DIM, "range width")
    magnitudes = tuple(max(abs(lo), abs(hi)) for lo, hi in ranges)
    errors, magnitude_bounds = [], []
    for c in range(CLASSES):
        current_bound, error = abs(bias[c]), F(0)
        require(current_bound <= MAX_F64 / 4, "bias lacks overflow headroom")
        for i in range(DIM):
            exact_product_bound = abs(weights[i][c]) * magnitudes[i]
            require(exact_product_bound <= MAX_F64 / 4,
                    "product lacks overflow headroom")
            product_error = U * exact_product_bound + MU
            rounded_product_bound = exact_product_bound + product_error
            exact_addition_bound = current_bound + rounded_product_bound
            require(exact_addition_bound <= MAX_F64 / 4,
                    "partial sum lacks overflow headroom")
            addition_error = U * exact_addition_bound + MU
            error += product_error + addition_error
            current_bound = exact_addition_bound + addition_error
        errors.append(error)
        magnitude_bounds.append(current_bound)
    return max(errors), tuple(errors), tuple(magnitude_bounds)


def coefficients(weights, ranges):
    return tuple(max(abs(weights[i][c]) for c in range(CLASSES))
                 * (ranges[i][1] - ranges[i][0]) / 2 for i in range(DIM))


def allocate_bits(amplitudes, delta, roundoff):
    require(len(amplitudes) == DIM and all(x >= 0 for x in amplitudes),
            "nonnegative amplitudes")
    budget = delta - roundoff
    if budget < 0 or sum((a / (1 << CAP) for a in amplitudes), F(0)) > budget:
        return None
    bits = [0] * DIM
    residual = sum(amplitudes, F(0))
    while residual > budget:
        eligible = [i for i in range(DIM) if bits[i] < CAP and amplitudes[i] > 0]
        require(bool(eligible), "feasible allocation exhausted")
        i = max(eligible, key=lambda j: (amplitudes[j] / (1 << (bits[j] + 1)), -j))
        reduction = amplitudes[i] / (1 << (bits[i] + 1))
        bits[i] += 1
        residual -= reduction
    return tuple(bits)


def validate_bits(bits):
    require(len(bits) == DIM and all(type(b) is int and 0 <= b <= CAP for b in bits),
            "eight bounded integer bit counts")


def quantize(features, ranges, bits):
    validate_bits(bits)
    require(len(features) == DIM and len(ranges) == DIM, "codec width")
    indices = []
    for x, (lo, hi), b in zip(features, ranges, bits):
        require(lo <= hi, "reversed range")
        if x < lo or x > hi:
            raise OutOfRange("feature outside frozen exposure range")
        if lo == hi:
            require(x == lo and b == 0, "constant feature contract")
            indices.append(0)
            continue
        position = (x - lo) * (1 << b) / (hi - lo)
        index = min((1 << b) - 1, position.numerator // position.denominator)
        require(0 <= index < (1 << b), "quantizer index")
        indices.append(index)
    return tuple(indices)


def reconstruct(indices, ranges, bits):
    validate_bits(bits)
    require(len(indices) == DIM and len(ranges) == DIM, "decode width")
    result = []
    for index, (lo, hi), b in zip(indices, ranges, bits):
        require(type(index) is int and 0 <= index < (1 << b), "invalid bin")
        require(lo <= hi and (lo != hi or b == 0), "range/bit contract")
        result.append(lo if lo == hi else lo + F(2 * index + 1, 2 * (1 << b)) * (hi - lo))
    return tuple(result)


def pack_indices(indices, bits):
    validate_bits(bits)
    require(len(indices) == DIM, "index width")
    encoded, offset = 0, 0
    for index, b in zip(indices, bits):
        require(type(index) is int and 0 <= index < (1 << b), "invalid packed bin")
        encoded |= index << offset
        offset += b
    return encoded.to_bytes((offset + 7) // 8, "little")


def unpack_indices(payload, bits):
    validate_bits(bits)
    total = sum(bits)
    require(len(payload) == (total + 7) // 8, "compressed payload length")
    encoded = int.from_bytes(payload, "little")
    require(encoded >> total == 0, "nonzero padding bits")
    result, offset = [], 0
    for b in bits:
        result.append((encoded >> offset) & ((1 << b) - 1))
        offset += b
    return tuple(result)


def raw_payload(features):
    require(len(features) == DIM and all(type(x) is float and math.isfinite(x) for x in features),
            "raw finite binary64 features")
    return struct.pack("<8d", *features)


def unpack_raw(payload):
    require(len(payload) == 64, "raw feature payload must have 64 bytes")
    values = struct.unpack("<8d", payload)
    require(all(math.isfinite(x) for x in values), "raw nonfinite feature")
    return values


def frame(split, sample, context_sha, mode, payload, mask=255):
    require(type(split) is int and split in (0, 1, 2), "split ID")
    require(type(sample) is int and 0 <= sample < 1 << 32, "sample ID")
    require(mask == 255 and type(mask) is int, "only complete observed feature mask admitted")
    require(mode in (0, 1) and type(mode) is int, "mode")
    require(len(context_sha) == 64, "context hash width")
    context = bytes.fromhex(context_sha)
    require(len(context) == 32 and len(payload) <= 64, "context/payload bounds")
    if mode == 1:
        unpack_raw(payload)
    return PACKET.pack(b"HCQ1", 1, mode, split, mask, sample, context, len(payload)) + payload


def unframe(encoded, expected_split, expected_sample, expected_context_sha):
    require(len(encoded) >= PACKET.size, "truncated header")
    magic, version, mode, split, mask, sample, context, n = PACKET.unpack(encoded[:PACKET.size])
    require(magic == b"HCQ1" and version == 1 and mode in (0, 1), "header contract")
    require(mask == 255, "unsupported mask")
    require((split, sample) == (expected_split, expected_sample), "identity mismatch")
    require(context.hex() == expected_context_sha, "context mismatch")
    require(n <= 64 and len(encoded) == PACKET.size + n, "frame length")
    if mode == 1:
        unpack_raw(encoded[PACKET.size:])
    return mode, encoded[PACKET.size:]


def stream_prefix(context):
    encoded = canonical(context)
    require(len(encoded) <= 65536, "bounded context")
    return STREAM_MAGIC + struct.pack("<I", len(encoded)) + encoded


def read_prefix(stream, expected_context):
    prefix = stream.read(12)
    require(len(prefix) == 12 and prefix[:8] == STREAM_MAGIC, "stream magic/length")
    n = struct.unpack("<I", prefix[8:])[0]
    expected = canonical(expected_context)
    require(n == len(expected) and n <= 65536 and stream.read(n) == expected,
            "full context differs")
    return 12 + n


def read_frame(stream):
    header = stream.read(PACKET.size)
    require(len(header) == PACKET.size, "truncated stream frame")
    n = PACKET.unpack(header)[-1]
    require(n <= 64, "stream payload bound")
    payload = stream.read(n)
    require(len(payload) == n, "truncated stream payload")
    return header + payload


def expect_rejection(call):
    try:
        call()
    except (ContractError, ValueError):
        return
    raise AssertionError("negative control unexpectedly accepted")


def controls(observer=None):
    records = []
    def run(name, function):
        try:
            function()
        except Exception as error:
            if observer is not None:
                observer({"name": name, "passed": False, "error": repr(error)})
            raise
        record = {"name": name, "passed": True}
        records.append(record)
        if observer is not None:
            observer(record)
    ranges = ((F(-1), F(1)),) * DIM
    run("all_zero_bits_midpoint_and_endpoints", lambda: require(
        reconstruct(quantize((F(1),) * DIM, ranges, (0,) * DIM), ranges, (0,) * DIM)
        == (F(0),) * DIM, "zero-bit midpoint"))
    def endpoint_control():
        b = (16,) * DIM
        for x in (F(-1), F(1)):
            q = reconstruct(quantize((x,) * DIM, ranges, b), ranges, b)
            require(all(abs(y - x) <= F(1, 65536) for y in q), "endpoint bound")
    run("sixteen_bit_endpoint_error", endpoint_control)
    def packing():
        b = (0, 1, 2, 3, 4, 5, 6, 16)
        q = tuple((1 << x) - 1 for x in b)
        payload = pack_indices(q, b)
        require(unpack_indices(payload, b) == q, "packed roundtrip")
        packet = frame(2, 123, "33" * 32, 0, payload)
        mode, restored = unframe(packet, 2, 123, "33" * 32)
        require(mode == 0 and unpack_indices(restored, b) == q, "compressed frame roundtrip")
        expect_rejection(lambda: unpack_indices(payload[:-1], b))
        broken = bytearray(payload)
        broken[-1] |= 128
        expect_rejection(lambda: unpack_indices(bytes(broken), b))
    run("packing_padding_and_truncation", packing)
    def constants():
        r = ((F(2), F(2)),) * DIM
        require(reconstruct(quantize((F(2),) * DIM, r, (0,) * DIM), r, (0,) * DIM)
                == (F(2),) * DIM, "constant reconstruction")
        expect_rejection(lambda: quantize((F(3),) * DIM, r, (0,) * DIM))
    run("constant_range_and_outside_rejection", constants)
    raw = raw_payload((-0.0, 0.0, 1.0, -1.0, 2.0, 3.0, 4.0, 5.0))
    run("raw_signed_zero_is_lossless", lambda: (
        require(raw_payload(unpack_raw(raw)) == raw, "raw signed zero"),
        expect_rejection(lambda: raw_payload((math.nan,) + (0.0,) * 7)),
        expect_rejection(lambda: unpack_raw(struct.pack("<8d", math.inf, *([0.0] * 7))))))
    sha = "11" * 32
    packet = frame(0, 9, sha, 1, raw)
    run("row_identity_context_and_mask_are_lossless", lambda: (
        require(unframe(packet, 0, 9, sha) == (1, raw), "frame roundtrip"),
        expect_rejection(lambda: unframe(packet, 1, 9, sha)),
        expect_rejection(lambda: unframe(packet, 0, 10, sha)),
        expect_rejection(lambda: unframe(packet, 0, 9, "22" * 32)),
        expect_rejection(lambda: frame(0, 9, sha, 1, raw, 254))))
    run("frame_trailing_and_unknown_mode_reject", lambda: (
        expect_rejection(lambda: unframe(packet + b"\0", 0, 9, sha)),
        expect_rejection(lambda: frame(0, 9, sha, 2, raw))))
    run("greedy_fixed_equal_cost_example", lambda: require(
        allocate_bits((F(1), F(100)) + (F(0),) * 6, F(1, 4), F(0))
        == (3, 10, 0, 0, 0, 0, 0, 0), "greedy example"))
    run("infeasible_cap_has_no_compressed_plan", lambda: require(
        allocate_bits((F(1),) * DIM, F(1, 1 << 20), F(0)) is None, "cap floor"))
    run("strict_margin_equality_is_not_admitted", lambda: (
        require(not certified_choice((F(0), F(1, 2)) + (F(-1),) * 8, F(1, 4))[2],
                "equality gate"),
        require(certified_choice((F(0), F(1)) + (F(-1),) * 8, F(1, 4))[2],
                "strict gate")))
    def subnormal():
        wf = tuple(tuple((math.ulp(0.0) if i == 0 and c == 0 else 0.0)
                         for c in range(CLASSES)) for i in range(DIM))
        bf = (0.0,) * CLASSES
        w, b = exact_parameters(wf, bf)
        eta, _, _ = uniform_roundoff(w, b, ((F(0), F(1)),) * DIM)
        x = (0.5,) * DIM
        expected = exact_head(tuple(map(exact_f64, x)), w, b)
        got = f64_head(x, wf, bf)
        require(max(abs(exact_f64(y) - z) for y, z in zip(got, expected)) <= eta,
                "subnormal absolute term")
    run("roundoff_includes_gradual_underflow", subnormal)
    run("overflow_domain_is_rejected", lambda: expect_rejection(
        lambda: uniform_roundoff(((MAX_F64,) * CLASSES,) * DIM,
                                 (F(0),) * CLASSES, ((F(0), MAX_F64),) * DIM)))
    require(len(records) == 12, "declared control count")
    return records
