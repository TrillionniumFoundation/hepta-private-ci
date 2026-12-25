"""New physical work only; historical origins and optional CE remain separate."""
from e96_work import Work as OriginalWork
from backtrack_work import Work as PhysicalWork, UNIT
from staged_work import CE_CAPACITY
from saved_error_budget import Work as Arithmetic
from forward_ledger import need


class Work(OriginalWork):
    def __init__(self, checkpoint):
        super().__init__()
        self.robust_arithmetic = Arithmetic(checkpoint)

    def reserve(self, seed, k, reuse=True):
        need(reuse is True and len(self.reservations) < 14,
             "bounded_new_hit_trial_only_no_physical_origin")
        PhysicalWork.reserve(self, seed, k)
        self.before["cache_hits"] = self.cache_hits
        self.before["cache_attempts"] = self.cache_attempts
        self.active.update(CE_capacity=dict(CE_CAPACITY), CE_evaluated=None,
                           baseline_reuse=True, cached_baseline_rows=None)
        self.active["reserved"] = {phase: self.cap(phase) for phase in UNIT}
        return dict(self.active)

    def check(self, completed):
        need(0 <= completed <= 14 and not self.origin_seeds,
             "no_historical_forward_charged_as_new_origin")
        super().check(completed)
        self.robust_arithmetic.checkpoint()
        need(self.robust_arithmetic.first_failure is None, "complete_robust_arithmetic")

    def report(self):
        value = super().report()
        value["robust_arithmetic"] = self.robust_arithmetic.report()
        value["historical_origin_forward_in_new_totals"] = False
        value["maximum_new_trials"] = 14
        return value
