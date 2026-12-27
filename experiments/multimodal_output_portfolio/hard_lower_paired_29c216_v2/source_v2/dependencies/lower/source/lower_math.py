"""Exact real lower bounds for the existing fixed-extent memory codec.

No model, codec, target reader, optimizer, exp/log, or filesystem operation.
The selected derivatives are ordinary only when ordinary_derivative is true.
An outer recorded caller must retain a complete return before admitting its VJP.
"""
from fractions import Fraction as F

PROFILE = "ndu.mm4.hard-quality-lower-terminal.v1"
BIT_CAP = 4096
TEXT_SCALE = F(256)
YOUNG = F(1, 1024)
RGB_ARITHMETIC_ERROR = F(1, 1 << 44)
PCM_ARITHMETIC_ERROR = F(1, 1 << 38)
NUMERIC = {
    1: (3072, F(255, 2), F(255, 2), 255, 0, 255, RGB_ARITHMETIC_ERROR),
    2: (16000, F(32767), F(0), 65535, -32768, 32767, PCM_ARITHMETIC_ERROR),
    3: (12288, F(255, 2), F(255, 2), 255, 0, 255, RGB_ARITHMETIC_ERROR),
}


def fraction(value, label):
    if (type(value) is not F or value.numerator.bit_length() > BIT_CAP
            or value.denominator.bit_length() > BIT_CAP):
        raise ValueError(label + ": exact bounded Fraction required")
    return value


def _floor_zero(raw):
    fraction(raw, "raw quality")
    return max(F(0), raw), (raw != 0), (F(1) if raw > 0 else F(0))


def binary64_dyadic_in_unit_box(value):
    fraction(value, "numeric output")
    denominator = value.denominator
    if (not -1 <= value <= 1 or denominator & (denominator-1)
            or denominator.bit_length()-1 > 1074 or abs(value.numerator).bit_length() > 53):
        raise ValueError("An exact binary64 dyadic word in [-1,1], with no input re-rounding")
    return value


def text_geometry(observed, positions, target):
    """Pure extent/support check; original corruption admission is additional."""
    if (type(observed) is not bytes or type(target) is not bytes
            or not 1 <= len(observed) <= 63 or len(target) != len(observed)
            or type(positions) is not tuple
            or any(type(p) is not int or not 0 <= p < len(observed) for p in positions)
            or tuple(sorted(set(positions))) != positions):
        raise ValueError("Same fixed nonempty byte extent; variable length is not this profile")
    observed.decode("utf-8", "strict"); target.decode("utf-8", "strict")
    hidden = frozenset(positions)
    if any(observed[i] != target[i] for i in range(len(observed)) if i not in hidden):
        raise ValueError("Every visible byte must equal this original target")
    labels = tuple(target[p] for p in positions)
    if any(not 33 <= label <= 126 for label in labels):
        raise ValueError("Every missing target byte must be in the fixed generated alphabet")
    return {"byte_length": len(observed), "positions": positions, "labels": labels,
        "visible_equal": True, "no_insert_delete_or_EOS_branch": True}


def text_lower(logits, labels, *, byte_length):
    """All input-only missing positions, each with 94 legal ASCII logits.

    Caller proves same byte length and that every visible byte equals the
    target. No EOS, free-length decoding or arbitrary alignment is admitted.
    Labels are relative to ASCII33..126. Missing positions may be empty.
    """
    if (type(byte_length) is not int or not 1 <= byte_length <= 63
            or type(logits) is not tuple or type(labels) is not tuple
            or len(logits) != len(labels) or len(logits) > byte_length):
        raise ValueError("Fixed positive text extent and complete missing labels")
    records, total, local_bars, nonsmooth = [], F(0), [], []
    for index, (row, label) in enumerate(zip(logits, labels, strict=True)):
        if (type(row) is not tuple or len(row) != 94 or type(label) is not int
                or not 0 <= label < 94):
            raise ValueError("Exact94 logits and a legal target class")
        for value in row:
            fraction(value, "text logit")
        competitors = tuple(i for i in range(94) if i != label)
        maximum = max(row[i] for i in competitors)
        active = tuple(i for i in competitors if row[i] == maximum)
        chosen = active[0]
        gap = maximum - row[label]
        pre_hinge = F(1) + gap / TEXT_SCALE
        hinge = max(F(0), pre_hinge)
        total += hinge
        branch = [F(0)] * 94
        if pre_hinge > 0:
            branch[label] += F(1, byte_length) / TEXT_SCALE
            branch[chosen] -= F(1, byte_length) / TEXT_SCALE
        if pre_hinge == 0:
            nonsmooth.append((index, "hinge_zero"))
        elif pre_hinge > 0 and len(active) != 1:
            nonsmooth.append((index, "active_competitor_tie"))
        local_bars.append(tuple(branch))
        records.append({"index": index, "label": label, "competitor_maximum": maximum,
            "active_competitors": active, "chosen_competitor": chosen,
            "gap": gap, "pre_hinge": pre_hinge, "mistake_upper": hinge})
    raw = F(1) - total / byte_length
    value, floor_regular, multiplier = _floor_zero(raw)
    # Strictly negative raw quality has a locally constant clipped value.
    if raw < 0:
        nonsmooth = []
    if not floor_regular:
        nonsmooth.append((-1, "quality_floor_zero"))
    gradient = tuple(tuple(multiplier * x for x in row) for row in local_bars)
    return {"schema": PROFILE + ".text", "value": value, "raw_quality": raw,
        "byte_length": byte_length, "missing_count": len(logits),
        "scale": TEXT_SCALE, "mistake_sum_upper": total, "records": tuple(records),
        "gradient": gradient, "ordinary_derivative": not nonsmooth,
        "boundary_reasons": tuple(nonsmooth), "fixed_extent_no_EOS": True,
        "hard_argmax_gradient_claimed": False}


