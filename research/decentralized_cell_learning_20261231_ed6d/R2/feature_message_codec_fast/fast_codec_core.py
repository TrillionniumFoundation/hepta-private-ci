"""Binary64 midpoint codec with exact integer bins and a static error certificate."""
from fractions import Fraction as F
import math
import struct
import reference_core as ref

DIM = ref.DIM
CLASSES = ref.CLASSES
CAP = ref.CAP
PACKET = ref.PACKET
STREAM_MAGIC = b"HFCSTR2\0"
ContractError = ref.ContractError
OutOfRange = ref.OutOfRange
require = ref.require
canonical = ref.canonical
digest = ref.digest
raw_payload = ref.raw_payload
unpack_raw = ref.unpack_raw
pack_indices = ref.pack_indices
unpack_indices = ref.unpack_indices
read_frame = ref.read_frame
frac_json = ref.frac_json
exact_f64 = ref.exact_f64
model_head = ref.model_head
exact_parameters = ref.exact_parameters
exact_head = ref.exact_head
f64_head = ref.f64_head
first_argmax = ref.first_argmax
allocate_bits = ref.allocate_bits
coefficients = ref.coefficients


def _round_shift_even(n, shift):
    """Nearest integer to positive n / 2**shift, with ties to even."""
    if shift <= 0:
        return n << (-shift)
    q, r = divmod(n, 1 << shift)
    twice = r << 1
    half_grid = 1 << shift
    return q + int(twice > half_grid or (twice == half_grid and (q & 1) != 0))


def round_dyadic(n, exponent):
    """Correctly round n * 2**exponent by constructing IEEE binary64 bits."""
    require(type(n) is int and type(exponent) is int, "integer dyadic required")
    require(abs(n).bit_length() <= 2200 and -1200 <= exponent <= 1024,
            "bounded binary64-derived dyadic required")
    if n == 0:
        return 0.0
    sign = (1 << 63) if n < 0 else 0
    n = abs(n)
    leading = n.bit_length() - 1 + exponent
    if leading < -1022:
        significand = _round_shift_even(n, -1074 - exponent)
        require(significand <= 1 << 52, "subnormal carry bound")
        bits = sign | significand
    else:
        shift = n.bit_length() - 53
        significand = _round_shift_even(n, shift)
        if significand == 1 << 53:
            significand >>= 1
            shift += 1
        unbiased = exponent + shift + 52
        require(-1022 <= unbiased <= 1023, "binary64 overflow")
        require(1 << 52 <= significand < 1 << 53, "normal significand")
        bits = sign | ((unbiased + 1023) << 52) | (significand - (1 << 52))
    result = struct.unpack("<d", struct.pack("<Q", bits))[0]
    require(math.isfinite(result), "finite correctly rounded result")
    return result


def float_dyadic(value):
    require(type(value) is float and math.isfinite(value), "finite binary64")
    n, denominator = value.as_integer_ratio()
    require(denominator > 0 and denominator & (denominator - 1) == 0,
            "binary denominator required")
    return n, -(denominator.bit_length() - 1)


