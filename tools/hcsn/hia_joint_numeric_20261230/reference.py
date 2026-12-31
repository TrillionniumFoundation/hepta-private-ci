"""Independent integer and Fraction specifications; no native fallback."""

from fractions import Fraction
import struct


N = 9
S = 1 << 31
STEP_BYTES = 872
DOT_BYTES = 152
SENTINEL = 0xA55A1133CCEE7788


def words(values, length):
    if not isinstance(values, (tuple, list)) or len(values) != length:
        raise ValueError("fixed word count required")
    if any(type(value) is not int or not 0 <= value < 1 << 64 for value in values):
        raise ValueError("unsigned integer words required")
    return tuple(values)


def probability(values):
    values = words(values, N)
    if any(value > S for value in values) or sum(values) != S:
        raise ValueError("Q31 simplex required")
    return values


def step(p, matrix):
    p = probability(p)
    matrix = words(matrix, N * N)
    if any(value > S for value in matrix):
        raise ValueError("Q31 transition entries required")
    if any(sum(matrix[i * N:(i + 1) * N]) != S for i in range(N)):
        raise ValueError("Q31 row-stochastic transition required")
    numerators = tuple(sum(p[i] * matrix[i * N + j] for i in range(N)) for j in range(N))
    floors = [value // S for value in numerators]
    remainders = tuple(value % S for value in numerators)
    residual = S - sum(floors)
    winners = set(sorted(range(N), key=lambda j: (-remainders[j], j))[:residual])
    rounded = tuple(value + int(j in winners) for j, value in enumerate(floors))
    actual_l1 = sum((abs(Fraction(rounded[j], S) - Fraction(numerators[j], S * S))
                     for j in range(N)), Fraction(0))
    bound = Fraction(2 * residual * (N - residual), N * S)
    return {"numerators": numerators, "probability": rounded, "residual": residual,
            "remainders": remainders, "l1_error": actual_l1, "l1_bound": bound}


def dot(p, payoff):
    p = probability(p)
    payoff = words(payoff, N)
    if any(value > S for value in payoff):
        raise ValueError("Q31 payoff entries in [0,1] required")
    return sum(a * b for a, b in zip(p, payoff))


def encode_step(p, matrix):
    return bytearray(struct.pack("<109Q", *words(p, N), *words(matrix, N * N),
                                 *([SENTINEL] * 19)))


def encode_dot(p, payoff):
    return bytearray(struct.pack("<19Q", *words(p, N), *words(payoff, N), SENTINEL))


def expected_step_bytes(initial, p, matrix, offset=0):
    result = bytearray(initial)
    value = step(p, matrix)
    struct.pack_into("<19Q", result, offset + 720, *value["numerators"],
                     *value["probability"], value["residual"])
    return bytes(result)


def expected_dot_bytes(initial, p, payoff, offset=0):
    result = bytearray(initial)
    struct.pack_into("<Q", result, offset + 144, dot(p, payoff))
    return bytes(result)


def decode_step(buffer, offset=0):
    raw = struct.unpack_from("<19Q", buffer, offset + 720)
    return {"numerators": raw[:N], "probability": raw[N:2 * N], "residual": raw[-1]}
