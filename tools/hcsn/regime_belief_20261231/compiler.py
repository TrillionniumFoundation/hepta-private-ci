"""One fixed semantic profile; no fitted values and no hidden-state labels."""
import hashlib
from numbers import Real

import numpy as np

from ..numeric_belief_20261231.compiler import compile_bank
from ..numeric_belief_20261231.model import ARRAYS as BASE_ARRAYS
from .model import ARRAYS, RegimeBelief

DEFAULT_RESET = 1/128


def flat_weights(model):
    arrays = model.arrays()
    return np.concatenate([arrays[name].ravel() for name in ARRAYS]).astype("<f4")


def compile_profile():
    bank, bank_specification = compile_bank()
    arguments = [getattr(bank, name) for name in BASE_ARRAYS]
    redraw = np.ones(len(bank.prior), dtype="<f4")
    control = RegimeBelief(*arguments, redraw, np.array([0.], dtype="<f4"),
                          parent=bank.identity)
    candidate = RegimeBelief(*arguments, redraw, np.array([DEFAULT_RESET], dtype="<f4"),
                            parent=bank.identity)
    delta = flat_weights(candidate).astype(np.float64)-flat_weights(control).astype(np.float64)
    specification = dict(schema="hepta.regime-belief-authored-profile.v1",
        origin="authored uniform hypothesis-redraw kernel",
        mechanism="redraw hypothesis, preserve latent sign, transition sign, emit",
        first_observation="no hypothesis or latent-sign transition",
        redraw_prior="12 stored unit weights, normalized by inference",
        reset_clock="one supplied observation, not one physical second",
        redraw_probability=DEFAULT_RESET, expected_redraw_interval_observations=128,
        choice_basis="one fixed power-of-two 128-observation timescale, not score selection",
        original_bank=bank_specification, original_bank_identity=bank.identity,
        original_168_f32_words_unchanged=True,
        control_model_id=control.identity, candidate_model_id=candidate.identity,
        f32_parameter_count=flat_weights(candidate).size,
        raw_f32_sha256=hashlib.sha256(flat_weights(candidate).tobytes()).hexdigest(),
        same_schema_control_delta=dict(comparison_control=control.identity,
            changed_f32_indices=np.flatnonzero(delta).tolist(),
            actual_stored_l2_norm=float(np.linalg.norm(delta)),
            comparison_is_adoption_parent=False),
        candidate_adoption_parent=bank.identity, added_f32_words=13,
        gradient_steps=0, optimizer_steps=0, examples_used_to_fit_weights=0,
        state_update_is_weight_edit=False, production_adoption=False)
    return control, candidate, specification


def edit_reset(model, requested_reset):
    if (isinstance(requested_reset, bool) or not isinstance(requested_reset, Real)
            or not np.isfinite(requested_reset) or not 0 <= requested_reset < 1):
        raise ValueError("finite real reset in [0,1) required")
    stored_reset = np.float32(requested_reset)
    if (stored_reset >= 1 or (requested_reset > 0 and stored_reset == 0)):
        raise ValueError("reset domain lost on F32 storage")
    arrays = model.arrays()
    arrays["reset"] = np.array([stored_reset], dtype="<f4")
    candidate = RegimeBelief(*(arrays[name] for name in ARRAYS), parent=model.identity)
    before, after = flat_weights(model), flat_weights(candidate)
    delta = after.astype(np.float64)-before.astype(np.float64)
    return candidate, dict(parent=model.identity, candidate=candidate.identity,
        changed_f32_indices=np.flatnonzero(before != after).tolist(),
        requested_reset=float(requested_reset), stored_reset=float(stored_reset),
        actual_stored_l2_norm=float(np.linalg.norm(delta)),
        state_migration="genesis or complete observation replay; owner epoch remains external")
