"""Closed numeric public policies; the runtime owns state, observers and RNGs."""

from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path

import numpy as np

from .portfolio_ridge_v4 import PortfolioRidgeV4
from .sampled_branch_study_v3 import SUFFIXES, static_schedules


PROFILE = "hepta.closed-paid-public-portfolio-policy.v4"
ARMS = ("stop0", "global_fixed", "initial_public_q41", "paid_prefix_input_history_q5", "paid_prefix_innovation_q5")
_HEAD_PREDICT = PortfolioRidgeV4.predict
_HEAD_RECEIPT = PortfolioRidgeV4.receipt


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _sha(value):
    return hashlib.sha256(_canonical(value).encode()).hexdigest()


def _pin(value):
    return type(value) is str and len(value) == 64 and all(character in "0123456789abcdef" for character in value)


def source_pins():
    return {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ("online_portfolio_policy_v4.py", "portfolio_ridge_v4.py", "sampled_branch_study_v3.py",
                         "sampled_branch_predictor_v3.py")}


@dataclass(frozen=True, slots=True)
class OnlinePortfolioPolicyV4:
    arm: str
    expected_model_sha256: str
    parent_train_freeze_sha256: str
    head: PortfolioRidgeV4 | None = None
    fixed_schedule: tuple | None = None
    _initial_head_receipt: str = field(init=False, repr=False)
    _initial_source_receipt: str = field(init=False, repr=False)
    _initial_registration: str = field(init=False, repr=False)

    def __post_init__(self):
        if self.arm not in ARMS or not _pin(self.expected_model_sha256) or not _pin(self.parent_train_freeze_sha256):
            raise ValueError("A registered arm and exact model/TRAIN binding are required")
        has_head = self.arm not in {"stop0", "global_fixed"}
        if has_head:
            count = 41 if self.arm == "initial_public_q41" else 5
            if type(self.head) is not PortfolioRidgeV4 or self.head.outputs != count or self.fixed_schedule is not None:
                raise ValueError("The registered arm requires its exact 5/41-output head and no hidden schedule")
        elif self.head is not None:
            raise ValueError("STOP0 and global fixed must not execute or carry a hidden Q head")
        if self.arm == "global_fixed":
            if type(self.fixed_schedule) is not tuple or self.fixed_schedule not in static_schedules():
                raise ValueError("Global fixed must be one of the complete canonical legal schedules")
        elif self.fixed_schedule is not None:
            raise ValueError("Only the global-fixed arm accepts a predetermined schedule")
        object.__setattr__(self, "_initial_head_receipt", _canonical(None if self.head is None else self.head.receipt()))
        object.__setattr__(self, "_initial_source_receipt", _canonical(source_pins()))
        object.__setattr__(self, "_initial_registration", _canonical(
            [self.arm, self.expected_model_sha256, self.parent_train_freeze_sha256, self.fixed_schedule]))

    def snapshot(self):
        if (type(self) is not OnlinePortfolioPolicyV4 or OnlinePortfolioPolicyV4.snapshot is not _SNAPSHOT
                or OnlinePortfolioPolicyV4.query is not _QUERY or PortfolioRidgeV4.predict is not _HEAD_PREDICT
                or PortfolioRidgeV4.receipt is not _HEAD_RECEIPT):
            raise ValueError("Unregistered policy/head type or in-memory method replacement")
        if _canonical(source_pins()) != self._initial_source_receipt:
            raise ValueError("Registered public-policy source changed after construction")
        if _canonical([self.arm, self.expected_model_sha256, self.parent_train_freeze_sha256, self.fixed_schedule]) != self._initial_registration:
            raise ValueError("Registered arm/model/TRAIN/schedule changed after construction")
        if self.head is not None:
            if type(self.head) is not PortfolioRidgeV4 or any(getattr(self.head, key).flags.writeable
                    for key in ("mean", "scale", "weights", "intercept")):
                raise ValueError("Public policy parameters must stay owned and read-only")
            if _canonical(self.head.receipt()) != self._initial_head_receipt:
                raise ValueError("Public head identity changed after policy registration")
        return {"schema": PROFILE, "arm": self.arm, "expected_model_sha256": self.expected_model_sha256,
            "parent_train_freeze_sha256": self.parent_train_freeze_sha256, "head": json.loads(self._initial_head_receipt),
            "fixed_schedule": self.fixed_schedule, "source_sha256": json.loads(self._initial_source_receipt),
            "budget_service_credits": 140, "horizon": 2, "resource_observation": "logical_zero",
            "query_service_credits": 0, "query_CPU_wall_priced": True,
            "source_ids_targets_observers_or_future_in_query_API": False,
            "schedule_order_sha256": _sha(static_schedules()), "suffix_order_sha256": _sha(SUFFIXES)}

    def query(self, public_features):
        """Pure numeric selection; timing and state/RNG guards belong to runtime."""
        before = self.snapshot()
        if self.head is None:
            raise ValueError("This registered arm must not perform a Q query")
        if type(public_features) is not np.ndarray or public_features.dtype != np.float64 or public_features.shape != (1, self.head.feature_width):
            raise ValueError("One complete public vector is the sole numeric query argument")
        owned = np.array(public_features, dtype=np.float64, copy=True)
        values = self.head.predict(owned)
        choice = int(values[0].argmin())
        schedule = static_schedules()[choice] if self.head.outputs == 41 else SUFFIXES[choice]
        if self.snapshot() != before:
            raise ValueError("A public query mutated registered policy state")
        return {"choice": choice, "schedule": schedule, "predicted_risk_moments": values[0].tolist(),
                "negative_prediction_count": int((values < 0).sum()), "canonical_argmin": True}


_SNAPSHOT = OnlinePortfolioPolicyV4.snapshot
_QUERY = OnlinePortfolioPolicyV4.query
