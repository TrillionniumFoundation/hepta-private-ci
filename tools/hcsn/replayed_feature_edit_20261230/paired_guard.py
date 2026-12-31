"""Serial paired execution with an exact budget on returned numerical scores.

This is a research wrapper, not an adoption or action authorization service.
Both models consume the same realized inputs from their own fresh states.
"""
from fractions import Fraction
import math
import threading

import numpy as np

from ..leased_stem_20261230.model import Stem, immutable


class PairedOutputGuard:
    """Release a candidate score only after comparison to the paired baseline.

The check is exact on the two returned binary64 vectors. It does not certify
semantic correctness, a different counterfactual history, or a whole model.
State ownership prevents a caller from silently substituting stale states.
"""

    def __init__(self, base, candidate, *, drift_budget):
        if (type(base) is not Stem or type(candidate) is not Stem
                or base.config_json != candidate.config_json
                or base.encoder != candidate.encoder or base.contract != candidate.contract
                or base.exact_receipt != candidate.exact_receipt
                or base.backend != "numpy" or candidate.backend != "numpy"):
            raise ValueError("matching immutable NumPy Stem contracts required")
        if (isinstance(drift_budget, (bool, np.bool_))
                or not math.isfinite(drift_budget) or drift_budget <= 0):
            raise ValueError("positive finite numerical drift budget required")
        self._base, self._candidate = base, candidate
        self._budget = Fraction(float(drift_budget))
        self._base_state, self._candidate_state = base.initial(), candidate.initial()
        self._lock = threading.Lock()

    def step(self, inputs, *, elapsed=1.):
        """Return an immutable selected output and a per-event decision receipt.

A candidate arithmetic failure permanently disables its shadow in this guard.
Baseline failure propagates without releasing an output or committing state.
"""
        if np.iscomplexobj(inputs):
            raise ValueError("real numeric input required")
        observed = immutable(inputs)
        elapsed = float(elapsed)
        with self._lock:
            with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
                baseline, base_next, _ = self._base.step(observed, self._base_state, elapsed=elapsed)
            candidate, candidate_next, error = None, None, None
            if self._candidate_state is not None:
                try:
                    with np.errstate(over="raise", invalid="raise", divide="raise", under="ignore"):
                        candidate, candidate_next, _ = self._candidate.step(
                            observed, self._candidate_state, elapsed=elapsed)
                except (ValueError, ArithmeticError) as exc:
                    error = type(exc).__name__
            differences = None if candidate is None else [
                abs(Fraction(float(a))-Fraction(float(b)))
                for a, b in zip(candidate, baseline, strict=True)]
            drift = None if differences is None else max(differences)
            accepted = drift is not None and drift <= self._budget
            if accepted:
                decision = "CANDIDATE_WITHIN_NUMERIC_BUDGET"
            elif candidate is not None:
                decision = "BASE_FALLBACK_DRIFT"
            else:
                decision = "BASE_FALLBACK_CANDIDATE_ERROR" if error else "BASE_ONLY_AFTER_CANDIDATE_ERROR"
            output = immutable(candidate if accepted else baseline)
            receipt = {
                "schema": "hepta.hcsn.paired-output-guard.v1",
                "event_cursor": base_next.cursor,
                "base_model_id": self._base.identity,
                "candidate_model_id": self._candidate.identity,
                "selected_model_id": self._candidate.identity if accepted else self._base.identity,
                "decision": decision,
                "drift_budget_exact": str(self._budget),
                "candidate_numeric_drift_exact": None if drift is None else str(drift),
                "released_numeric_drift_exact": str(drift if accepted else Fraction(0)),
                "worst_output_coordinate": None if drift is None else differences.index(drift),
                "candidate_error_type": error,
                "candidate_shadow_enabled": candidate_next is not None,
                "whole_model_admission": False,
            }
            self._base_state, self._candidate_state = base_next, candidate_next
            return output, receipt
