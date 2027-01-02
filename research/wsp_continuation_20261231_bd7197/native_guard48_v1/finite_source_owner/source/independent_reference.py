"""Exact finite expectations; no author/Core/SDK call or computation on import.
Completed outputs include the fixed scratch ABI, specified by integer algebra.
Unsupported-domain outputs have no independent arithmetic/output-byte oracle.
"""
from fractions import Fraction
import hashlib
import struct

ROW = "guard48_row_dyadic_u512_v1"
BUDGET = "guard48_parent_budget_u512_v1"
GRID = 432
D = 9007199254740893
SENTINEL = 165
OUTPUT_BYTES = 1024

def need(value, message):
    if not value:
        raise ValueError(message)

class Unsupported(ValueError):
    pass

def supported(value, message):
    if not value:
        raise Unsupported(message)

def fword(word, width):
    """IEEE bit decoding by exact integer arithmetic, never a hardware float."""
    fraction_bits, exponent_bits, bias = (23, 8, 127) if width == 32 else (52, 11, 1023)
    need(type(word) is int and 0 <= word < (1 << width), "EXACT_IEEE_UNSIGNED_WORD")
    sign = word >> (width - 1)
    exponent = (word >> fraction_bits) & ((1 << exponent_bits) - 1)
    fraction = word & ((1 << fraction_bits) - 1)
    supported(exponent != (1 << exponent_bits) - 1, "NONFINITE")
    if exponent == 0:
        significand = fraction
        power = 1 - bias - fraction_bits
    else:
        significand = (1 << fraction_bits) + fraction
        power = exponent - bias - fraction_bits
    if power >= 0:
        result = Fraction(significand << power, 1)
    else:
        result = Fraction(significand, 1 << (-power))
    if sign:
        result = -result
    return result

def canonical(value):
    if not value:
        return (0, 0, 0)
    n, d = abs(value.numerator), value.denominator
    need(d > 0 and d & (d - 1) == 0, "DYADIC_ONLY")
    k = d.bit_length() - 1
    need(0 <= n < (1 << 64), "CANONICAL_NUMERATOR_U64")
    return (int(value < 0), n, k)

def rec(value):
    return {"n": str(value.numerator), "k": value.denominator.bit_length() - 1}

def scaled(value):
    z = value * (1 << GRID)
    need(z.denominator == 1 and 0 <= z < (1 << 512), "NONNEGATIVE_EXACT_U512_SCALE")
    return z.numerator

def full_output(mode, passed, maximum_grid, registers, records):
    need(len(registers) == 12 and len(records) == 5, "COMPLETE_OUTPUT_LAYOUT")
    need(all(type(v) is int and 0 <= v < (1 << 512) for v in registers), "EXACT_U512_REGISTERS")
    raw = bytearray(OUTPUT_BYTES)
    struct.pack_into("<8Q", raw, 0, 0x31524750, 1, mode, 1, int(passed), maximum_grid, GRID, 0)
    for i, value in enumerate(registers):
        raw[64 + 64*i:128 + 64*i] = value.to_bytes(64, "little")
    for i, value in enumerate(records):
        struct.pack_into("<3Q", raw, 832 + 24*i, *canonical(value))
    return bytes(raw)

