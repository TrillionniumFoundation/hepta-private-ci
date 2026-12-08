# Explicit independent action-CV/logmass owner; inherited source remains byte exact.
"""Four-output generator with an explicitly different sampled-core state law.

Dense encoders, decoders and policy heads retain the old parameter architecture.
Only an explicit weight import is supported; old mean-profile episodes are not
sampled-profile checkpoints. This remains the small restoration research task.
"""

from dataclasses import dataclass

import torch

from .model import ACTIONS, MODALITIES, JointGenerator, State, tensor_digest
from .model_v3 import JointGeneratorV3, PROFILE as MEAN_STATE_PROFILE, StateV3
from .sampled_action_cv_core_v1 import PROFILE as CORE_PROFILE, ActionCvHeptaCoreV1


PROFILE = "hepta.joint-generation.action-cv-logmass-state.v1"


@dataclass
class ActionCvStateV1(StateV3):
    schema: str = PROFILE
    core_profile: str = CORE_PROFILE
    core_transition_count: int = 0

    def tensors(self):
        return {
            **super().tensors(),
            "core_profile": self.core_profile,
            "core_transition_count": self.core_transition_count,
        }


class ActionCvJointGeneratorV1(JointGeneratorV3):
    def __init__(
        self,
        width=32,
        depth=1,
        mode="dual",
        boundary="direct",
        *,
        observation="ordered_core",
        controller_width=None,
        matched_to="full_public",
        token_limit=16,
    ):
        super().__init__(
            width,
            depth,
            mode,
            boundary,
            observation=observation,
            controller_width=controller_width,
            matched_to=matched_to,
            token_limit=token_limit,
        )
        old_parameters = self.core.state_dict()
        # Preserve the parent constructor's weight initialization and external
        # RNG state; the temporary sampled-core initializer is overwritten.
        with torch.random.fork_rng(devices=[]):
            replacement = ActionCvHeptaCoreV1(width, depth, mode, boundary)
        replacement.load_state_dict(old_parameters, strict=True)
        self.core = replacement
        self.double()
        self.config.update(
            execution_profile=PROFILE,
            core_profile=CORE_PROFILE,
            numerical_precision="cpu_float64",
            core_random_stream="runtime_owned",
        )

    def encode(self, public):
        base = super().encode(public)
        return ActionCvStateV1(**{**base.tensors(), "schema": PROFILE})

    def validate_state(self, state):
        if (
            type(state) is not ActionCvStateV1
            or state.schema != PROFILE
            or state.core_profile != CORE_PROFILE
            or type(state.core_transition_count) is not int
            or state.core_transition_count != state.content_revision
        ):
            raise ValueError(
                "Sampled generation requires its own state profile and transition count"
            )
        # Reuse structural/public/freshness checks on a temporary validation
        # view. No old-profile runtime or checkpoint is accepted as input.
        fields = {
            k: v
            for k, v in state.tensors().items()
            if k not in ("core_profile", "core_transition_count")
        }
        super().validate_state(StateV3(**{**fields, "schema": MEAN_STATE_PROFILE}))
        if any(
            not bool(((row["event"] == 0) | (row["event"] == 1)).all())
            for row in state.core
        ):
            raise ValueError("Fractional mean events are not realized sampled events")

    def state_from_tensors(self, payload):
        state = ActionCvStateV1(**payload)
        self.validate_state(state)
        return state

    def advance(
        self,
        state,
        action,
        public,
        feedback_override=None,
        *,
        core_generator=None,
        innovations=None,
    ):
        self.validate_state(state)
        if state.stopped or action not in ACTIONS:
            raise ValueError("Cannot continue after STOP or execute an unknown action")
        if tensor_digest(public) != state.public_sha256:
            raise ValueError("Immutable sampled-profile public input changed")
        if action == "verify" and state.verify_fresh:
            raise ValueError(
                "Fresh verification is cached; repeated dispatch is forbidden"
            )
        generated, verified = action in ACTIONS[:5], action == "verify"
        if not generated:
            if innovations is not None:
                raise ValueError(
                    "STOP/verification cannot conceal sampled-core innovations"
                )
            base, aux = JointGenerator.advance(
                self, state, action, state.public_input, feedback_override
            )
            aux.update(
                kernel_log_mass=state.shared.new_zeros(
                    len(state.shared), self.config["depth"]
                )
                if torch.is_grad_enabled()
                else None,
                trace=[],
            )
        else:
            if feedback_override is not None:
                raise ValueError(
                    "External feedback must arrive through a declared verification action"
                )
            index = ACTIONS.index(action)
            condition = self.action_embedding.weight[index].expand_as(state.shared)
            signal = self.transition_input(
                torch.cat((state.context, state.shared, state.slots.mean(1)), -1)
            )
            signal = signal + condition + self.feedback_projection(state.feedback)
            shared, core, aux = self.core.step(
                signal,
                state.core,
                0.5,
                generator=core_generator,
                innovations=innovations,
            )
            shared = shared.tanh()
            slots = []
            for i, modality in enumerate(MODALITIES):
                slot = state.slots[:, i]
                if action == modality or action == "shared":
                    delta = self.adapters[modality](
                        torch.cat((shared, slot, state.context), -1)
                    )
                    slot = slot + 0.25 * delta
                slots.append(slot)
            base = State(
                state.context,
                shared,
                torch.stack(slots, 1),
                core,
                state.feedback,
                state.steps + 1,
            )
        result = ActionCvStateV1(
            **base.tensors(),
            public_input=state.public_input,
            public_sha256=state.public_sha256,
            content_revision=state.content_revision + int(generated),
            verified_revision=state.content_revision
            if verified
            else state.verified_revision,
            verified_step=base.steps if verified else state.verified_step,
            feedback_external=feedback_override is not None
            if verified
            else state.feedback_external,
            core_transition_count=state.core_transition_count + int(generated),
        )
        self.validate_state(result)
        innovation_sha = tensor_digest(
            [
                {key: record[key] for key in ("gaussian", "uniform")}
                for record in aux["trace"]
            ]
        )
        return result, {
            **aux,
            "sampled_receipt": {
                "schema": PROFILE,
                "action": action,
                "core_profile": CORE_PROFILE,
                "core_transition_count": result.core_transition_count,
                "content_revision": result.content_revision,
                "verification_computed": verified,
                "verification_fresh": result.verify_fresh,
                "cache_hit": False,
                "sampled_core_executed": generated,
                "innovation_sha256": innovation_sha,
                "complete_core_trace_sha256": tensor_digest(aux["trace"]),
                "kernel_log_mass_sha256": tensor_digest(aux["kernel_log_mass"]),
                "kernel_training_objective_scope": "smooth continuation only; no physical/codec gradient claim",
            },
        }
