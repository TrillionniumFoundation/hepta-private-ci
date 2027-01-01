"""Independent literal problem and word decoder; imports no candidate numerics."""
from fractions import Fraction
import hashlib
import json

CAP = 24
SENSORS = (0, 2)
DURATIONS = (1, 4)
ACTIONS = ("STOP_MINUS", "STOP_PLUS", "OBS_0_1", "OBS_0_4", "OBS_2_1", "OBS_2_4")
WEIGHTS_SHA = "e26f498a27904255cc8f620e459def05095633b28cb6f008e7c8e434be853b9b"
PROFILE_WORDS = {
    "delta": "3ff0000000000000", "rho": "3f947ae147ae147b",
    "lambda": "3f747ae147ae147b", "beta": "3fb999999999999a",
    "M": "4022000000000000", "rate": "3fa0000000000000",
}


def word_integer(bits, width, fraction_bits, exponent_bits, bias):
    if type(bits) is not int or not 0 <= bits < 1 << width:
        raise ValueError("exact finite word required")
    exponent = (bits >> fraction_bits) & ((1 << exponent_bits) - 1)
    mantissa = bits & ((1 << fraction_bits) - 1)
    if exponent == (1 << exponent_bits) - 1:
        raise ValueError("nonfinite word")
    sign = -1 if bits >> (width - 1) else 1
    if exponent:
        mantissa += 1 << fraction_bits
        power = exponent - bias - fraction_bits
    else:
        power = 1 - bias - fraction_bits
    return (Fraction(sign * mantissa << power) if power >= 0
            else Fraction(sign * mantissa, 1 << -power))


def parameters():
    return {key: word_integer(int(word, 16), 64, 52, 11, 1023)
            for key, word in PROFILE_WORDS.items()}


def load_emissions(raw, meter):
    meter.tick("emission_admission", 256)
    if type(raw) is not bytes or len(raw) != 477 or hashlib.sha256(raw).hexdigest() != WEIGHTS_SHA:
        raise ValueError("original complete emission bytes required")
    value = json.loads(raw)
    words = bytes.fromhex(value["emission_f32_le"])
    if len(words) != 96 or value["sensors"] != ["coarse", "medium", "precise"]:
        raise ValueError("original emission axes required")
    rows = []
    for sensor in range(3):
        row = []
        for sign in range(2):
            entries = []
            for phase in range(4):
                offset = 4 * (8 * sensor + 4 * sign + phase)
                entry = word_integer(int.from_bytes(words[offset:offset + 4], "little"), 32, 23, 8, 127)
                if not Fraction(1, 16) < entry < Fraction(15, 16):
                    raise ValueError("fixed positive emission range")
                entries.append(entry)
            row.append(tuple(entries))
        if any(row[0][i] + row[1][i] != 1 for i in range(4)):
            raise ValueError("emission outcome normalization")
        if sum(row[0]) != 2 or sum(row[1]) != 2:
            raise ValueError("frozen half-evidence symmetry for the cumulative-exit formula")
        rows.append(tuple(row))
    return tuple(rows)


def all_histories():
    first = tuple(((sensor, duration, sign),)
                  for sensor in (0, 2) for duration in (1, 4) for sign in (-1, 1))
    second = tuple(prefix + ((sensor, duration, sign),) for prefix in first
                   for sensor in (0, 2) for duration in (1, 4) for sign in (-1, 1))
    return ((),) + first + second


def legal(history):
    return ACTIONS[:2] if len(history) == 2 else ACTIONS


def action(action_id):
    if action_id not in ACTIONS[2:]:
        raise ValueError("reference observation ID")
    return ((0, 1), (0, 4), (2, 1), (2, 4))[ACTIONS.index(action_id) - 2]


def fee(action_id):
    if action_id.startswith("STOP_"):
        return Fraction(0)
    sensor, duration = action(action_id)
    return Fraction(duration, 256) + (Fraction(1, 64) if sensor == 2 else Fraction(0))


def ratio(value):
    if type(value) is not Fraction or max(value.numerator.bit_length(), value.denominator.bit_length()) > 512:
        raise ValueError("exact reference probability/constant bit bound")
    return (str(value.numerator), str(value.denominator))
