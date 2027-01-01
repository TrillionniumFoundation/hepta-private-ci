"""Independent exact output specification for the unexecuted NDU Core.
No SDK import, I/O, CLI or evaluation occurs on import beyond module constants.
Fraction arithmetic is a future reference, not a native implementation.
"""
from fractions import Fraction
import hashlib
import struct

TARGET = "ndu_conditional_bound_v1"
INPUT_BYTES = 200
OUTPUT_BYTES = 704
U64_MAX = (1 << 64) - 1
INPUT_MAGIC = 0x3155444E
OUTPUT_MAGIC = 0x314F444E
REQUEST_SCHEMA = "hepta.ndu-l2.rational-arithmetic-input.v1"
FIELDS = ("b", "c", "d", "e", "k", "ell", "gain_sign", "a", "gden",
          "e0", "f0", "e1", "f1", "t0", "u0", "t1", "u1", "m",
          "mden", "v", "w")
POSITIVE = ("c", "d", "e", "k", "ell", "gden", "f0", "f1", "u0",
            "u1", "mden", "w")


class InputRejected(ValueError):
    pass


def need(test, code):
    if not test:
        raise InputRejected(code)


def pair(value, name, signed=False, positive=False):
    need(type(value) is dict and set(value) == {"n", "d"}, name + ":FIELDS")
    n, d = value["n"], value["d"]
    need(type(n) is int and type(d) is int, name + ":INT_NOT_BOOL")
    need(abs(n) <= U64_MAX and 1 <= d <= U64_MAX, name + ":U64_COMPONENT")
    need(signed or n >= 0, name + ":NONNEGATIVE")
    need(not positive or n > 0, name + ":POSITIVE")
    return n, d


def encode_request(request):
    """No kappa test here: insufficient upper bounds reach Core status 2."""
    common = {"schema", "mode", "beta", "delta", "kappa_upper",
              "reported_gain", "epsilon_parent", "epsilon_child",
              "eta_parent", "eta_child", "required_margin"}
    need(type(request) is dict, "REQUEST_DICT")
    need(request.get("schema") == REQUEST_SCHEMA, "REQUEST_SCHEMA")
    mode = request.get("mode")
    need(type(mode) is str and mode in ("global", "common_variance_cap"), "MODE")
    required = common | ({"variance_cap"} if mode == "common_variance_cap" else set())
    need(set(request) == required, "EXACT_REQUEST_FIELDS")
    b, c = pair(request["beta"], "beta")
    d, e = pair(request["delta"], "delta", positive=True)
    k, ell = pair(request["kappa_upper"], "kappa_upper", positive=True)
    a, gden = pair(request["reported_gain"], "reported_gain", signed=True)
    e0, f0 = pair(request["epsilon_parent"], "epsilon_parent")
    e1, f1 = pair(request["epsilon_child"], "epsilon_child")
    t0, u0 = pair(request["eta_parent"], "eta_parent")
    t1, u1 = pair(request["eta_child"], "eta_child")
    m, mden = pair(request["required_margin"], "required_margin")
    v, w = pair(request["variance_cap"], "variance_cap") if mode != "global" else (0, 1)
    words = (INPUT_MAGIC, 1, int(mode != "global"), 0,
             b, c, d, e, k, ell, int(a < 0), abs(a), gden,
             e0, f0, e1, f1, t0, u0, t1, u1, m, mden, v, w)
    need(len(words) == 25, "WIRE_WORD_COUNT")
    return struct.pack("<25Q", *words)


def decode_packet(packet, output_length):
    """Return None for the exact Core format/domain rejection domain."""
    need(type(packet) is bytes, "PACKET_BYTES")
    need(type(output_length) is int and 0 <= output_length <= 704, "OUTPUT_LENGTH")
    if len(packet) != INPUT_BYTES or output_length != OUTPUT_BYTES:
        return None
    words = struct.unpack("<25Q", packet)
    if words[0] != INPUT_MAGIC or words[1] != 1 or words[2] not in (0, 1) or words[3]:
        return None
    x = dict(zip(FIELDS, words[4:]))
    if x["gain_sign"] not in (0, 1) or (x["gain_sign"] == 1 and x["a"] == 0):
        return None
    if any(x[name] == 0 for name in POSITIVE):
        return None
    if words[2] == 0 and (x["v"] != 0 or x["w"] != 1):
        return None
    x["mode"] = words[2]
    return x


def pack_expected_output(header, registers):
    need(len(header) == 8 and len(registers) == 10, "OUTPUT_LAYOUT")
    need(all(type(x) is int and 0 <= x <= U64_MAX for x in header), "HEADER_U64")
    need(all(type(x) is int and 0 <= x < (1 << 512) for x in registers), "U512_MAGNITUDES")
    return struct.pack("<8Q", *header) + b"".join(x.to_bytes(64, "little") for x in registers)


def rational_record(x):
    return {"n_hex": hex(x.numerator), "d_hex": hex(x.denominator)}


