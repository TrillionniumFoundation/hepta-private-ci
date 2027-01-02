"""Source-only independent integer reference for original379 raw-word ABI.
No IO, model, score, RNG, solver, author, SDK, or native call. Invocation is new
mathematical work and needs an independently frozen owner and admission.
"""
import struct

INPUT_BYTES = 148864
OUTPUT_BYTES = 231296
GRID = 1223
WIDTH = 2432
D = (1 << 53) - 99
TINY_INTEGER = (196 * D) << 149
FEATURE_MAX_ABS_WORD = 0x3FF000000000232F


class Refused(ValueError):
    def __init__(self, message, status=2):
        super().__init__(message)
        self.status = status


def need(condition, message, status=2):
    if not condition:
        raise Refused(message, status)


def integer32(word):
    need(type(word) is int and 0 <= word < 1 << 32, "U32")
    exponent, fraction = (word >> 23) & 255, word & 0x7FFFFF
    need(exponent < 255, "FINITE_F32")
    value = fraction if exponent == 0 else (fraction + (1 << 23)) << (exponent - 1)
    return -value if word >> 31 else value


def integer64(word):
    need(type(word) is int and 0 <= word < 1 << 64, "U64")
    exponent, fraction = (word >> 52) & 2047, word & ((1 << 52) - 1)
    need(exponent < 2047, "FINITE_F64")
    value = fraction if exponent == 0 else (fraction + (1 << 52)) << (exponent - 1)
    return -value if word >> 63 else value


def checked_integer(value):
    need(type(value) is int and 0 <= value < 1 << WIDTH, "WIDE_OVERFLOW", 3)
    return value


def read_words(raw):
    need(type(raw) is bytes and len(raw) == 384, "96_F32_WORDS")
    words = struct.unpack("<96I", raw)
    values = tuple(integer32(x) for x in words)
    need(all(values[j] == -values[j + 48] for j in range(48)), "CENTERED")
    return words, values


def check_structure(candidate, current, parent):
    cw, cv = read_words(candidate)
    aw, av = read_words(current)
    pw, pv = read_words(parent)
    old_indices = tuple(48 * r + j for r in range(2) for j in range(24))
    need(all(cw[i] == aw[i] for i in old_indices), "ORIGINAL_CURRENT_OLD48")
    need(all(pv[48 * r + j] == 0 for r in range(2) for j in range(24, 48)),
         "ORIGINAL_PARENT_POSTERIOR_ZERO")
    for values in (cv, av):
        for k in range(12):
            j = 24 + 2 * k
            x = values[48 + j]
            need(x >= 0 and (values[j], values[j + 1], values[49 + j]) == (-x, x, -x),
                 "CANONICAL_NONNEGATIVE_PRIMARY")
    return cw, cv, aw, av, pw, pv


def complete_reference(packet, checkpoint):
    need(type(packet) is bytes and len(packet) == INPUT_BYTES, "INPUT_LENGTH", 1)
    need(callable(checkpoint), "BOUND_OWNER_CHECKPOINT")
    checkpoint()
    header = struct.unpack_from("<8Q", packet)
    need(header == (0x31573347, 1, 48, 354, 379, 1223, INPUT_BYTES, 0),
         "INPUT_HEADER", 1)
    _, weights, _, anchor, _, parent = check_structure(
        packet[64:448], packet[448:832], packet[832:1216])
    rms_words = struct.unpack_from("<48Q", packet, 1216)
    rms = tuple(integer64(x) for x in rms_words)
    need(all(x > 0 for x in rms), "POSITIVE_ORIGINAL_RMS")
    output = bytearray(OUTPUT_BYTES)
    checks, comparisons = [], []
    maximum_bits = 0
    for i in range(354):
        checkpoint()
        offset = 1600 + 416 * i
        words = struct.unpack_from("<48Q", packet, offset)
        mu_word, sign_bit, ordinal, reserved = struct.unpack_from("<4Q", packet, offset + 384)
        need(ordinal == i and reserved == 0 and sign_bit in (0, 1), "BOUND_ROW_ORDER")
        need(all((x & ((1 << 63) - 1)) <= FEATURE_MAX_ABS_WORD for x in words),
             "ORIGINAL_FEATURE_RANGE")
        h = tuple(integer64(x) for x in words)
        need(all(x >= 0 for x in h[24:]), "NONNEGATIVE_STORED_POSTERIOR")
        mu = integer64(mu_word)
        need(mu >= 0, "NONNEGATIVE_ORIGINAL_MARGIN")
        net = 0
        absolute = 0
        for j in range(48):
            checkpoint()
            net += h[j] * (weights[48 + j] - weights[j])
            absolute += abs(h[j]) * (abs(weights[j]) + abs(weights[48 + j]))
        if sign_bit:
            net = -net
        need(absolute >= abs(net) and (absolute + net) % 2 == 0, "EXACT_SIGN_SPLIT")
        positive, negative = (absolute + net) // 2, (absolute - net) // 2
        left = checked_integer(D * positive)
        right = checked_integer(D * (negative + (mu << 149)) + 99 * absolute + TINY_INTEGER)
        passed = left >= right
        checks.append(passed)
        comparisons.append((i, 0, passed, left, right))
        maximum_bits = max(maximum_bits, left.bit_length(), right.bit_length())
    cost = 0
    for j in range(48):
        checkpoint()
        delta = (weights[48 + j] - weights[j]) - (parent[48 + j] - parent[j])
        cost += abs(delta) * rms[j]
    cost = checked_integer(cost)
    limit = checked_integer(4 << GRID)
    budget = cost <= limit
    comparisons.append((354, 1, budget, cost, limit))
    maximum_bits = max(maximum_bits, cost.bit_length(), limit.bit_length())
    logical_checks = [True] * 12 + [budget] + checks + [True] * 12
    need(len(logical_checks) == 379, "ORIGINAL_ROW_COUNT")
    values = (0x314F3347, 1, 379, 1, int(all(logical_checks)), 354, sum(checks),
              int(budget), 24, GRID, 379, 354, 1, 0, 0, 0)
    struct.pack_into("<16Q", output, 0, *values)
    for index, kind, passed, left, right in comparisons:
        checkpoint()
        offset = 4096 + 640 * index
        struct.pack_into("<4Q", output, offset, index, 0, int(passed), kind)
        output[offset + 32:offset + 336] = left.to_bytes(304, "little")
        output[offset + 336:offset + 640] = right.to_bytes(304, "little")
    return {
        "core_status": 0,
        "completed": True,
        "math_pass": all(logical_checks),
        "output_bytes": bytes(output),
        "logical_checks_original379_order": tuple(logical_checks),
        "original_parent_budget_pass": budget,
        "protected_pass_count": sum(checks),
        "maximum_public_integer_bits": maximum_bits,
        "reference_counts": {
            "F32_integer_decodes": 288, "F64_integer_decodes": 17394,
            "signed_difference_products": 16992, "absolute_envelope_products": 16992,
            "budget_products": 48, "protected_rows": 354, "logical_constraints": 379,
            "new_score_calls": 0, "SDK_calls": 0, "VM_calls": 0, "native_calls": 0
        },
        "scope": "EXACT_BOUND_INPUT_MATHEMATICS_ONLY_NOT_BACKEND_QUALITY_OR_ADOPTION",
    }
