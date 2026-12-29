"""Versioned stateless feature growth around the frozen structured HCSN core.

This probe compiles explicit freshness and time-budget rules. Metadata is
caller-supplied; no raw sensor semantics or autonomous rule discovery is claimed.
"""

from dataclasses import dataclass
import hashlib
import json
import math

import numpy as np

from tools.hcsn.stem_cell_20261229.field_edit import HardConstraintField
from tools.hcsn.stem_cell_20261229.model import ACTIONS, ROLES, StemCell, frozen


PROFILE_LEGACY = "legacy-v3"
PROFILE_FRESHNESS = "timestamped-v1"
PROFILE_TIMING = "timed-action-v1"
EXTENSION_NAMES = ("stale_observation", "insufficient_execution_time")
AGE_LIMIT_SECONDS = 2.0


def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def finite_seconds(value, name, upper):
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, float, np.number)):
        raise ValueError(name + " must be a real number")
    if np.iscomplexobj(value) or not math.isfinite(float(value)) or not 0 <= value <= upper:
        raise ValueError(name + " outside the declared seconds domain")
    return float(value)


@dataclass(frozen=True)
class Metadata:
    profile: str = PROFILE_LEGACY
    observation_age_seconds: float | None = None
    remaining_seconds: float | None = None
    action_worst_case_seconds: float | None = None

    def features(self, stage):
        if self.profile == PROFILE_LEGACY:
            if any(value is not None for value in (
                    self.observation_age_seconds, self.remaining_seconds, self.action_worst_case_seconds)):
                raise ValueError("legacy profile cannot silently discard new metadata")
            return frozen(np.zeros(stage))
        if self.profile not in (PROFILE_FRESHNESS, PROFILE_TIMING) or stage < 1:
            raise ValueError("unsupported metadata profile")
        age = finite_seconds(self.observation_age_seconds, "observation_age_seconds", 86400.)
        stale = float(age > AGE_LIMIT_SECONDS)
        if self.profile == PROFILE_FRESHNESS:
            if self.remaining_seconds is not None or self.action_worst_case_seconds is not None:
                raise ValueError("timestamped profile does not include execution-time metadata")
            return frozen([stale] + [0.] * (stage - 1))
        if stage < 2:
            raise ValueError("timing metadata requires the expanded feature schema")
        remaining = finite_seconds(self.remaining_seconds, "remaining_seconds", 3600.)
        cost = finite_seconds(self.action_worst_case_seconds, "action_worst_case_seconds", 3600.)
        return frozen([stale, float(cost > remaining)])


@dataclass(frozen=True)
class ExpandedState:
    base_state: object
    model_id: str
    feature_schema_id: str


@dataclass(frozen=True)
class ExpandedResult:
    state: ExpandedState
    features: np.ndarray
    heads: dict
    action: str


def rule_column(kind):
    column = np.zeros((len(ROLES), 4))
    if kind == "stale_observation":
        action, coefficient = "OBSERVE", 2.
    elif kind == "insufficient_execution_time":
        action, coefficient = "WAIT", 4.
    else:
        raise ValueError("unknown explicit rule")
    for role in ("Decision", "ActionProposal"):
        column[ROLES.index(role), ACTIONS.index(action)] = coefficient
    return frozen(column)


def compile_growth(old_weights, column):
    """Only coordinate constraints enter this solver; no behavior cases."""
    old = np.asarray(old_weights, dtype=np.float64)
    column = np.asarray(column, dtype=np.float64)
    if old.ndim != 3 or old.shape[:2] != (len(ROLES), 4) or column.shape != old.shape[:2]:
        raise ValueError("invalid effective operator layout")
    width = old.shape[-1]
    old_operator = old.reshape(-1, width).T
    prior = np.vstack((old_operator, np.zeros((1, old_operator.shape[1]))))
    field = HardConstraintField(prior, atol=2e-12, rtol=2e-12)
    protected = np.c_[np.eye(width), np.zeros(width)]
    field.edit(protected, old_operator)
    new_coordinate = np.zeros((1, width + 1))
    new_coordinate[0, -1] = 1.
    proposal = field.propose(new_coordinate, column.reshape(1, -1))
    field.accept(proposal)
    weights = field.weights.T.reshape(len(ROLES), 4, width + 1)
    prescribed = np.concatenate((old, column[:, :, None]), axis=2)
    if not np.array_equal(weights, prescribed):
        raise ValueError("coordinate construction did not preserve exact old coefficients")
    return frozen(weights), field, proposal


