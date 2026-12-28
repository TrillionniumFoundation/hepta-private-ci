"""Source-only active-mask contract. No model import or execution entrypoint.

This describes a NEW local profile. It is not the old Joint/H2 runtime,
a sampler, a trained actor, a retained-graph writer, or a science normal.
The functions below have not been invoked by the author.
"""
from fractions import Fraction

PROFILE = "ndu.local-raw-flow.real-active-mask.contract.v1"
MODES = (0, 1, 2, 3)
SHAPES = ((64, 257), (3072,), (16000,), (12288,))
WIDTHS = (376, 768, 8000, 6144)
SELECTED_COUNTS = (4, 768, 8000, 6144)
GAIN_MIN = Fraction(1, 64)
GAIN_MAX = Fraction(63, 64)
DURATION_MIN = Fraction(3, 4)
DURATION_MAX = Fraction(5, 4)
WHOLE_BLOCK_PRICES = (Fraction(1, 2000),) * 4
WORK_KEYS = (
    "candidate_blocks", "text_selected_slots", "numeric_selected_coordinates",
    "candidate_multiply", "candidate_add", "candidate_tanh",
    "gain_multiply", "exp", "expm1", "flow_multiply", "flow_add",
    "flow_tanh", "candidate_vjp", "readout_vjp",
    "finish_compose", "finish_serialize", "finish_decode", "finish_visible_check",
)


def active_modes(mask):
    if type(mask) is not int or not 0 <= mask < 16:
        raise ValueError("Exact four-bit discrete mask; bool is not an integer mask")
    return tuple(m for m in MODES if mask & (1 << m))


def sparse_gain_domain(mask, gains, duration):
    """No hidden zero-gain call. Rational metadata, not a numerical operator."""
    modes = active_modes(mask)
    if type(gains) is not tuple or len(gains) != 4:
        raise TypeError("Four explicit sparse gain entries")
    if type(duration) is not Fraction or not DURATION_MIN <= duration <= DURATION_MAX:
        raise ValueError("Predeclared rational duration domain")
    for m, gain in enumerate(gains):
        if m in modes:
            if type(gain) is not Fraction or not GAIN_MIN <= gain <= GAIN_MAX:
                raise ValueError("Every active gain has the fixed strictly positive domain")
        elif gain is not None:
            raise ValueError("Inactive gain is absent, not an unexecuted zero word")
    return modes


def empty_work():
    return dict.fromkeys(WORK_KEYS, 0)


def forward_work(mask):
    """Declared mathematical primitives, excluding common/representation work."""
    result = empty_work()
    for m in active_modes(mask):
        width = WIDTHS[m]
        result["candidate_blocks"] += 1
        if m == 0:
            result["text_selected_slots"] += 4
            result["candidate_multiply"] += 1598 * 4
            result["candidate_add"] += 1598 * 4
        else:
            result["numeric_selected_coordinates"] += width
            result["candidate_multiply"] += 19 * width
            result["candidate_add"] += 20 * width
            result["candidate_tanh"] += width
            result["flow_tanh"] += width
        result["gain_multiply"] += 1
        result["exp"] += 1
        result["expm1"] += 1
        result["flow_multiply"] += width
        result["flow_add"] += 2 * width
    return result


def reverse_work(mask):
    modes = active_modes(mask)
    result = empty_work()
    result["candidate_vjp"] = len(modes)
    result["readout_vjp"] = int(bool(modes))
    return result


def _work(value):
    if type(value) is not dict or set(value) != set(WORK_KEYS):
        raise TypeError("Complete exact local work vector")
    if any(type(v) is not int or v < 0 for v in value.values()):
        raise ValueError("Nonnegative integer work; no clipping or missing categories")
    return value


def finish_work(emit_required):
    """The initial qualification has emit_required=False and makes no payload claim."""
    if type(emit_required) is not bool:
        raise TypeError("Explicit complete final-emission contract")
    result = empty_work()
    if emit_required:
        result.update(finish_compose=1, finish_serialize=4, finish_decode=4,
                      finish_visible_check=4)
    return result


def reserve_local(remaining, mask, *, reverse_required, emit_required):
    """New local subledger. External prefix and any real actor remain separate."""
    _work(remaining)
    if type(reverse_required) is not bool:
        raise TypeError("Explicit training-reverse reservation")
    charge = forward_work(mask)
    reverse = reverse_work(mask) if reverse_required else empty_work()
    finish = finish_work(emit_required)
    required = {k: charge[k] + reverse[k] + finish[k] for k in WORK_KEYS}
    if any(required[k] > remaining[k] for k in WORK_KEYS):
        raise ValueError("Whole mask plus reverse/finish must fit before dispatch")
    return {
        "schema": PROFILE,
        "mask": mask,
        "active_modes": active_modes(mask),
        "before": dict(remaining),
        "forward_reservation": charge,
        "reverse_reservation": reverse,
        "finish_reservation": finish,
        "emit_required": emit_required,
        "after_forward_reservation": {k: remaining[k] - charge[k] for k in WORK_KEYS},
        "local_subledger_only": True,
        "not_actual_completed_work": True,
    }


def whole_block_increment(mask):
    """New declared whole candidate+flow tariff; not calibrated physical cost."""
    return sum((WHOLE_BLOCK_PRICES[m] for m in active_modes(mask)), Fraction())


def charged_attempt_increment(mask, charged_modes):
    """No automatic refunds. Completion/UNKNOWN are separate retained states."""
    modes = active_modes(mask)
    if type(charged_modes) is not tuple:
        raise TypeError("Original ordered dispatch-intent/attempt mode list")
    if charged_modes != modes[:len(charged_modes)]:
        raise ValueError("Only the exact dispatched active prefix; no duplicates or inactive attempts")
    return sum((WHOLE_BLOCK_PRICES[m] for m in charged_modes), Fraction())


def full_cash_gate(remaining_cash, mask, finish_cash, decision_cash):
    """Common past cash is not subtracted again; no training/quality claim."""
    values = (remaining_cash, finish_cash, decision_cash)
    if any(type(v) is not Fraction or v < 0 for v in values):
        raise TypeError("Exact admitted nonnegative prices, not opaque floats")
    increment = whole_block_increment(mask) + finish_cash + decision_cash
    if increment > remaining_cash:
        raise ValueError("Whole active blocks and real decision/finish must fit")
    return {"required_new_cash": increment, "after_reserved_cash": remaining_cash - increment,
            "already_paid_prefix_must_be_bound_separately": True,
            "hardware_time_calibrated": False}
