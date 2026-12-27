"""Small per-invocation resource ledger; no hardware tariff or new scheduler.

Whole-call units and the explicit T scalar counts are separate dimensions.
Unexpanded internals of an old primitive remain represented by its call unit.
The vector is NOT a count of every machine instruction or every model FLOP.
"""
from fractions import Fraction

DIMENSIONS = ("named_calls", "input_calls", "initial_calls", "state_word_calls",
    "readout_calls", "four_head_calls", "actor_calls", "kernel_calls", "cdf_calls",
    "driver_calls", "q_step_calls", "T_block_calls", "T_residual_multiplications",
    "T_residual_additions", "T_preview_comparisons", "T_complete_text_copy_words",
    "T_changed_window_assignments", "compose_calls", "serialize_calls", "decode_calls",
    "payload_bytes", "verification_calls")
LIMIT = 1 << 60


def vector(value):
    if (type(value) is not dict or set(value) != set(DIMENSIONS)
            or any(type(x) is not int or not 0 <= x <= LIMIT for x in value.values())):
        raise ValueError("Complete nonnegative bounded integer resource vector")
    return dict(value)


def cost(**entries):
    if set(entries) - set(DIMENSIONS):
        raise ValueError("Undeclared resource dimension")
    return vector({key:entries.get(key,0) for key in DIMENSIONS})


class Budget:
    """Local mutable accounting; each record is an ordinary serializable dict.

    Reservations bound complete calls before entry. Unknown failed work is not
    refunded. The whole attempt stops on any failure; this object never retries.
    It is not passed as an argument to generic returned-value serialization.
    """
    def __init__(self, caps):
        self.caps = vector(caps)
        self.used = cost()
        self.pending = None
        self.events = []
        self.failed = False

    def preflight(self, required):
        required = vector(required)
        if any(required[k] > self.caps[k] for k in DIMENSIONS):
            raise ValueError("Full fixed primitive plan exceeds a declared path budget")
        return required

    def begin(self, label, upper):
        upper = vector(upper)
        if self.failed or self.pending is not None:
            raise RuntimeError("No retry or overlapping primitive budget reservation")
        if any(self.used[k] + upper[k] > self.caps[k] for k in DIMENSIONS):
            raise ValueError("Insufficient remaining resources before actual call")
        self.pending = {"label":label,"upper":upper}
        for k in DIMENSIONS:
            self.used[k] += upper[k]

    def complete(self, actual=None):
        if self.pending is None or self.failed:
            raise RuntimeError("Actual return without reserved work")
        upper = self.pending['upper']
        actual = dict(upper) if actual is None else vector(actual)
        if any(actual[k] > upper[k] for k in DIMENSIONS):
            self.fail({"type":"WorkBoundExceeded","message":"Returned work exceeded frozen reservation",
                       "actual":actual,"reserved_upper":upper})
            raise ValueError("Retained actual return exceeds work bound")
        for k in DIMENSIONS:
            self.used[k] -= upper[k] - actual[k]
        self.events.append({**self.pending, "status":"RETURNED", "actual":actual})
        self.pending = None

    def fail(self, error):
        self.failed = True
        self.events.append({"pending":self.pending, "status":"FAILED_NO_REFUND", "error":error})
        self.pending = None

    def record(self):
        return {"caps":dict(self.caps), "reserved_or_actual_consumed":dict(self.used),
            "remaining":{k:self.caps[k]-self.used[k] for k in DIMENSIONS},
            "pending":self.pending,"events":tuple(self.events),"failed":self.failed,
            "kind":"source-defined call/explicit-scalar resources, not measured hardware time",
            "all_machine_instructions_counted":False,"quality_tariff_admitted":False}


def declared_operation_fee(record, prices):
    """Optional exact normative price; does NOT authorize an NDU/work profile.

    Every dimension must have an explicit nonnegative Fraction price, including
    zeros. Freeze those prices before an experiment; neither this function nor
    the generation entry chooses them after seeing quality.
    """
    if (type(prices) is not dict or set(prices) != set(DIMENSIONS)
            or any(type(v) is not Fraction or v < 0
                   or max(v.numerator.bit_length(),v.denominator.bit_length()) > 256
                   for v in prices.values())):
        raise ValueError("Complete frozen nonnegative bounded Fraction prices")
    if record.get("failed") is not False or record.get("pending") is not None:
        raise ValueError("This endpoint fee requires a complete successful local ledger")
    used = vector(record["reserved_or_actual_consumed"])
    return {"normative_operation_fee":sum((prices[k]*used[k] for k in DIMENSIONS),Fraction(0)),
        "prices":dict(prices),"measured_time_tariff":False,"old_work_reused":False,
        "new_C0_or_target_profile_authorized":False}
