"""A strict binary-law bridge from retained evidence; negative/positive axis."""
from fractions import Fraction
from .profile import ratio
from .words import decoded_pair

FRACTION_BITS = 3072
RAW_BITS = 4096


def bounded(value):
    if (type(value) is not Fraction or value.numerator.bit_length() > FRACTION_BITS
            or value.denominator.bit_length() > FRACTION_BITS):
        raise ValueError("bounded canonical exact fraction required")
    return value


def operation(work, name, left, right):
    work.take("evidence_fraction", 64)
    bounded(left)
    bounded(right)
    if name in ("add", "sub"):
        width = max(left.numerator.bit_length() + right.denominator.bit_length(),
                    right.numerator.bit_length() + left.denominator.bit_length()) + 1
        width = max(width, left.denominator.bit_length() + right.denominator.bit_length())
        result = lambda: left + right if name == "add" else left - right
    elif name == "div":
        if right <= 0:
            raise ValueError("positive evidence divisor required")
        width = max(left.numerator.bit_length() + right.denominator.bit_length(),
                    left.denominator.bit_length() + right.numerator.bit_length())
        result = lambda: left / right
    elif name == "mul":
        width = max(left.numerator.bit_length() + right.numerator.bit_length(),
                    left.denominator.bit_length() + right.denominator.bit_length())
        result = lambda: left * right
    else:
        raise ValueError("closed evidence operation set")
    if width > RAW_BITS:
        raise ValueError("raw evidence arithmetic exceeds finite bound")
    value = bounded(result())
    work.check()
    return value


def evidence(summary, work):
    work.take("decode_evidence_words", 512)
    retained = decoded_pair(summary, "retained_joint")
    lost = decoded_pair(summary, "lost_joint")
    lower = operation(work, "add", retained[0], lost[0])
    upper = operation(work, "add", retained[1], lost[1])
    if not 0 < lower <= upper <= 2:
        raise ValueError("positive full evidence enclosure required")
    return lower, upper


def finish_row(lower, upper, origin, work):
    if not 0 <= lower <= upper <= 1:
        raise ValueError("ordered full binary probability interval required")
    nominal = operation(work, "div", operation(work, "add", lower, upper), Fraction(2))
    radius = operation(work, "div", operation(work, "sub", upper, lower), Fraction(2))
    record = dict(origin=origin, axis=(-1, 1), positive_lo=ratio(lower),
                  positive_hi=ratio(upper), nominal_positive=ratio(nominal),
                  half_width=ratio(radius))
    return nominal, radius, record


def phase_row(summary, history_id, work):
    work.take("decode_phase_probability", 512)
    lower, upper = decoded_pair(summary, "p_plus_interval")
    return finish_row(lower, upper, dict(kind="phase", history_id=history_id), work)


def observation_row(parent, negative, positive, history_id, action_id, work):
    eh = evidence(parent, work)
    en, ep = evidence(negative, work), evidence(positive, work)
    div = lambda x, y: operation(work, "div", x, y)
    complement = lambda x: operation(work, "sub", Fraction(1), x)
    lower = max(Fraction(0), div(ep[0], eh[1]), complement(div(en[1], eh[0])))
    upper = min(Fraction(1), div(ep[1], eh[0]), complement(div(en[0], eh[1])))
    origin = dict(kind="observation", history_id=history_id, action_id=action_id,
                  parent_evidence=tuple(map(ratio, eh)),
                  negative_evidence=tuple(map(ratio, en)),
                  positive_evidence=tuple(map(ratio, ep)))
    return finish_row(lower, upper, origin, work)