def row_reference(packet):
    weights = [fword(x, 32) for x in struct.unpack_from("<96I", packet, 32)]
    h = [fword(x, 64) for x in struct.unpack_from("<48Q", packet, 416)]
    mu = fword(struct.unpack_from("<Q", packet, 800)[0], 64)
    s = 1 if struct.unpack_from("<Q", packet, 808)[0] == 0 else -1
    supported(0 <= mu <= 65536, "MU_SIGN_OR_MAGNITUDE")
    maximum = canonical(mu)[2]
    supported(maximum <= GRID, "MU_GRID")
    P = Fraction(0); Q = Fraction(0)
    feature_limit = Fraction(4503599627379503, 1 << 52)
    for j in range(48):
        w0, w1 = weights[j], weights[48+j]
        supported(abs(w0) <= 65536 and abs(w1) <= 65536, "FIELD_MAGNITUDE")
        supported(w0 == -w1, "CENTERED_FIELD")
        supported(abs(h[j]) <= feature_limit and (j < 24 or h[j] >= 0), "FEATURE_DOMAIN")
        for weight in (-w0, w1):
            if h[j] and weight:
                term_grid = canonical(h[j])[2] + canonical(weight)[2]
                supported(term_grid <= GRID, "PRODUCT_GRID")
                maximum = max(maximum, term_grid)
            term = s * weight * h[j]
            P += max(term, 0)
            Q += max(-term, 0)
    V = sum((abs(weights[j]*h[j]) + abs(weights[48+j]*h[j])
             for j in range(48)), Fraction(0))
    ideal = s * sum(((weights[48+j]-weights[j])*h[j] for j in range(48)), Fraction(0))
    need(V == P+Q and ideal == P-Q, "INDEPENDENT_SIGNED_AND_ABSOLUTE_SUMS")
    direct_pass = ideal - mu - Fraction(99, D)*V - Fraction(196, 1 << 1074) >= 0
    ps, qs, vs, ms = (scaled(x) for x in (P, Q, V, mu))
    lhs = D*ps
    rhs = D*(qs+ms) + 99*vs + 1
    need(direct_pass == (lhs >= rhs), "EXACT_TINY_GRID_EQUIVALENCE")
    registers = [ps, qs+ms, vs, ms, 99*vs, lhs, rhs, 1, 0, 0, 0, 0]
    output = full_output(0, direct_pass, maximum, registers, [h[47], weights[47], weights[95], mu, Fraction(0)])
    return {"return_code": 0, "math_pass": bool(direct_pass), "max_term_grid": maximum,
            "P": rec(P), "Q": rec(Q), "V": rec(V), "mu": rec(mu),
            "scaled_N_before_TINY": str(lhs - (rhs - 1)), "output": output}

def budget_reference(packet):
    w = [fword(x, 32) for x in struct.unpack_from("<96I", packet, 32)]
    p = [fword(x, 32) for x in struct.unpack_from("<96I", packet, 416)]
    rms = [fword(x, 64) for x in struct.unpack_from("<48Q", packet, 800)]
    cost = Fraction(0); maximum = 0
    for j in range(48):
        supported(all(abs(x) <= 65536 for x in (w[j], w[48+j], p[j], p[48+j])), "FIELD_MAGNITUDE")
        supported(w[j] == -w[48+j] and p[j] == -p[48+j], "CENTERED_FIELD_OR_PARENT")
        supported(0 < rms[j] <= 65536, "RMS_POSITIVE_MAGNITUDE")
        difference = w[48+j] - p[48+j]
        if difference:
            k = max(canonical(w[48+j])[2], canonical(p[48+j])[2]) + canonical(rms[j])[2]
            supported(k <= GRID, "PARENT_COST_GRID")
            maximum = max(maximum, k)
        cost += rms[j]*(abs(w[j]-p[j]) + abs(w[48+j]-p[48+j]))
    direct = sum((2*rms[j]*abs(w[48+j]-p[48+j]) for j in range(48)), Fraction(0))
    need(cost == direct, "INDEPENDENT_96_WORD_PARENT_COST")
    last_w,last_p=w[95],p[95]
    kd=max(canonical(last_w)[2],canonical(last_p)[2])
    same_sign=(last_w<0)==(last_p<0)
    scratch5=(abs(last_p)-abs(last_w) if same_sign and abs(last_w)<abs(last_p)
              else abs(last_p))*(1<<kd)
    need(scratch5.denominator==1,"EXACT_LAST_PARENT_SCRATCH")
    last_cost=2*rms[47]*abs(last_w-last_p)
    registers = [scaled(cost), 0, 0, 0, scaled(last_cost), scratch5.numerator,
                 4 << GRID, 0, 0, 0, 0, 0]
    output = full_output(1, cost <= 4, maximum, registers,
                         [w[47], w[95], p[47], p[95], rms[47]])
    return {"return_code": 0, "math_pass": bool(cost <= 4), "max_term_grid": maximum,
            "cost": rec(cost), "output": output}

