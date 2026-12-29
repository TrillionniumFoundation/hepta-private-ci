"""Exact-real ties-to-even cells for generated missing samples only."""
from dataclasses import dataclass
from fractions import Fraction as Q
from head_edit_contracts import rational, OUTPUT_LENGTHS, ASCII_FIRST, ASCII_STOP

DEFAULT_QUANTIZER_GUARD = Q(1, 1024)
DEFAULT_TEXT_MARGIN = Q(1, 1024)


@dataclass(frozen=True)
class Cell:
    mode: int
    target: int
    guard: Q
    y_lower: Q
    y_upper: Q
    lower_closed: bool
    upper_closed: bool

    def lower_is_unbounded_preactivation(self):
        return self.y_lower == -1

    def upper_is_unbounded_preactivation(self):
        return self.y_upper == 1


def numeric_cell(mode, target, guard=Q(0)):
    if type(mode) is not int or mode not in OUTPUT_LENGTHS or type(target) is not int:
        raise ValueError("Explicit RGB or PCM generated-sample target required")
    guard = rational(guard, "quantizer guard")
    if not 0 <= guard < Q(1, 2):
        raise ValueError("Guard must lie in [0,1/2) integer-output units")
    low, high = (-32767, 32767) if mode == 2 else (0, 255)
    if not low <= target <= high:
        raise ValueError("Target unreachable by this generated-sample quantizer domain")
    raw_lower, raw_upper = Q(target) - Q(1, 2) + guard, Q(target) + Q(1, 2) - guard
    left, right = max(Q(low), raw_lower), min(Q(high), raw_upper)
    if not left < right:
        raise ValueError("Empty selected cell")
    # A clipped physical endpoint is admitted for machine tanh saturation.
    # Finite real tanh itself never attains +/-1; no finite atanh is requested.
    lc = guard > 0 or raw_lower <= low or target % 2 == 0
    uc = guard > 0 or raw_upper >= high or target % 2 == 0
    if mode == 2:
        yl, yu = left / 32767, right / 32767
    else:
        yl, yu = Q(2) * left / 255 - 1, Q(2) * right / 255 - 1
    return Cell(mode, target, guard, yl, yu, lc, uc)


def text_alignment(observed, missing, target):
    """Offline admission; missing/extent are supplied by observed-input admission.

    This helper does not establish a Memory owner or infer a mask from a target.
    Exact whole-text reconstruction additionally requires this fixed-byte layout.
    """
    if (type(observed) is not bytes or type(target) is not bytes
            or len(observed) > 63 or type(missing) is not tuple):
        raise ValueError("Original bounded observed bytes, explicit mask and target required")
    observed.decode("utf-8", "strict")
    target.decode("utf-8", "strict")
    if (any(type(i) is not int for i in missing)
            or tuple(sorted(set(missing))) != missing
            or any(not 0 <= i < len(observed) for i in missing)):
        raise ValueError("Unique ordered observed byte offsets required")
    if len(target) != len(observed):
        raise ValueError("Fixed-length composer cannot generate this target extent")
    hidden = frozenset(missing)
    if any(a != b for i, (a, b) in enumerate(zip(observed, target)) if i not in hidden):
        raise ValueError("Visible target bytes conflict with copied observations")
    if any(not ASCII_FIRST <= target[i] < ASCII_STOP for i in missing):
        raise ValueError("Generated missing text byte is outside ASCII 33:127")
    return tuple((i, target[i]) for i in missing)