class Axis:
    __slots__ = ("lo", "hi", "bits", "bins", "low_units", "range_units", "exponent")

    def __init__(self, lo, hi, bits):
        require(type(bits) is int and 0 <= bits <= CAP, "bounded axis bits")
        nlo, elo = float_dyadic(lo)
        nhi, ehi = float_dyadic(hi)
        require(lo <= hi and (lo != hi or bits == 0), "range/bit contract")
        exponent = min(elo, ehi)
        self.lo, self.hi, self.bits, self.bins = lo, hi, bits, 1 << bits
        self.exponent = exponent
        self.low_units = nlo << (elo - exponent)
        self.range_units = (nhi << (ehi - exponent)) - self.low_units

    def quantize(self, value):
        require(type(value) is float and math.isfinite(value), "finite source feature")
        if value < self.lo or value > self.hi:
            raise OutOfRange("feature outside frozen exposed-batch range")
        if self.range_units == 0:
            require(value == self.lo and self.bits == 0, "constant axis")
            return 0
        n, exponent = float_dyadic(value)
        shift = exponent - self.exponent
        if shift >= 0:
            offset = (n << shift) - self.low_units
            denominator = self.range_units
        else:
            offset = n - (self.low_units << (-shift))
            denominator = self.range_units << (-shift)
        index = min(self.bins - 1, (offset << self.bits) // denominator)
        require(0 <= index < self.bins, "exact bin bound")
        return index

    def decode(self, index):
        require(type(index) is int and 0 <= index < self.bins, "bounded bin")
        if self.range_units == 0:
            return self.lo
        numerator = (self.low_units << (self.bits + 1)) + self.range_units * (2 * index + 1)
        result = round_dyadic(numerator, self.exponent - self.bits - 1)
        require(self.lo <= result <= self.hi, "rounded midpoint left finite endpoints")
        return result


def axes_for(ranges_float, bits):
    ref.validate_bits(bits)
    require(len(ranges_float) == DIM, "range width")
    return tuple(Axis(lo, hi, bit) for (lo, hi), bit in zip(ranges_float, bits))


def quantize_fast(features, axes):
    require(len(features) == len(axes) == DIM, "quantizer width")
    return tuple(axis.quantize(value) for value, axis in zip(features, axes))


def reconstruct_fast(indices, axes):
    require(len(indices) == len(axes) == DIM, "decoder width")
    return tuple(axis.decode(index) for index, axis in zip(indices, axes))


def certified_f64_choice(scores, delta_denominator):
    """Exact dyadic margin comparison; no floating subtraction or Fraction."""
    require(type(delta_denominator) is int and delta_denominator > 0, "positive target denominator")
    require(len(scores) == CLASSES and all(type(x) is float and math.isfinite(x) for x in scores),
            "finite binary64 logits")
    best = first_argmax(scores)
    runner = max(scores[c] for c in range(CLASSES) if c != best)
    best_n, best_d = scores[best].as_integer_ratio()
    other_n, other_d = runner.as_integer_ratio()
    margin_n = best_n * other_d - other_n * best_d
    margin_d = best_d * other_d
    return best, (margin_n, margin_d), margin_n * delta_denominator > 2 * margin_d


def static_error_envelope(weights, bias, ranges):
    """Static exact bounds for original and reconstructed sequential f64 heads."""
    eta, per_class, magnitude = ref.uniform_roundoff(weights, bias, ranges)
    decoder = tuple(F(0) if lo == hi else ref.U * max(abs(lo), abs(hi)) + ref.MU
                    for lo, hi in ranges)
    rho = tuple(sum((abs(weights[i][c]) * decoder[i] for i in range(DIM)), F(0))
                for c in range(CLASSES))
    combined = tuple(2 * per_class[c] + rho[c] for c in range(CLASSES))
    return {"original_head_eta": eta, "head_eta_per_class": per_class,
            "head_magnitude_per_class": magnitude, "decoder_per_feature": decoder,
            "decoder_logit_per_class": rho, "combined_per_class": combined,
            "combined_roundoff": max(combined)}


def frame(split, sample, context_sha, mode, payload, mask=255):
    require(type(split) is int and split in (0, 1, 2), "split ID")
    require(type(sample) is int and 0 <= sample < 1 << 32, "sample ID")
    require(mask == 255 and type(mask) is int, "complete feature mask required")
    require(mode in (0, 1) and type(mode) is int, "mode")
    require(len(context_sha) == 64, "context hash width")
    context = bytes.fromhex(context_sha)
    require(len(context) == 32 and len(payload) <= 64, "context/payload bounds")
    if mode == 1:
        unpack_raw(payload)
    return PACKET.pack(b"HCQ2", 2, mode, split, mask, sample, context, len(payload)) + payload


def unframe(encoded, expected_split, expected_sample, expected_context_sha):
    require(len(encoded) >= PACKET.size, "truncated header")
    magic, version, mode, split, mask, sample, context, n = PACKET.unpack(encoded[:PACKET.size])
    require(magic == b"HCQ2" and version == 2 and mode in (0, 1), "version-two header")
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
    require(len(prefix) == 12 and prefix[:8] == STREAM_MAGIC, "version-two stream")
    n = struct.unpack("<I", prefix[8:])[0]
    expected = canonical(expected_context)
    require(n == len(expected) and n <= 65536 and stream.read(n) == expected, "full context differs")
    return 12 + n


def controls(observer=None):
    records = ref.controls(observer)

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

    def same_round(n, exponent):
        expected = float(F(n) * F(2) ** exponent)
        actual = round_dyadic(n, exponent)
        require(struct.pack("<d", actual) == struct.pack("<d", expected), "dyadic RN bytes")

    def normals():
        for exponent in (-1022, -20, 0, 20, 1000):
            for offset in (0, 1, 2, 3, 100, 101):
                m = (1 << 52) + offset
                for sign in (-1, 1):
                    same_round(sign * m, exponent - 52)
                    same_round(sign * (2 * m + 1), exponent - 53)
        for value in (1.0, -1.0, math.nextafter(1.0, math.inf), float.fromhex("0x1.fffffffffffffp1023")):
            same_round(*float_dyadic(value))
    run("fast_normal_rounding_and_even_ties", normals)

    def subnormals():
        for n in (1, 2, 3, 4, 5, 7, (1 << 53) - 3, (1 << 53) - 1):
            for sign in (-1, 1):
                same_round(sign * n, -1075)
        same_round(1, -1074)
        same_round(-1, -1074)
    run("fast_subnormal_ties_and_normal_carry", subnormals)

    def overflow_and_zero():
        require(struct.pack("<d", round_dyadic(-1, -1075)) == struct.pack("<d", -0.0),
                "negative underflow zero")
        require(round_dyadic(0, -1075) == 0.0, "exact zero")
        ref.expect_rejection(lambda: round_dyadic(1, 1024))
        ref.expect_rejection(lambda: Axis(math.nan, 1.0, 4))
        ref.expect_rejection(lambda: Axis(0.0, math.inf, 4))
    run("fast_overflow_and_nonfinite_reject", overflow_and_zero)

    def bins():
        for b in range(17):
            axis = Axis(-1.0, 1.0, b)
            for value in (-1.0, math.nextafter(-1.0, 0.0), -0.0, 0.0,
                          math.nextafter(0.0, 1.0), math.nextafter(1.0, 0.0), 1.0):
                x = exact_f64(value)
                exact = min((1 << b) - 1, ((x + 1) * (1 << b) / 2).__floor__())
                require(axis.quantize(value) == exact, "exact integer bin")
                decoded = axis.decode(exact)
                expected = F(-1) + F(2 * exact + 1, 1 << b)
                require(struct.pack("<d", decoded) == struct.pack("<d", float(expected)),
                        "midpoint bytes")
        ref.expect_rejection(lambda: Axis(-1.0, 1.0, 4).quantize(math.nextafter(1.0, math.inf)))
    run("fast_exact_bins_zero_through_sixteen_bits", bins)

    def mixed():
        ranges_float = ((-0.0, 0.0),) + ((-1.0, 1.0),) * 7
        bits = (0, 1, 2, 3, 4, 5, 6, 16)
        axes = axes_for(ranges_float, bits)
        values = (-0.0,) + (1.0,) * 7
        indices = quantize_fast(values, axes)
        restored = reconstruct_fast(unpack_indices(pack_indices(indices, bits), bits), axes)
        require(struct.pack("<d", restored[0]) == struct.pack("<d", -0.0), "constant negative zero")
        ref.expect_rejection(lambda: Axis(2.0, 2.0, 1))
    run("fast_mixed_bits_constant_and_signed_zero", mixed)

    def margin():
        equal = (1.0, 0.5) + (-1.0,) * 8
        above = (1.0, math.nextafter(0.5, 0.0)) + (-1.0,) * 8
        below = (1.0, math.nextafter(0.5, 1.0)) + (-1.0,) * 8
        require(not certified_f64_choice(equal, 4)[2], "exact equality rejects")
        require(certified_f64_choice(above, 4)[2], "strict dyadic gap retained")
        require(not certified_f64_choice(below, 4)[2], "subthreshold gap rejects")
        for scores in (equal, above, below):
            require(certified_f64_choice(scores, 4)[2] ==
                    ref.certified_choice(tuple(map(exact_f64, scores)), F(1, 4))[2],
                    "integer margin equals rational comparison")
    run("fast_strict_margin_uses_exact_float_values", margin)

    def wire():
        raw = raw_payload((0.0,) * DIM)
        packet = frame(0, 9, "11" * 32, 1, raw)
        require(unframe(packet, 0, 9, "11" * 32) == (1, raw), "version-two roundtrip")
        ref.expect_rejection(lambda: unframe(ref.frame(0, 9, "11" * 32, 1, raw), 0, 9, "11" * 32))
        ref.expect_rejection(lambda: unframe(packet, 1, 9, "11" * 32))
        ref.expect_rejection(lambda: unframe(packet, 0, 10, "11" * 32))
        ref.expect_rejection(lambda: unframe(packet, 0, 9, "22" * 32))
        ref.expect_rejection(lambda: frame(0, 9, "11" * 32, 1, raw, 254))
        ref.expect_rejection(lambda: unframe(packet + b"\0", 0, 9, "11" * 32))
    run("fast_wire_version_identity_mask_and_suffix", wire)

    def envelope():
        tiny = math.ulp(0.0)
        ranges_float = ((0.0, 1.0), (tiny, 4 * tiny)) + ((0.0, 0.0),) * 6
        ranges = tuple(tuple(map(exact_f64, pair)) for pair in ranges_float)
        wf = tuple(tuple((1.0 + c / 16.0 if i == 0 else
                          float.fromhex("0x1p-1022") if i == 1 else 0.0)
                         for c in range(CLASSES)) for i in range(DIM))
        bf = (0.0,) * CLASSES
        weights, bias = exact_parameters(wf, bf)
        bound = static_error_envelope(weights, bias, ranges)
        bits = (4, 2, 0, 0, 0, 0, 0, 0)
        axes = axes_for(ranges_float, bits)
        amplitudes = coefficients(weights, ranges)
        full = sum((a / (1 << b) for a, b in zip(amplitudes, bits)), F(0)) + bound["combined_roundoff"]
        for value in (0.0, 0.5, 1.0):
            x = (value, tiny) + (0.0,) * 6
            q = reconstruct_fast(quantize_fast(x, axes), axes)
            old, new = f64_head(x, wf, bf), f64_head(q, wf, bf)
            require(max(abs(exact_f64(a) - exact_f64(b)) for a, b in zip(old, new)) <= full,
                    "quantization plus decoding plus two head errors")
    run("fast_static_envelope_includes_decoder_and_both_heads", envelope)

    def extremes():
        maximum = float.fromhex("0x1.fffffffffffffp1023")
        tiny = math.ulp(0.0)
        for lo, hi in ((-maximum, maximum), (-maximum, -maximum / 2),
                       (-tiny, tiny), (0.0, 4 * tiny), (tiny, maximum)):
            for b in (0, 1, 8, 16):
                axis = Axis(lo, hi, b)
                for index in sorted(set((0, (1 << b) // 2, (1 << b) - 1))):
                    actual = axis.decode(index)
                    midpoint = exact_f64(lo) + F(2 * index + 1, 2 * (1 << b)) * (exact_f64(hi) - exact_f64(lo))
                    require(struct.pack("<d", actual) == struct.pack("<d", float(midpoint)),
                            "extreme midpoint correctly rounded")
                    require(lo <= actual <= hi, "finite endpoint interval")
    run("fast_decoder_extreme_finite_ranges_and_cancellation", extremes)
    require(len(records) == 21, "declared reference plus new control count")
    return records
