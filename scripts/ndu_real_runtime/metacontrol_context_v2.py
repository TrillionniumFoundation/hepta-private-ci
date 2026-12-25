"""Context-bound v2 entry points over the shared Current numeric implementation.

The v1 module remains an explicit compatibility API. Every public operation here
requires the original complete CriticContext; missing identity never selects v1.
"""

from dataclasses import dataclass
import time

from . import metacontrol as _numeric
from .critic_context import CriticContext, CriticContextError, context_digest, require_context
from .metacontrol import (
    ACTIONS, CONTINUATIONS, MAX_PARAMETER_ABS, MIN_SCALE, MODES,
    PublicControlState, _base, _cell, _digest, _finite, _probability,
    _probability_head, _sha, _source_weights,
)


@dataclass(frozen=True)
class ObservedContinuation(_numeric.ObservedContinuation):
    context: CriticContext | None = None
    evidence_context_sha256: str | None = None

    def __post_init__(self):
        if self.evidence_context_sha256 != context_digest(self.context):
            raise CriticContextError(
                "recalibration_required: observation evidence context differs"
            )
        super().__post_init__()


def _records(records, context):
    require_context(context)
    rows = tuple(records)
    if (
        not rows
        or len(rows) > 100000
        or any(not isinstance(row, ObservedContinuation) for row in rows)
    ):
        raise ValueError("Expected a nonempty bounded observation collection")
    if len({row.decision_id for row in rows}) != len(rows):
        raise ValueError("Repeated decision IDs would duplicate one observation")
    for row in rows:
        require_context(row.context, context)
    return rows


class MetacontrolHeads(_numeric.MetacontrolHeads):
    """Strict identity admission with the unchanged numerical solver and guards."""

    @property
    def context(self):
        return getattr(self, "_context", None)

    def _require_context(self, context):
        expected = require_context(self.context)
        require_context(context, expected)
        pin = context_digest(expected)
        if self.receipt.get("critic_context_sha256") != pin or (
            self.calibration is not None
            and self.calibration.get("critic_context_sha256") != pin
        ):
            raise CriticContextError(
                "recalibration_required: fit or calibration context differs"
            )

    def _numeric_view(self):
        # Internal only: shared storage, with no recursive public API dispatch.
        # Public methods below admit context and rows before requesting this view.
        view = _numeric.MetacontrolHeads()
        view.__dict__ = self.__dict__
        return view

    def predict(self, state, action, *, context=None):
        self._require_context(context)
        return {
            **self._numeric_view().predict(state, action),
            "critic_context_sha256": context_digest(self.context),
        }

    def calibrate(self, records, *, alpha=0.1, context=None):
        self._require_context(context)
        if self.calibration is not None:
            raise ValueError(
                "Calibration is frozen; fit a new candidate to recalibrate"
            )
        rows = _records(records, context)
        result = self._numeric_view().calibrate(rows, alpha=alpha)
        pin = context_digest(context)
        self.calibration["critic_context_sha256"] = pin
        return {"critic_context_sha256": pin, **result}

    def choose(
        self,
        state,
        *,
        mode="point",
        light_action="STOP",
        margin=0.0,
        action_cost_bounds=None,
        finalization_reserve=0.0,
        context=None,
    ):
        started = time.perf_counter()
        if type(state) is not PublicControlState or "STOP" not in state.legal_actions:
            raise ValueError("A valid public state with legal STOP is required")
        if mode not in MODES or light_action not in state.legal_actions:
            raise ValueError("Unknown mode or illegal light fallback")
        try:
            self._require_context(context)
        except CriticContextError as error:
            return "STOP", {
                "scores_relative_to_stop": {"STOP": 0.0},
                "unsupported": {
                    action: str(error)
                    for action in state.legal_actions
                    if action != "STOP"
                },
                "fallback": True,
                "recalibration_required": True,
                "reason": str(error),
                "mode": mode,
                "full_cost_observed": False,
                "cost_disposition": "HOLD",
                "controller_seconds": time.perf_counter() - started,
                "controller_cost_requires_caller_accounting": True,
                "owner_predispatch_budget_check_required": True,
                "production_update": "no-update",
            }
        selected, detail = self._numeric_view().choose(
            state,
            mode=mode,
            light_action=light_action,
            margin=margin,
            action_cost_bounds=action_cost_bounds,
            finalization_reserve=finalization_reserve,
        )
        detail.update(
            recalibration_required=False,
            critic_context_sha256=context_digest(context),
            controller_seconds=time.perf_counter() - started,
        )
        return selected, detail

    def diagnostics(self, records, *, context=None):
        self._require_context(context)
        if self.calibration is None:
            raise ValueError("Freeze calibration before accessing future diagnostics")
        rows = _records(records, context)
        return self._numeric_view().diagnostics(rows)

    def snapshot(self):
        self._require_context(self.context)
        return {
            "context": self.context.to_wire(),
            "critic_context_sha256": context_digest(self.context),
            **self._numeric_view().snapshot(),
        }


def fit_heads(records, *, ridge=0.001, context=None):
    """Fit with the original source-balanced numeric implementation after admission."""
    started = time.perf_counter()
    rows = _records(records, context)
    numeric = _numeric.fit_heads(rows, ridge=ridge)
    candidate = MetacontrolHeads()
    candidate.__dict__ = numeric.__dict__
    candidate._context = context
    candidate.receipt.update(
        schema="ndu.real.metacontrol-fit.v2",
        critic_context_sha256=context_digest(context),
        training_seconds=time.perf_counter() - started,
    )
    return candidate
