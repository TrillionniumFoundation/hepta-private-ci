"""Rigorous empirical entropic intervals for a restricted exact-input profile.
Only integer/Fraction arithmetic is used by the reference; no libm exp or log.
Input F64 values are decoded from canonical 16-digit big-endian hexadecimal bits.
"""
import hashlib
import json
from fractions import Fraction
from math import factorial

BITS = 192
GRID = 1 << BITS
MAX_ATOMS = 1024
MAX_TOTAL = 16384
MAX_INPUT_BYTES = 192 * 1024
MAX_OUTPUT_BYTES = 64 * 1024
MAX_RATIONAL_BITS = 4096
ETA_MIN = Fraction(1, 1024)
ETA_MAX = Fraction(16)
MAX_X = 1 << 20
MAX_U = 32
MAX_WIDTH = Fraction(1, 1 << 100)
EXP_DEGREE = 40
LOG_TERMS = 96


class Rejected(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise Rejected(message)


def bounded(value):
    value = Fraction(value)
    need(max(abs(value.numerator).bit_length(), value.denominator.bit_length())
         <= MAX_RATIONAL_BITS, "rational bit limit")
    return value


def word_fraction(word):
    need(type(word) is str and len(word) == 16
         and all(c in "0123456789abcdef" for c in word), "canonical F64 word")
    bits = int(word, 16)
    sign, exponent, mantissa = bits >> 63, (bits >> 52) & 2047, bits & ((1 << 52) - 1)
    need(exponent != 2047, "finite F64 word")
    if exponent:
        mantissa |= 1 << 52
        power = exponent - 1023 - 52
    else:
        power = -1074
    value = Fraction(mantissa << power) if power >= 0 else Fraction(mantissa, 1 << -power)
    return bounded(-value if sign else value)


def ceil_div(n, d):
    need(type(d) is int and d > 0, "positive integer divisor")
    return -(-n // d)


def interval(lo, hi):
    need(type(lo) is int and type(hi) is int and lo <= hi, "ordered grid interval")
    need(max(abs(lo), abs(hi)).bit_length() <= BITS + 17, "grid magnitude limit")
    return lo, hi


def quantize(value):
    value = bounded(value)
    n, d = value.numerator * GRID, value.denominator
    return interval(n // d, ceil_div(n, d))


def add(a, b):
    return interval(a[0] + b[0], a[1] + b[1])


def subtract(a, b):
    return interval(a[0] - b[1], a[1] - b[0])


def multiply(a, b):
    corners = (a[0] * b[0], a[0] * b[1], a[1] * b[0], a[1] * b[1])
    return interval(min(corners) // GRID, ceil_div(max(corners), GRID))


def divide_int(a, n):
    return interval(a[0] // n, ceil_div(a[1], n))


def intersect(a, lo, hi):
    return interval(max(a[0], lo), min(a[1], hi))


def exp_negative(u, work):
    u = bounded(u)
    need(0 <= u <= MAX_U, "centered exponent domain")
    if u == 0:
        return GRID, GRID
    scaled, squares = u, 0
    while scaled > Fraction(1, 2):
        scaled /= 2
        squares += 1
    need(squares <= 6, "exponential scaling limit")
    z = quantize(scaled)
    term, total = (GRID, GRID), (GRID, GRID)
    for n in range(1, EXP_DEGREE + 1):
        term = divide_int(multiply(term, z), n)
        total = subtract(total, term) if n % 2 else add(total, term)
    tail = ceil_div(GRID, (1 << 41) * factorial(41))
    result = intersect(interval(total[0] - tail, total[1]), 0, GRID)
    for _ in range(squares):
        result = intersect(multiply(result, result), 0, GRID)
    need(result[0] > 0, "unresolved positive exponential")
    work["exp_terms"] += EXP_DEGREE
    work["exp_squares"] += squares
    return result


def log_unit(value, work):
    value = bounded(value)
    need(1 <= value <= 2, "log unit domain")
    if value == 1:
        return 0, 0
    t = quantize(bounded((value - 1) / (value + 1)))
    t2, term, total = multiply(t, t), t, (0, 0)
    for j in range(LOG_TERMS):
        total = add(total, divide_int(term, 2 * j + 1))
        term = multiply(term, t2)
    # 2 sum(t^(2j+1)/(2j+1)); t <= 1/3 for the exact input.
    tail = ceil_div(9 * GRID, 4 * 193 * 3 ** 193)
    work["log_terms"] += LOG_TERMS
    return interval(2 * total[0], 2 * total[1] + tail)


def log_positive(value, log_two, work):
    value = bounded(value)
    need(Fraction(1, MAX_TOTAL) <= value <= 1, "normalized partition domain")
    if value == 1:
        return 0, 0
    exponent = value.numerator.bit_length() - value.denominator.bit_length()
    scale = Fraction(1 << exponent) if exponent >= 0 else Fraction(1, 1 << -exponent)
    if value < scale:
        exponent -= 1
        scale /= 2
    need(-14 <= exponent <= 0, "log binary reduction limit")
    z = bounded(value / scale)
    base = interval(exponent * log_two[1], exponent * log_two[0])
    return add(base, log_unit(z, work))


def rational_record(q):
    q = bounded(q)
    return {"numerator": str(q.numerator), "denominator": str(q.denominator)}


def pair_record(lo, hi):
    need(lo <= hi, "ordered rational interval")
    return {"lower": rational_record(lo), "upper": rational_record(hi)}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate JSON key")
        result[key] = value
    return result


def reject_constant(_):
    raise Rejected("nonfinite JSON constant")

def small_integer(token):
    need(len(token) <= 12, "integer token length")
    return int(token)


def enclose(raw):
    need(type(raw) is bytes and 0 < len(raw) <= MAX_INPUT_BYTES, "input byte limit/type")
    try:
        payload = json.loads(raw, object_pairs_hook=unique_object, parse_constant=reject_constant,
                             parse_int=small_integer)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise Rejected("JSON input") from exc
    need(type(payload) is dict and set(payload) in (
        {"eta_f64_bits", "atoms"}, {"eta_f64_bits", "atoms", "point_f64_bits"}), "payload keys")
    eta = word_fraction(payload["eta_f64_bits"])
    need(ETA_MIN <= eta <= ETA_MAX, "eta domain")
    atoms = payload["atoms"]
    need(type(atoms) is list and 1 <= len(atoms) <= MAX_ATOMS, "atom count")
    parsed, total = [], 0
    for atom in atoms:
        need(type(atom) is dict and set(atom) ==
             {"count", "reward_q32_raw", "continuation_f64_bits"}, "atom keys")
        count, reward = atom["count"], atom["reward_q32_raw"]
        need(type(count) is int and 1 <= count <= MAX_TOTAL, "positive bounded count")
        need(type(reward) is int and abs(reward) <= (1 << 32), "fitted Q32 reward domain")
        x = bounded(Fraction(reward, 1 << 32) + word_fraction(atom["continuation_f64_bits"]))
        need(abs(x) <= MAX_X, "payoff domain")
        parsed.append((count, x))
        total += count
    need(total <= MAX_TOTAL, "total count")
    point = word_fraction(payload["point_f64_bits"]) if "point_f64_bits" in payload else None
    center, maximum = min(x for _, x in parsed), max(x for _, x in parsed)
    need(eta * (maximum - center) <= MAX_U, "centered exponent domain")
    work = {"exp_terms": 0, "exp_squares": 0, "log_terms": 0}
    lower_sum = upper_sum = 0
    for count, x in parsed:
        lo, hi = exp_negative(bounded(eta * (x - center)), work)
        lower_sum += count * lo
        upper_sum += count * hi
    pl = max(Fraction(1, total), Fraction(lower_sum, total * GRID))
    pu = min(Fraction(1), Fraction(upper_sum, total * GRID))
    need(0 < pl <= pu <= 1, "positive partition interval")
    log_two = log_unit(Fraction(2), work)
    log_lo = Fraction(log_positive(pl, log_two, work)[0], GRID)
    log_hi = Fraction(log_positive(pu, log_two, work)[1], GRID)
    lower = max(center, bounded(center - log_hi / eta))
    upper = min(maximum, bounded(center - log_lo / eta))
    need(lower <= upper and upper - lower <= MAX_WIDTH, "CE width or intersection")
    point_report = None
    if point is not None:
        error_lower = max(Fraction(0), lower - point, point - upper)
        error_upper = max(abs(point - lower), abs(point - upper))
        point_report = {
            "f64_bits": payload["point_f64_bits"], "inside_reference_interval": lower <= point <= upper,
            "point_minus_reference": pair_record(point - upper, point - lower),
            "absolute_error": pair_record(error_lower, error_upper),
        }
    report = {
        "schema": "empirical-count-entropic-exact-input-interval-v1",
        "input_sha256": hashlib.sha256(raw).hexdigest(), "atom_count": len(parsed), "total_count": total,
        "eta_exact": rational_record(eta), "grid_bits": BITS, "work": work,
        "center": rational_record(center), "maximum": rational_record(maximum),
        "partition_interval": pair_record(pl, pu), "ce_interval": pair_record(lower, upper),
        "ce_width": rational_record(upper - lower), "f64_point": point_report,
        "interval_for_declared_exact_inputs": True, "input_provenance_verified": False,
        "population_error_bound": None, "production_adopted": False, "candidate_accepted": False,
    }
    need(len(json.dumps(report, sort_keys=True, separators=(",", ":")).encode("utf-8"))
         <= MAX_OUTPUT_BYTES, "output byte limit")
    return report
