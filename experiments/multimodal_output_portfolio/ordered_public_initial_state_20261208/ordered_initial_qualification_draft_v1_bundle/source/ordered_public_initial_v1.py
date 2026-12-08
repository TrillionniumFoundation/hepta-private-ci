"""A new initial-state profile with an ordered public-input content path.

This wrapper imports a frozen-profile sampled generator as a component. Its
episodes and checkpoints have a separate schema. It does not establish a
sufficient statistic for arbitrary inputs or a scalable attention architecture.
"""

from dataclasses import dataclass

import torch
from torch import nn


PROFILE = "hepta.joint-generation.ordered-public-initial-state.v1"
STATE_FIELDS = {"schema", "base_state", "initial_conditioning_profile"}
INITIAL_CONDITIONING = "public-positioned-onehot-and-dense-media-residual-v1"
RESIDUAL_SCALE = 0.25
EXPECTED_BASE_PROFILE = "hepta.joint-generation.sampled-control-state.log-complement.v4"


@dataclass(frozen=True)
class OrderedInitialState:
    """The original inner payload is a conditional-kernel implementation detail."""

    base_state: object
    schema: str = PROFILE
    initial_conditioning_profile: str = INITIAL_CONDITIONING

    def tensors(self):
        return {"schema": self.schema, "base_state": self.base_state.tensors(),
                "initial_conditioning_profile": self.initial_conditioning_profile}


class OrderedPublicInitialGenerator(nn.Module):
    """Read every public position directly when constructing the content state.

    The adapter has exactly zero weights and bias initially. Its construction
    preserves the global Torch RNG; an explicit caller may later set or train
    its parameters. Zero adapter weights reproduce the inner initial values
    mathematically; signed-zero bits and native equality are checked separately.
    All original dense media, masks, token positions and length enter the
    adapter. No target, source identifier, utility or private member is input.
    """

    def __init__(self, base):
        super().__init__()
        if base.config.get("execution_profile") != EXPECTED_BASE_PROFILE:
            raise ValueError("An explicitly imported sampled log-complement generator is required")
        if base.config.get("numerical_precision") != "cpu_float64":
            raise ValueError("This finite qualification profile requires CPU float64")
        parameters = list(base.parameters())
        if not parameters or any(p.device.type != "cpu" or p.dtype != torch.float64 for p in parameters):
            raise ValueError("Mixed devices or precisions are outside this profile")
        self.base = base
        with torch.random.fork_rng(devices=[]):
            self.public_residual = nn.Linear(base.public_width, base.width,
                                            device="cpu", dtype=torch.float64)
        with torch.no_grad():
            self.public_residual.weight.zero_()
            self.public_residual.bias.zero_()
        self.config = {**base.config, "execution_profile": PROFILE,
            "conditional_kernel_profile": EXPECTED_BASE_PROFILE,
            "initial_conditioning_profile": INITIAL_CONDITIONING,
            "initial_residual_scale": RESIDUAL_SCALE,
            "public_feature_width": base.public_width,
            "adapter_initialization": "all_zero_global_rng_preserved"}

    @property
    def actor(self):
        return self.base.actor

    @property
    def critic(self):
        return self.base.critic

    @property
    def delivery_critic(self):
        return self.base.delivery_critic

    @property
    def core(self):
        return self.base.core

    @property
    def width(self):
        return self.base.width

    def public_features(self, public):
        self.base._validate_public(public)
        features = self.base._public_features(public)
        if features.shape != (len(public["image"]), self.base.public_width):
            raise ValueError("Complete ordered public feature width changed")
        if not bool(torch.isfinite(features).all()):
            raise ValueError("Public feature construction produced a nonfinite value")
        return features

    def initial_context(self, base_state):
        public = self.public_features(base_state.public_input)
        residual = self.public_residual(public).tanh()
        return base_state.context + RESIDUAL_SCALE * residual

    def encode(self, public):
        original = self.base.encode(public)
        context = self.initial_context(original)
        payload = original.tensors()
        payload.update(context=context, shared=context,
            slots=self.base.initial_slots(context).tanh().reshape(len(context), 4, self.width),
            core=self.base.core.initial_state(len(context), content=context))
        inner = self.base.state_from_tensors(payload)
        result = OrderedInitialState(inner)
        self.validate_state(result)
        return result

    def validate_state(self, state):
        if (type(state) is not OrderedInitialState or state.schema != PROFILE
                or state.initial_conditioning_profile != INITIAL_CONDITIONING):
            raise ValueError("Old episodes are not ordered-initial-state episodes")
        self.base.validate_state(state.base_state)

    def state_from_tensors(self, payload):
        if (type(payload) is not dict or set(payload) != STATE_FIELDS
                or payload["schema"] != PROFILE
                or payload["initial_conditioning_profile"] != INITIAL_CONDITIONING):
            raise ValueError("Wrong ordered-initial checkpoint/state schema")
        state = OrderedInitialState(self.base.state_from_tensors(payload["base_state"]))
        self.validate_state(state)
        return state

    def features(self, state, control):
        self.validate_state(state)
        return self.base.features(state.base_state, control)

    def policy(self, state, control, *, legal_mask=None):
        self.validate_state(state)
        return self.base.policy(state.base_state, control, legal_mask=legal_mask)

    def outputs(self, state):
        self.validate_state(state)
        return self.base.outputs(state.base_state)

    def sample(self, state, rng, deterministic=False):
        self.validate_state(state)
        return self.base.sample(state.base_state, rng, deterministic=deterministic)

    def advance(self, state, action, public, feedback_override=None, *,
                core_generator=None, innovations=None):
        self.validate_state(state)
        inner, aux = self.base.advance(state.base_state, action, public,
            feedback_override, core_generator=core_generator, innovations=innovations)
        result = OrderedInitialState(inner)
        self.validate_state(result)
        return result, {**aux, "ordered_initial_receipt": {
            "schema": PROFILE, "conditional_kernel_profile": EXPECTED_BASE_PROFILE,
            "initial_conditioning_profile": INITIAL_CONDITIONING,
            "new_public_adapter_evaluations_this_transition": 0,
            "initial_adapter_accepts_target_or_private_member_fields": False,
            "inherited_external_feedback_used": feedback_override is not None}}

    def conditioning_accounting(self):
        dimension, width = self.base.public_width, self.width
        return {"schema": PROFILE, "public_feature_width": dimension,
            "content_width": width, "adapter_parameters": (dimension + 1) * width,
            "adapter_dense_macs_per_initialization": dimension * width,
            "base_encode_calls_per_initialization": 1,
            "adapter_evaluations_per_initialization": 1,
            "initial_slots_evaluations_per_initialization": 2,
            "core_initial_state_evaluations_per_initialization": 2,
            "all_public_validation_and_feature_construction_is_actual_work": True,
            "action_only_information_channel_is_an_architecture_constraint": False,
            "zero_adapter_may_still_obey_old_information_bound": True,
            "arbitrary_input_sufficient_statistic_claimed": False,
            "scalable_memory_attention_claimed": False,
            "context_coordinate_absolute_bound_if_base_context_bounded_by_one": 1 + RESIDUAL_SCALE,
            "jacobian_bound_input": "complete_continuous_public_feature_vector_not_discrete_token_indices",
            "adapter_residual_jacobian_operator_upper_bound": RESIDUAL_SCALE
                * float(self.public_residual.weight.detach().norm())}