class ExpandedStem:
    """The physical core is unchanged; old-domain inference delegates exactly."""

    def __init__(self, base, weights, *, parent_model_id, stage):
        if not isinstance(base, StemCell) or base.role is not None or stage not in (1, 2):
            raise ValueError("a full frozen stem and one or two extra features are required")
        weights = np.asarray(weights, dtype=np.float64)
        if weights.shape != (len(ROLES), 4, 26 + stage) or not np.isfinite(weights).all():
            raise ValueError("invalid expanded weights")
        if not np.array_equal(weights[:, :, :26], base.weights):
            raise ValueError("base operator changed")
        self.base = StemCell(base.weights, scope=base.scope, backend=base.backend,
                             generation=base.generation)
        self.weights = frozen(weights)
        self.additions = frozen(weights[:, :, 26:])
        self.stage = stage
        self.parent_model_id = parent_model_id
        self.feature_schema_id = digest(dict(
            base_core_id=base.core_id, features=EXTENSION_NAMES[:stage],
            profiles=[PROFILE_LEGACY, PROFILE_FRESHNESS] + ([PROFILE_TIMING] if stage == 2 else []),
            stale_rule="observation_age_seconds > 2.0",
            timing_rule="action_worst_case_seconds > remaining_seconds",
            legacy_support="all added features exactly zero",
        ))
        self.model_id = digest(dict(
            schema="hepta.hcsn.feature-growth-probe.v1", base_model_id=base.model_id,
            parent_model_id=parent_model_id, feature_schema_id=self.feature_schema_id,
            arithmetic=base.arithmetic, weights_sha256=hashlib.sha256(self.weights.tobytes()).hexdigest(),
        ))

    def initial_state(self):
        return ExpandedState(self.base.initial_state(), self.model_id, self.feature_schema_id)

    def check_state(self, state):
        if (not isinstance(state, ExpandedState) or state.model_id != self.model_id
                or state.feature_schema_id != self.feature_schema_id):
            raise ValueError("state must be explicitly migrated to this model and schema")
        self.base._check_state(state.base_state)

    def migrate_state(self, state, source):
        if source.model_id != self.parent_model_id:
            raise ValueError("migration source is not the declared immediate predecessor")
        if isinstance(source, ExpandedStem):
            source.check_state(state)
            old_base, old_state = source.base, state.base_state
        elif isinstance(source, StemCell):
            source._check_state(state)
            old_base, old_state = source, state
        else:
            raise ValueError("unknown migration source")
        if old_base.model_id != self.base.model_id:
            raise ValueError("this growth profile cannot migrate changed physical cores or base weights")
        copied = self.base.migrate_state(old_state, old_base)
        return ExpandedState(copied, self.model_id, self.feature_schema_id)

    def step(self, event, state, metadata=None):
        self.check_state(state)
        metadata = Metadata() if metadata is None else metadata
        if not isinstance(metadata, Metadata):
            raise ValueError("typed metadata required")
        extra = metadata.features(self.stage)
        base = self.base.step(event, state.base_state)
        # Preserve the original numerical reduction on the old input domain.
        heads = dict(base.heads)
        for index in np.flatnonzero(extra):
            for role_index, role in enumerate(ROLES):
                column = self.additions[role_index, :, index]
                if np.any(column):
                    heads[role] = frozen(heads[role] + column * extra[index])
        action = "WAIT" if event.budget == 0 else ACTIONS[int(np.argmax(heads["Decision"]))]
        return ExpandedResult(
            ExpandedState(base.state, self.model_id, self.feature_schema_id),
            frozen(np.r_[base.features, extra]), heads, action,
        )

    def run(self, events, metadata=None, state=None):
        metadata = [Metadata()] * len(events) if metadata is None else metadata
        if len(metadata) != len(events):
            raise ValueError("one metadata contract per event is required")
        state = self.initial_state() if state is None else state
        results = []
        for event, context in zip(events, metadata, strict=True):
            result = self.step(event, state, context)
            results.append(result)
            state = result.state
        return results, state

    def save(self, path):
        path.mkdir(parents=True, exist_ok=False)
        np.save(path / "weights.npy", self.weights, allow_pickle=False)
        np.save(path / "feature-columns.npy", self.additions, allow_pickle=False)
        manifest = dict(
            schema="hepta.hcsn.feature-growth-probe.v1", model_id=self.model_id,
            parent_model_id=self.parent_model_id, base_model_id=self.base.model_id,
            base_core_id=self.base.core_id, arithmetic=self.base.arithmetic,
            feature_schema_id=self.feature_schema_id, feature_names=EXTENSION_NAMES[:self.stage],
            weight_shape=self.weights.shape, actual_parameter_count=int(self.weights.size),
            weights_file_sha256=hashlib.sha256((path / "weights.npy").read_bytes()).hexdigest(),
            construction="explicit rule columns and CPU coordinate equalities",
            optimizer_steps=0, backward_calls=0, gpu_used=False,
            metadata_origin="caller-supplied finite numerical metadata, not sensed by this probe",
        )
        (path / "manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False) + "\n")
        return manifest

