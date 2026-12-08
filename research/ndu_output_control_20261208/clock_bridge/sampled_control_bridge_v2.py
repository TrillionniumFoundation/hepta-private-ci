"""Independent duration-control candidate around the pinned sampled Hepta model.

The existing model and frozen study are read-only dependencies. This module
defines a different research profile: duration controls the ONE shared core,
while shared/slot tensor updates are scaled to vanish with duration. It does
not create four independent generators or establish a continuous-time limit.
"""

from dataclasses import dataclass
import math

import numpy as np
import torch

from experiments.multimodal_output_portfolio.joint_hepta_20261029.budget_v3 import (
    ACTIONS, FEES, ServiceBudget, UNIT,
)
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model import (
    MODALITIES, State, tensor_digest,
)
from experiments.multimodal_output_portfolio.joint_hepta_20261029.model_v3 import ControlContext
from experiments.multimodal_output_portfolio.joint_hepta_20261029.sampled_model_v3 import (
    SampledJointGeneratorV3, SampledStateV3,
)


PROFILE = "hepta.research.shared-core-duration-scaled-tensors.v2"
REFERENCE_DT = 0.5
ADMITTED_DURATIONS = (0.125, 0.25, 0.5)


@dataclass(frozen=True)
class DurationAction:
    route: str
    internal_dt: float

    def __post_init__(self):
        if self.route not in ACTIONS:
            raise ValueError("unknown route")
        if (isinstance(self.internal_dt, bool) or not isinstance(self.internal_dt, (int, float))
                or not math.isfinite(self.internal_dt) or not 0 <= self.internal_dt <= REFERENCE_DT):
            raise ValueError("internal duration must be in [0,0.5]")
        if self.route not in ACTIONS[:5] and self.internal_dt != 0:
            raise ValueError("VERIFY and STOP do not advance the sampled core clock")


@dataclass(frozen=True)
class ControlledState:
    inner: SampledStateV3
    budget: ServiceBudget
    internal_time: float
    preference: tuple
    objective_id: str
    utility_profile_id: str
    profile: str = PROFILE

    def tensors(self):
        return {"inner": self.inner.tensors(), "budget": self.budget.receipt(),
                "internal_time": self.internal_time, "preference": self.preference,
                "objective_id": self.objective_id, "utility_profile_id": self.utility_profile_id,
                "profile": self.profile}


def duration_transition(model, state, action, duration, *, scaling, generator=None, innovations=None):
    """Execute a copied, explicitly versioned transition using native core.step.

    scaling='duration_only_probe' retains the old O(1) shared/slot writes for
    diagnosis. scaling='scaled_tensors' is the new candidate. Neither changes
    source bytes, model parameters, or the existing model.advance method.
    """
    if type(model) is not SampledJointGeneratorV3 or action not in ACTIONS[:5]:
        raise ValueError("use the exact sampled model and one content route")
    if scaling not in ("duration_only_probe", "scaled_tensors"):
        raise ValueError("unknown independently declared transition profile")
    DurationAction(action, duration)
    model.validate_state(state)
    if state.stopped:
        raise ValueError("cannot continue after STOP")
    if duration == 0 and scaling == "scaled_tensors":
        return state, {"trace": [], "kernel_log_mass": None,
                       "zero_duration_identity": True, "random_draws": 0}
    index = ACTIONS.index(action)
    condition = model.action_embedding.weight[index].expand_as(state.shared)
    signal = model.transition_input(torch.cat((state.context, state.shared, state.slots.mean(1)), -1))
    signal = signal + condition + model.feedback_projection(state.feedback)
    proposed, core, aux = model.core.step(signal, state.core, duration,
                                         generator=generator, innovations=innovations)
    proposed = proposed.tanh()
    fraction = duration / REFERENCE_DT if scaling == "scaled_tensors" else 1.0
    shared = proposed if fraction == 1.0 else state.shared + fraction * (proposed - state.shared)
    slots = []
    for index, modality in enumerate(MODALITIES):
        slot = state.slots[:, index]
        if action == modality or action == "shared":
            delta = model.adapters[modality](torch.cat((shared, slot, state.context), -1))
            slot = slot + (0.25 * fraction) * delta
        slots.append(slot)
    base = State(state.context, shared, torch.stack(slots, 1), core,
                 state.feedback, state.steps + 1)
    result = SampledStateV3(
        **base.tensors(), public_input=state.public_input, public_sha256=state.public_sha256,
        content_revision=state.content_revision + 1, verified_revision=state.verified_revision,
        verified_step=state.verified_step, feedback_external=state.feedback_external,
        core_transition_count=state.core_transition_count + 1,
    )
    model.validate_state(result)
    return result, {**aux, "candidate_profile": PROFILE,
                   "internal_dt": duration, "shared_interpolation": fraction,
                   "slot_gain": 0.25 * fraction, "zero_duration_identity": False,
                   "event_counter_increment": 1,
                   "continuous_full_state_limit_proved": False}