def numeric_lower(mode, values, target_codes):
    """Values are all and only the original missing positions, in order.

    Full N and integer D match the original quality denominator. Visible
    positions must already have been proved equal to the target by the caller.
    """
    if type(mode) is not int or mode not in NUMERIC:
        raise ValueError("Original numeric mode1/2/3")
    n, scale, offset, denominator, low, high, arithmetic = NUMERIC[mode]
    if (type(values) is not tuple or type(target_codes) is not tuple
            or len(values) != len(target_codes) or len(values) > n):
        raise ValueError("Complete fixed missing sample binding")
    for x, target in zip(values, target_codes, strict=True):
        binary64_dyadic_in_unit_box(x)
        if type(target) is not int or not low <= target <= high:
            raise ValueError("Original bounded output and full integer target domain")
    rounding_radius = F(1, 2) + arithmetic
    residuals = tuple(scale*x + offset - target
        for x, target in zip(values, target_codes, strict=True))
    sum_squares = sum((r*r for r in residuals), F(0))
    square_error_upper = ((F(1) + YOUNG)*sum_squares
        + len(values)*(F(1) + F(1)/YOUNG)*rounding_radius*rounding_radius)
    divisor = F(n * denominator * denominator)
    raw = F(1) - square_error_upper/divisor
    value, ordinary, multiplier = _floor_zero(raw)
    gradient = tuple(multiplier * -2*(F(1) + YOUNG)*scale*r/divisor for r in residuals)
    return {"schema": PROFILE + ".numeric", "mode": mode,
        "value": value, "raw_quality": raw, "full_length": n,
        "missing_count": len(values), "scale": scale, "offset": offset,
        "integer_denominator": denominator, "young": YOUNG,
        "arithmetic_error": arithmetic, "rounding_radius": rounding_radius,
        "residuals": residuals, "sum_residual_squares": sum_squares,
        "integer_squared_error_upper": square_error_upper,
        "gradient": gradient, "ordinary_derivative": ordinary,
        "exact_binary64_input_words": True,
        "boundary_reasons": (() if ordinary else ("quality_floor_zero",)),
        "round_or_floor_derivative_claimed": False}


def joint_lower(qualities):
    if type(qualities) is not tuple or len(qualities) != 4:
        raise ValueError("Four original modality qualities")
    for q in qualities:
        fraction(q, "modality lower bound")
        if not 0 <= q <= 1:
            raise ValueError("Common [0,1] quality box")
    smallest = min(qualities)
    active = tuple(i for i, q in enumerate(qualities) if q == smallest)
    chosen = active[0]
    weights = tuple(F(1, 8) + (F(1, 2) if i == chosen else F(0)) for i in range(4))
    value = sum(qualities, F(0))/8 + smallest/2
    return {"schema": PROFILE + ".joint", "value": value,
        "qualities": qualities, "minimum": smallest, "active_minima": active,
        "chosen_minimum": chosen, "gradient": weights,
        "ordinary_derivative": len(active) == 1,
        "boundary_reasons": (() if len(active) == 1 else ("joint_minimum_tie",)),
        "normalized_soft_min_used": False, "hard_min_of_lower_bounds": True}


def require_ordinary(value):
    """Called only after the complete selected-branch return was retained."""
    if type(value) is not dict or value.get("ordinary_derivative") is not True:
        raise ValueError("No ordinary VJP at the declared branch boundary")
    return value
