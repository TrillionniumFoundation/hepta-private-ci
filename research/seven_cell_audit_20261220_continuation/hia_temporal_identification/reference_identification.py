"""Exact bounded known-drive identification; no native execution or adoption."""

import struct

import wide_integer as wide

OBSERVATION = struct.Struct("<iiiiHhh")
HEADER = struct.Struct("<QHhI")
STATE_LIMIT = 1 << 27
OUTPUT_BYTES = 80
REJECT = 0xFFFFFFFF


def validate_observations(observations, prior):
    if len(observations) > 512:
        raise ValueError("at most 512 observations are admitted")
    if (
        len(prior) != 2
        or any(type(x) is not int for x in prior)
        or not 64 <= prior[0] <= 512
        or not -768 <= prior[1] <= 768
    ):
        raise ValueError("prior L/O must lie in the deployment box")
    informative = False
    for row in observations:
        if len(row) != 7 or any(type(x) is not int for x in row):
            raise ValueError("seven integer observation fields required")
        hx, hy, zx, zy, tick, ux, uy = row
        if any(abs(x) > STATE_LIMIT for x in (hx, hy, zx, zy)):
            raise ValueError("state component is outside the admitted range")
        if (
            hx * hx + hy * hy > STATE_LIMIT * STATE_LIMIT
            or zx * zx + zy * zy > STATE_LIMIT * STATE_LIMIT
        ):
            raise ValueError("state norm exceeds eight Q24 units")
        if not 0 <= tick <= 512 or not -4096 <= ux <= 4096 or not -4096 <= uy <= 4096:
            raise ValueError("time or known drive is outside the admitted range")
        informative = informative or (tick != 0 and (zx != 0 or zy != 0))
    return informative


def identify(observations, prior, counters=None):
    """Fold raw observations, then form a training-only quantized LS candidate."""
    wide.count(counters, "reference_identify_calls")
    validate_observations(observations, prior)
    denominator = wide.zero()
    lambda_numerator = wide.signed(0, wide.zero())
    omega_numerator = wide.signed(0, wide.zero())
    for hx, hy, zx, zy, tick, ux, uy in observations:
        rx, ry = zx - hx - 16 * tick * ux, zy - hy - 16 * tick * uy
        squared = zx * zx + zy * zy
        dot = zx * rx + zy * ry
        rotated_dot = -zy * rx + zx * ry
        if max(abs(rx), abs(ry)) > 9 * (1 << 25):
            raise ArithmeticError("residual exceeded the proved signed64 bound")
        if max(abs(dot), abs(rotated_dot)) >= 1 << 57:
            raise ArithmeticError("dot product exceeded the proved signed64 bound")
        term = wide.multiply_small(wide.from_small(squared), tick, counters)
        term = wide.multiply_small(term, tick, counters)
        denominator = wide.add(denominator, term, counters)
        lam = wide.signed_multiply_small(wide.signed_from_small(-dot), tick, counters)
        omg = wide.signed_multiply_small(
            wide.signed_from_small(rotated_dot), tick, counters
        )
        lam = wide.signed(lam[0], wide.shift_word(lam[1], counters))
        omg = wide.signed(omg[0], wide.shift_word(omg[1], counters))
        lambda_numerator = wide.signed_add(lambda_numerator, lam, counters)
        omega_numerator = wide.signed_add(omega_numerator, omg, counters)
        wide.count(counters, "observation_folds")
    if not any(denominator):
        if any(lambda_numerator[1]) or any(omega_numerator[1]):
            raise ArithmeticError("D=0 must imply both exact numerators are zero")
        coefficients, status, traces = tuple(prior), 0, [[], []]
    else:
        lam, lam_trace = wide.rounded_clipped_ratio(
            lambda_numerator, denominator, 64, 512, counters
        )
        omg, omg_trace = wide.rounded_clipped_ratio(
            omega_numerator, denominator, -768, 768, counters
        )
        if len(lam_trace) > 9 or len(omg_trace) > 11:
            raise ArithmeticError("bounded quantizer exceeded its comparison limit")
        coefficients, status, traces = (lam, omg), 1, [lam_trace, omg_trace]
    return {
        "status": status,
        "coefficients": coefficients,
        "count": len(observations),
        "denominator": denominator,
        "lambda_numerator": lambda_numerator,
        "omega_numerator": omega_numerator,
        "quantization_traces": traces,
    }


def pack_output(result):
    lam, omg = result["coefficients"]
    encoded = struct.pack("<IIHhI", 1, result["status"], lam, omg, result["count"])
    encoded += struct.pack("<8H", *result["denominator"])
    for key in ("lambda_numerator", "omega_numerator"):
        sign, magnitude = result[key]
        encoded += struct.pack("<q8H", sign, *magnitude)
    if len(encoded) != OUTPUT_BYTES:
        raise ArithmeticError("output layout differs from the closed ABI")
    return encoded


def apply_abi(source, output, workspace, counters=None):
    """Return 80(candidate), 0(HOLD) or 0xffffffff(reject).

    Buffer validity, ownership and pairwise disjointness are caller obligations,
    matching the proposed native ABI. This Python implementation uses a private
    result until it has validated and computed the complete request. Rejection
    and HOLD leave every supplied byte unchanged; workspace is always readonly.
    """
    wide.count(counters, "reference_abi_calls")
    try:
        if len(workspace) != HEADER.size or len(output) != OUTPUT_BYTES:
            raise ValueError("incorrect exact workspace or output size")
        count, lam, omg, version = HEADER.unpack(workspace)
        if version != 1 or count > 512:
            raise ValueError("unsupported version or observation count")
        if len(source) != OBSERVATION.size * count:
            raise ValueError("incorrect exact observation buffer size")
        rows = [
            OBSERVATION.unpack_from(source, OBSERVATION.size * i) for i in range(count)
        ]
        if not validate_observations(rows, (lam, omg)):
            wide.count(counters, "reference_abi_holds")
            return 0
        result = identify(rows, (lam, omg), counters)
    except ValueError:
        wide.count(counters, "reference_abi_rejections")
        return REJECT
    encoded = pack_output(result)
    if result["status"] != 1:
        raise ArithmeticError("informative validated frame did not produce a candidate")
    output[:] = encoded
    return OUTPUT_BYTES
