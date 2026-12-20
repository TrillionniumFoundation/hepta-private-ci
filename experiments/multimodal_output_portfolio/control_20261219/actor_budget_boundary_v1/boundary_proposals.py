"""Finite rational proxy proposals. Actual F32 policy replay decides every law."""

from fractions import Fraction as F
import math
import struct


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def apportion(probabilities):
    if len(probabilities) != 5 or sum(probabilities) != 1 or min(probabilities) <= 0:
        raise ValueError("positive, normalized five-action proxy")
    quotas = [11 * p for p in probabilities]
    floors = [q.numerator // q.denominator for q in quotas]
    order = sorted(range(5), key=lambda i: (-(quotas[i] - floors[i]), i))
    winners = set(order[:11 - sum(floors)])
    return [1 + n + int(i in winners) for i, n in enumerate(floors)]


def proxy_targets(probability_words, action, original_counts):
    """Nearest different open interval on each side; event-only counts are excluded."""
    values = [F.from_float(float(v)) for v in probability_words]
    probabilities = [v / sum(values) for v in values]
    if not 0 <= action < 5 or apportion(probabilities) != original_counts:
        raise ValueError("proxy origin equals actual represented-word allocation")
    origin = probabilities[action]
    alpha = [F(0) if i == action else p / (1 - origin)
             for i, p in enumerate(probabilities)]
    slopes = [F(11) if i == action else -11 * alpha[i] for i in range(5)]
    offsets = [F(0) if i == action else 11 * alpha[i] for i in range(5)]
    events = {F(0), F(1)}

    def add(slope, offset, integer):
        if slope:
            root = (integer - offset) / slope
            if 0 < root < 1:
                events.add(root)

    for i in range(5):
        for integer in range(1, 11):
            add(slopes[i], offsets[i], integer)
    for i in range(5):
        for k in range(i + 1, 5):
            for integer in range(-10, 11):
                add(slopes[i] - slopes[k], offsets[i] - offsets[k], integer)
    boundaries = sorted(events)
    if len(boundaries) > 262:
        raise ValueError("260 isolated events plus endpoints")
    intervals = list(zip(boundaries, boundaries[1:]))
    chosen = []
    for side, pieces in (("left", reversed(intervals)), ("right", iter(intervals))):
        found = None
        for low, high in pieces:
            if (side == "left" and high > origin) or (side == "right" and low < origin):
                continue
            midpoint = (low + high) / 2
            row = [midpoint if i == action else alpha[i] * (1 - midpoint) for i in range(5)]
            counts = apportion(row)
            if counts != original_counts:
                found = {"side": side, "low": pair(low), "high": pair(high),
                         "midpoint": pair(midpoint), "proxy_counts": counts}
                break
        chosen.append(found if found is not None else {"side": side, "status": "no_different_open_interval"})
    return {"origin": pair(origin), "boundaries": [pair(x) for x in boundaries],
            "targets": chosen, "event_point_counts_exhausted": False}


def adjacent_word(raw, direction):
    value = struct.unpack("<f", raw)[0]
    bits = struct.unpack("<I", raw)[0]
    if value == 0:
        bits = 1 if direction > 0 else 0x80000001
    elif (value > 0) == (direction > 0):
        bits += 1
    else:
        bits -= 1
    return struct.pack("<I", bits)


def inverse_candidates(target, origin, base_preactivation, base_logit, old_word):
    """Libm inverse is a heuristic; nearest/adjacent F32 words are actual proposals."""
    if "midpoint" not in target:
        return {"status": target["status"]}, []
    s, s0 = F(*map(int, target["midpoint"])), F(*map(int, origin))
    delta = math.log(float(s)) - math.log1p(-float(s))
    delta -= math.log(float(s0)) - math.log1p(-float(s0))
    logit = base_logit + delta
    if not math.isfinite(logit) or not -1.5 < logit < 1.5:
        return {"status": "outside_open_tanh_range", "target_logit": logit}, []
    activation = math.atanh((2 / 3) * logit)
    old_value = struct.unpack("<f", old_word)[0]
    proposed = old_value + 2 * (activation - base_preactivation)
    try:
        nearest = struct.pack("<f", proposed)
    except (OverflowError, struct.error):
        return {"status": "unrepresentable_parameter_proposal"}, []
    words = [("nearest", nearest), ("lower", adjacent_word(nearest, -1)),
             ("upper", adjacent_word(nearest, 1))]
    return {"status": "mapped", "target_logit_f64_hex": struct.pack("<d", logit).hex(),
            "target_activation_f64_hex": struct.pack("<d", activation).hex(),
            "parameter_proposal_f64_hex": struct.pack("<d", proposed).hex()}, words