def reference_case(packet, output_length=OUTPUT_BYTES):
    """Compute full expected bytes by algebra, not by simulating limb loops.

    Status-2 workspace residues and status-0 workspace residues are part of this
    version's deterministic byte contract. They are not extra payoff outputs.
    """
    x = decode_packet(packet, output_length)
    initial = bytes([165]) * output_length
    if x is None:
        return {"status": 1, "output": initial, "format_rejected": True,
                "arithmetic_reference_used": False}
    b, c, d, e, k, ell, v, w = (x[n] for n in ("b", "c", "d", "e", "k", "ell", "v", "w"))
    beta, delta, upper = Fraction(b, c), Fraction(d, e), Fraction(k, ell)
    header = [OUTPUT_MAGIC, x["mode"], 0, 0, 0, 0, 0, 0]
    registers = [0] * 10
    if x["mode"] == 0:
        target_squared = 1 + beta * beta * delta
        left = k * k * c * c * e
        right = ell * ell * (c * c * e + b * b * d)
        registers[2] = b * b * d
    else:
        variance = Fraction(v, w)
        target_squared = 1 + beta * beta * variance / (1 + variance / delta)
        scale = d * w + v * e
        left = k * k * c * c * scale
        right = ell * ell * (c * c * scale + b * b * v * d)
        registers[2], registers[3] = b * b * v * d, scale
    registers[0], registers[1] = left, right
    kappa_valid = upper * upper >= target_squared
    need(kappa_valid == (left >= right), "INDEPENDENT_KAPPA_FORMULAS_AGREE")
    if not kappa_valid:
        return {"status": 2, "output": pack_expected_output(header, registers),
                "format_rejected": False, "arithmetic_reference_used": True,
                "kappa_target_squared": rational_record(target_squared)}

    sign = -1 if x["gain_sign"] else 1
    gain = Fraction(sign * x["a"], x["gden"])
    eps = Fraction(x["e0"], x["f0"]) + Fraction(x["e1"], x["f1"])
    eta = Fraction(x["t0"], x["u0"]) + Fraction(x["t1"], x["u1"])
    margin = Fraction(x["m"], x["mden"])
    lower = gain - upper * eps - eta
    D = x["gden"] * ell * x["f0"] * x["f1"] * x["u0"] * x["u1"]
    scaled_lower = lower * D
    need(scaled_lower.denominator == 1, "EXACT_COMMON_DENOMINATOR")
    N = scaled_lower.numerator
    MD = D * x["mden"]
    scaled_margin = (lower - margin) * MD
    need(scaled_margin.denominator == 1, "EXACT_MARGIN_DENOMINATOR")
    MN = scaled_margin.numerator
    raw_gain_magnitude = abs(gain) * D
    raw_error = (upper * eps + eta) * D
    need(raw_gain_magnitude.denominator == raw_error.denominator == 1, "EXACT_COMPONENT_DENOMINATOR")
    P = raw_gain_magnitude.numerator if sign > 0 else 0
    negative_total = raw_error.numerator + (raw_gain_magnitude.numerator if sign < 0 else 0)
    header[2:6] = [1, int(MN > 0), int(N < 0), int(MN < 0)]
    registers[2] = abs(MN) if N >= 0 and MN < 0 else x["m"] * D
    registers[3] = 0
    registers[4:] = [D, P, negative_total, abs(N), MD, abs(MN)]
    return {"status": 0, "output": pack_expected_output(header, registers),
            "format_rejected": False, "arithmetic_reference_used": True,
            "kappa_target_squared": rational_record(target_squared),
            "conditional_lower": rational_record(lower),
            "conditional_lower_minus_margin": rational_record(lower - margin),
            "strict_margin_positive": MN > 0,
            "external_epsilon_or_eta_established": False,
            "actual_task_covered": False, "production_adoption_admitted": False}


def expected_workload_case(packet, reference):
    output = reference["output"]
    return {"function": TARGET,
            "arguments": [{"bytes_hex": packet.hex()},
                          {"byte_length": len(output), "fill_byte": 165}],
            "expected": {"status": "returned", "values": [reference["status"]],
                         "buffers": [
                           {"argument": 0, "kind": "readbuf", "byte_length": len(packet),
                            "sha256": hashlib.sha256(packet).hexdigest()},
                           {"argument": 1, "kind": "mutbuf", "byte_length": len(output),
                            "sha256": hashlib.sha256(output).hexdigest()}]}}


def check_saved_observation(observation, expected):
    """For future VM/native reports; hashes do not claim raw native-byte custody."""
    need(type(observation) is dict, "OBSERVATION_DICT")
    need(observation.get("status") == "returned", "RETURNED")
    need(observation.get("values") == expected["values"], "CORE_STATUS")
    observed = observation.get("buffers")
    need(type(observed) is list and len(observed) == 2, "EXACT_TWO_BUFFERS")
    need(sorted(observed, key=lambda z: z["argument"]) ==
         sorted(expected["buffers"], key=lambda z: z["argument"]), "EXACT_BUFFER_IDENTITIES")
    return {"comparison": "FULL_EXPECTED_BYTE_LENGTH_AND_SHA256",
            "raw_native_bytes_read": False, "semantic_reference": "independent Fraction/algebra"}
