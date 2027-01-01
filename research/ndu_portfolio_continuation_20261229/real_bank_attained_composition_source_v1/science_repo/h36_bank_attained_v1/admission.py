"""Concrete refusal of the still-missing live H36 lifecycle; no owner calls."""
from h36_weight_terminal_v1.common import Meter
from .guards import require_attained, remember, source_kind

MISSING = (
    "NEW_OBJECTIVE_BOUND_BEFORE_ACQUISITION",
    "ACTIVE_H36_OWNER_WITH_REAL_REMAINING_RESOURCE_AND_OPERATIONS",
    "ACQUISITION_PREFIX_SLOTS_AND_COMPLETE_FEES",
    "ACTUAL_OWNER_AND_DELIVERY_FEE_ADMISSION",
    "FINAL_RENDER_AND_DELIVERY_ADMISSION",
)


class LiveCompositionDenied(ValueError):
    code = "LIVE_BANK_H36_COMPOSITION_NOT_ADMITTED"

    def __init__(self, missing, record):
        super().__init__(self.code + ": " + ", ".join(missing))
        self.missing, self.record = missing, record


def require_live_owner_admission(evidence, *, work, trace):
    """Arithmetic evidence cannot revive a closed owner or authenticate a new one."""
    m = Meter(work, trace, (evidence,))
    try:
        def inspect():
            require_attained(evidence, work)
            value = dict(schema="hepta.bank-h36-live-admission-refusal.v1",
                status="REFUSED", code=LiveCompositionDenied.code,
                missing=MISSING, attained_digest=evidence.digest,
                source_kind=source_kind(evidence.session),
                actual_owner_calls=0, budget_resets=0, refunds=0,
                policy_execution_attempts=0, caller_boolean_override_supported=False,
                closed_owner_not_reactivated=True,
                conditional_arithmetic_remains_valid=True)
            trace["admission_refusal"] = value
            return value
        value = m.step("binding", 4096, inspect)
        raw, unused = evidence.session.family.journal.record(
            "bank_attained.live-refusal.json", value, 16384, m)
        trace["refusal_record"] = raw
        work.check()
        raise LiveCompositionDenied(MISSING, raw)
    except BaseException as error:
        remember(m, error)
        raise