class SampledControlBridge:
    """Discrete action-kernel interface with immutable objective and service ledger.

    Physical cost/duration measurement and actual delivery remain the existing
    runtime's responsibility. A smaller internal_dt does NOT discount a service
    charge: the dense neural work is still executed. Zero duration is an identity
    operation for interface qualification and is excluded from planning actions.
    """

    def __init__(self, model, *, horizon, objective_id, utility_profile_id):
        if type(model) is not SampledJointGeneratorV3 or type(horizon) is not int or horizon < 0:
            raise ValueError("exact sampled model and finite nonnegative event horizon required")
        if not objective_id or not utility_profile_id:
            raise ValueError("fixed external objective and utility profile identities required")
        self.model, self.horizon = model, horizon
        self.objective_id, self.utility_profile_id = objective_id, utility_profile_id
        self.parameter_sha256 = tensor_digest(model.state_dict())

    def encode(self, public, initial_credits, preference):
        preference = tuple(float(value) for value in preference)
        if (len(preference) != 4 or any(not math.isfinite(x) or x < 0 for x in preference)
                or abs(sum(preference) - 1.0) > 1e-12):
            raise ValueError("four finite normalized preference coordinates required")
        budget = ServiceBudget(initial_credits).charge("encode")
        return ControlledState(self.model.encode(public), budget, 0.0, preference,
                               self.objective_id, self.utility_profile_id)

    def _check(self, state):
        if (state.profile != PROFILE or state.objective_id != self.objective_id
                or state.utility_profile_id != self.utility_profile_id
                or tensor_digest(self.model.state_dict()) != self.parameter_sha256):
            raise ValueError("candidate profile, fixed objective, or parameter snapshot changed")
        self.model.validate_state(state.inner)

    def legal_actions(self, state):
        self._check(state)
        context = ControlContext(remaining=state.budget.remaining * UNIT,
                                 initial=state.budget.initial * UNIT, horizon=self.horizon)
        legal = self.model.action_mask(state.inner, context, state.budget.mask())[0]
        result = []
        for index, route in enumerate(ACTIONS):
            if bool(legal[index]):
                result.extend(DurationAction(route, dt) for dt in
                              (ADMITTED_DURATIONS if route in ACTIONS[:5] else (0.0,)))
        return tuple(result)

    def advance(self, state, action, *, generator=None, innovations=None):
        self._check(state)
        if state.inner.stopped:
            raise ValueError("cannot advance a stopped state")
        if action.route in ACTIONS[:5] and action.internal_dt == 0:
            return state, {"profile": PROFILE, "identity_operation": True,
                           "dispatch_performed": False, "service_credits": 0,
                           "actual_delivery_performed": False}
        if action not in self.legal_actions(state):
            raise ValueError("action is outside the event horizon, duration grid, or service budget")
        budget = state.budget.charge(action.route)
        if action.route in ACTIONS[:5]:
            following, aux = duration_transition(
                self.model, state.inner, action.route, action.internal_dt,
                scaling="scaled_tensors", generator=generator, innovations=innovations,
            )
        else:
            following, aux = self.model.advance(state.inner, action.route,
                                                state.inner.public_input, core_generator=generator)
        result = ControlledState(following, budget, state.internal_time + action.internal_dt,
                                 state.preference, state.objective_id, state.utility_profile_id)
        return result, {"profile": PROFILE, "auxiliary": aux,
                        "service_credits": FEES[action.route],
                        "internal_dt": action.internal_dt,
                        "physical_duration_model": "not_estimated_by_internal_dt",
                        "physical_deadline_enforced": False,
                        "actual_delivery_performed": False,
                        "delivery_service_reserved": result.budget.remaining >= FEES["delivery"]}


def harmonic_value(probabilities, values, *, instant, continuation):
    """The existing positive harmonic profile, with a fixed event convention.

    This evaluates supplied conditional values; it does not learn a critic or
    assert that finite-sample reciprocal plug-ins are unbiased.
    """
    p, v = np.asarray(probabilities, dtype=float), np.asarray(values, dtype=float)
    if (p.ndim != 1 or p.shape != v.shape or not np.isfinite(p).all()
            or not np.isfinite(v).all() or np.any(p < 0) or np.any(v[p > 0] <= 0)
            or abs(float(p.sum()) - 1.0) > 1e-12
            or not math.isfinite(instant) or not 0 <= continuation <= 1):
        raise ValueError("normalized law, strictly positive support, and registered coefficients required")
    # Zero-probability values never enter a reciprocal. Beta zero still
    # validates the input law and its positive support, then returns the
    # registered instantaneous value without unnecessary reciprocal arithmetic.
    if continuation == 0:
        result = float(instant)
    else:
        active = p > 0
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            reciprocal_moment = float(np.sum(p[active] / v[active]))
        if not math.isfinite(reciprocal_moment) or reciprocal_moment <= 0:
            raise FloatingPointError("harmonic reciprocal moment outside the finite positive domain")
        result = float(instant) + float(continuation) / reciprocal_moment
    if not math.isfinite(result) or result <= 0:
        raise ValueError("recursive harmonic output must remain finite and strictly positive")
    return result
