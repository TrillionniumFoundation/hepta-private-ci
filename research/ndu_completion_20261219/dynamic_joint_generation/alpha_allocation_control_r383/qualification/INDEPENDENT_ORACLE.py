"""SOURCE_ONLY independent small references for the fixed allocation menu.

No candidate import, polynomial projection, Horner evaluation, risk or H.
These functions have not been imported or run by the reviewer.
"""
from fractions import Fraction as Q

MASKS = ((0, 0), (1, 0), (0, 1), (1, 1))


def exact(value):
    if type(value) is not Q:
        raise ValueError("oracle requires exact Fraction")
    return value


def direct_mask_product(weights, rates, state, x):
    """Only the five frozen continuing normal cases; not a new simulator."""
    if (type(weights) is not tuple or len(weights) != 2
            or type(rates) is not tuple or len(rates) != 2
            or any(type(row) is not tuple or len(row) != 2 for row in rates)
            or type(state) is not tuple or len(state) != 4):
        raise ValueError("fixed direct-product shapes")
    if any(type(v) is not int for v in state):
        raise ValueError("exact state labels")
    image, speech, budget, ticks = state
    if budget not in (1, 2) or ticks <= 0:
        raise ValueError("this reference only evaluates continue")
    x = exact(x)
    if not 0 <= x <= 1:
        raise ValueError("unit allocation")
    weights = tuple(exact(v) for v in weights)
    if any(v < 0 for v in weights) or sum(weights) != 1:
        raise ValueError("exact normalized latent weights")
    if any(not 0 <= exact(v) <= 1 for row in rates for v in row):
        raise ValueError("unit rates")
    total = [Q(0), Q(0), Q(0), Q(0)]
    for weight, row in zip(weights, rates):
        image_success = row[0] * x if image < 2 else Q(0)
        speech_success = row[1] * (1 - x) if speech < 2 else Q(0)
        atom = ((1 - image_success) * (1 - speech_success),
                image_success * (1 - speech_success),
                (1 - image_success) * speech_success,
                image_success * speech_success)
        for j in range(4):
            total[j] += weight * atom[j]
    if sum(total) != 1 or any(v < 0 for v in total):
        raise ArithmeticError("direct products did not form a law")
    allowed = tuple(j for j, (im, sp) in enumerate(MASKS)
                    if im + sp <= budget and
                    (not im or image < 2) and (not sp or speech < 2))
    denominator = sum(total[j] for j in allowed)
    if denominator <= 0:
        raise ArithmeticError("empty conditional law")
    return {"raw": tuple(total), "normalizer": denominator,
            "masks": tuple(MASKS[j] for j in allowed),
            "probabilities": tuple(total[j] / denominator for j in allowed)}


def declared_cover_value(case_id, x):
    """Independent externally supplied truth, never an original NDU value."""
    x = exact(x)
    if not 0 <= x <= 1:
        raise ValueError("unit cover argument")
    if case_id in ("C0", "C1", "C2", "C3"):
        return x - 2
    if case_id == "C4":
        return Q(-3, 2)
    if case_id == "N3":
        return -2 + min(x, 1 - x)
    if case_id == "N4":
        return x - 2
    raise ValueError("not a frozen external function")


def declared_stop_value(case_id):
    if case_id == "C3":
        return Q(-23, 20)
    if case_id == "C4":
        return Q(-3, 2)
    raise ValueError("this frozen case has no direct STOP value")
