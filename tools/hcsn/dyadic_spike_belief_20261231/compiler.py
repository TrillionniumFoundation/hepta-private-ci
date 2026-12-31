"""Compile one fixed 64-hypothesis profile; the compiler accepts no task data."""
import hashlib

import numpy as np

from ..numeric_belief_20261231.compiler import compile_bank, flat_weights
from ..numeric_belief_20261231.model import ARRAYS, Belief

ORIGINAL_PARENT = "ed3bb0b61218862191b93a6acf3ee8ca1be8c317f562a506d4e26d4d94ee9dff"
PROFILE = "hepta.dyadic-static-spike-profile.v1"


def compile_profile():
    parent, _ = compile_bank()
    if parent.identity != ORIGINAL_PARENT:
        raise ValueError("the declared original numeric parent has changed")
    prior, transition, emission, hypotheses = [], [], [], []
    for j in range(8):
        p = (17+2*j)/32
        for i in range(8):
            h = i/16
            mass = 7 if i == 0 else 1
            prior.append([mass, mass])
            transition.append([[1-h, h], [h, 1-h]])
            emission.append([[1-p, p], [p, 1-p]])
            hypotheses.append(dict(index=8*j+i, reliability_numerator_32=17+2*j,
                hazard_numerator_16=i, stored_mass_per_sign=mass,
                normalized_hypothesis_mass="1/16" if i == 0 else "1/112"))
    readout = np.zeros((2, 128), dtype="<f4")
    readout[0, ::2], readout[1, 1::2] = 1, 1
    candidate = Belief(prior, transition, emission, readout, parent=ORIGINAL_PARENT)
    specification = dict(schema=PROFILE,
        provenance="post-panel architectural response; fixed generic dyadic grid and static atom",
        motivation="separate probability-grid mismatch from the unchanged terminal-decision objective",
        construction="p=(17+2*j)/32, h=i/16, j and i in range(8), p outer and h inner",
        parent_model=ORIGINAL_PARENT, candidate_model=candidate.identity,
        adoption_parent_is_rejected_regime=False,
        prior="equal p/sign weights; stored unit 7 at h=0 and unit 1 elsewhere",
        prior_total_stored_units=224, static_prior_mass="1/2", dynamic_prior_mass="1/2",
        hypotheses=hypotheses, hypothesis_count=64,
        f32_parameter_count=sum(getattr(candidate, name).size for name in ARRAYS),
        raw_f32_sha256=hashlib.sha256(flat_weights(candidate).tobytes()).hexdigest(),
        numeric_state_shape=[64, 2], numeric_state_dtype="<f8",
        observation_clock="one supplied observation; first observation has no transition",
        terminal_clock="read current posterior; no transition and no new observation",
        weights_receive_family_seed_label_or_horizon=False,
        parameter_values_fitted_or_swept_on_task_scores=False,
        architecture_motivated_by_rejected_panel=True,
        task_examples_consumed_by_compiler=0,
        gradient_steps=0, optimizer_steps=0, examples_used_to_fit_weights=0,
        state_update_is_weight_edit=False, gpu_training=False, production_adoption=False,
        state_migration="new genesis or complete observation replay; never relabel old 12-row state",
        guarantee_scope="exact authored finite HMM mixture; likelihood coverage bound is not terminal retention")
    return candidate, specification