def reference_case(entry, packet, output_bytes):
    need(entry in (ROW, BUDGET) and type(packet) is bytes and type(output_bytes) is int,
         "FIXED_REFERENCE_ARGUMENT_TYPES")
    mode = int(entry == BUDGET)
    size = 1184 if mode else 816
    magic = 0x31474250 if mode else 0x31475250
    malformed = len(packet) != size or output_bytes != OUTPUT_BYTES
    if not malformed:
        malformed = struct.unpack_from("<4Q", packet) != (magic, 1, 48, 0)
    if not malformed and not mode:
        malformed = struct.unpack_from("<Q", packet, 808)[0] not in (0, 1)
    if malformed:
        return {"return_code": 1, "format_rejected": True, "arithmetic_oracle": False,
                "output": bytes([SENTINEL])*output_bytes, "output_must_be_discarded": True}
    try:
        value = budget_reference(packet) if mode else row_reference(packet)
        value.update({"format_rejected": False, "arithmetic_oracle": True,
                      "output_must_be_discarded": False})
        return value
    except Unsupported as exc:
        return {"return_code": 2, "format_rejected": False, "arithmetic_oracle": False,
                "unsupported_reason": str(exc), "output": None, "output_must_be_discarded": True}

def observed_bytes(argument, kind, raw):
    return {"argument": argument, "kind": kind, "byte_length": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()}

def workload_case(entry, packet, output_length, reference):
    result = {"function": entry,
              "arguments": [{"bytes_hex": packet.hex()},
                            {"byte_length": output_length, "fill_byte": SENTINEL}]}
    if reference["output"] is not None:
        result["expected"] = {"status": "returned", "values": [reference["return_code"]],
            "buffers": [observed_bytes(0, "readbuf", packet),
                        observed_bytes(1, "mutbuf", reference["output"])]}
    # The 329f native runner compares observation != expected as whole objects.
    # Unsupported output is unspecified: omit the entire expected object, then
    # independently require code 2, preserved input and VM/native buffer parity.
    return result

def check_observation(observation, record):
    need(type(observation) is dict and observation.get("status") == "returned", "RETURNED_NOT_ABI_TRAP")
    need(observation.get("values") == [record["return_code"]], "MANUAL_CORE_RETURN_CODE")
    values = observation.get("buffers")
    need(type(values) is list and len(values) == 2, "TWO_OBSERVED_BUFFERS")
    need({x["argument"] for x in values} == {0, 1}, "UNIQUE_ARGUMENT_IDENTITIES")
    by = {x["argument"]: x for x in values}
    need(by[0] == record["expected_input"], "FULL_INPUT_UNCHANGED")
    need(by[1]["kind"] == "mutbuf" and by[1]["byte_length"] == record["output_length"] and
         type(by[1]["sha256"]) is str and len(by[1]["sha256"]) == 64, "OUTPUT_IDENTITY")
    if record["expected_output"] is not None:
        need(by[1] == record["expected_output"], "FULL_INDEPENDENT_OUTPUT_HASH")
    else:
        need(record["return_code"] == 2 and record["output_must_be_discarded"] is True,
             "UNSUPPORTED_OUTPUT_NEVER_ACCEPTED_AS_CERTIFICATE")
    return {"return_code": record["return_code"],
            "input_unchanged": True,
            "full_independent_output_hash_checked": record["expected_output"] is not None,
            "output_discard_required": record["output_must_be_discarded"],
            "raw_native_output_bytes_preserved": False}
