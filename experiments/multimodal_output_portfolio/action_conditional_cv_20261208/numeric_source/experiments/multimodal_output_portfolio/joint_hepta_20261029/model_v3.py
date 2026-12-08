"""Versioned control observations and STOP/verification semantics for V3.

V1/V2 implementations and evidence are deliberately not edited. ``full_public``
exposes the complete finite generator state and its immutable public input;
this is a representation guarantee for this generator, not a proof that its
learned critic, physical timing model, or policy is optimal. ``ordered_core``
omits raw public observations and makes no sufficiency claim. Matched summary
heads isolate available information at equal allocated parameters/dense MACs;
the redundant lift is not extra effective capacity or a runtime saving.
"""

from dataclasses import dataclass
import math

import torch
from torch import nn
from torch.nn import functional as F

from .hepta_core import STATE_FIELDS
from .model import ACTIONS, MODALITIES, SHAPES, JointGenerator, State, tensor_digest


PROFILE = "hepta.joint-generation.control-state.v3"
OBSERVATIONS = ("full_public", "ordered_core", "summary_matched", "summary_small")
PUBLIC_FIELDS = ("image", "image_mask", "audio", "audio_mask", "video", "video_mask", "tokens")
META_WIDTH = 23  # feedback 3, resource/clock/freshness 17, mask coverage 3


@dataclass(frozen=True)
class ControlContext:
    """Runtime-owned service credits and observed physical-resource clocks.

    Credits and physical seconds have different units. Optional physical limits
    are observations, not guarantees enforced by this model. Runtime supplies
    its pre-action affordability mask separately and reserves delivery costs.
    """

    remaining: float
    initial: float
    horizon: int = 6
    elapsed_cpu_seconds: float = 0.0
    elapsed_wall_seconds: float = 0.0
    cpu_limit_seconds: float | None = None
    wall_limit_seconds: float | None = None

    def __post_init__(self):
        for name in ("remaining", "initial", "elapsed_cpu_seconds", "elapsed_wall_seconds",
                     "cpu_limit_seconds", "wall_limit_seconds"):
            value = getattr(self, name)
            if value is not None and (not math.isfinite(value) or value < 0):
                raise ValueError(f"Invalid control resource {name}")
        if self.initial <= 0 or self.remaining > self.initial + 1e-12:
            raise ValueError("Control credits require 0 <= remaining <= initial and initial > 0")
        if type(self.horizon) is not int or self.horizon < 0:
            raise ValueError("Control horizon must be a nonnegative integer")

    def remaining_steps(self, state):
        return max(0, self.horizon - state.steps)


@dataclass
class StateV3(State):
    public_input: dict | None = None
    public_sha256: str = ""
    content_revision: int = 0
    verified_revision: int = -1
    verified_step: int = -1
    feedback_external: bool = False
    schema: str = PROFILE

    @property
    def verify_fresh(self):
        return self.verified_revision == self.content_revision

    def tensors(self):
        return {**super().tensors(), "public_input": self.public_input,
                "public_sha256": self.public_sha256, "content_revision": self.content_revision,
                "verified_revision": self.verified_revision, "verified_step": self.verified_step,
                "feedback_external": self.feedback_external, "schema": self.schema}


class JointGeneratorV3(JointGenerator):
    def __init__(self, width=32, depth=1, mode="dual", boundary="direct", *,
                 observation="ordered_core", controller_width=None,
                 matched_to="full_public", token_limit=16):
        if observation not in OBSERVATIONS or matched_to not in ("ordered_core", "full_public"):
            raise ValueError("Unsupported V3 observation/matching profile")
        if type(token_limit) is not int or not 1 <= token_limit <= 128:
            raise ValueError("The public token limit must be in [1,128]")
        hidden = width if controller_width is None else controller_width
        if type(hidden) is not int or hidden < 1:
            raise ValueError("Controller width must be a positive integer")
        super().__init__(width, depth, mode, boundary)
        self.observation, self.token_limit = observation, token_limit
        self.config.update(observation=observation, controller_width=hidden,
                           matched_to=matched_to, token_limit=token_limit)
        self.ordered_width = (6 + len(STATE_FIELDS) * depth) * width
        self.public_width = 2 * sum(math.prod(v) for v in SHAPES.values()) + 128 * token_limit + 1
        target = matched_to if observation == "summary_matched" else observation
        latent_width = self.ordered_width + (self.public_width if target == "full_public" else 0)
        self.feature_width = 2 * width + 5 if observation == "summary_small" else latent_width + META_WIDTH
        if observation != "summary_small" or hidden != width:
            self.actor = nn.Sequential(nn.Linear(self.feature_width, hidden), nn.Tanh(),
                                       nn.Linear(hidden, len(ACTIONS)))
            self.critic = nn.Sequential(nn.Linear(self.feature_width, hidden), nn.Tanh(), nn.Linear(hidden, 1))
            self.delivery_critic = nn.Sequential(nn.Linear(self.feature_width, hidden), nn.Tanh(), nn.Linear(hidden, 1))
        # Balanced repeats preserve feature RMS, not the number of independent
        # coordinates. Every allocated connection participates in the same MACs.
        indices = torch.arange(latent_width) % (2 * width)
        counts = torch.bincount(indices, minlength=2 * width)
        scales = (latent_width / (2 * width * counts[indices])).sqrt()
        self.register_buffer("_lift_indices", indices, persistent=False)
        self.register_buffer("_lift_scales", scales, persistent=False)

    def _validate_public(self, public):
        if not isinstance(public, dict) or set(public) != set(PUBLIC_FIELDS):
            raise ValueError("V3 public schema differs; labels are not input features")
        anchor = next(self.parameters())
        image = public["image"]
        batch = image.shape[0] if torch.is_tensor(image) and image.ndim == 4 else 0
        if batch < 1:
            raise ValueError("Public media require a nonempty batch")
        for name, shape in SHAPES.items():
            for key in (name, name + "_mask"):
                value = public[key]
                if (not torch.is_tensor(value) or value.shape != (batch, *shape)
                        or value.dtype != anchor.dtype or value.device != anchor.device
                        or not bool(torch.isfinite(value).all())):
                    raise ValueError(f"Invalid public tensor {key}")
            if bool(((public[name + "_mask"] < 0) | (public[name + "_mask"] > 1)).any()):
                raise ValueError("Availability masks must be in [0,1]")
        tokens = public["tokens"]
        if (not torch.is_tensor(tokens) or tokens.ndim != 2 or tokens.shape[0] != batch
                or not 1 <= tokens.shape[1] <= self.token_limit or tokens.dtype != torch.long
                or tokens.device != anchor.device or bool(((tokens < 0) | (tokens >= 128)).any())):
            raise ValueError("Invalid public token sequence; no truncation is permitted")

    def encode(self, public):
        self._validate_public(public)
        snapshot = {key: value.detach().clone() for key, value in public.items()}
        base = super().encode(snapshot)
        return StateV3(**base.tensors(), public_input=snapshot, public_sha256=tensor_digest(snapshot))

    def validate_state(self, state):
        if not isinstance(state, StateV3) or state.schema != PROFILE:
            raise ValueError("V3 requires its own complete state schema")
        if (type(state.steps) is not int or state.steps < 0 or type(state.stopped) is not bool
                or type(state.content_revision) is not int or not 0 <= state.content_revision <= state.steps
                or type(state.verified_revision) is not int or not -1 <= state.verified_revision <= state.content_revision
                or type(state.verified_step) is not int or not -1 <= state.verified_step <= state.steps
                or (state.verified_step == -1) != (state.verified_revision == -1)
                or type(state.feedback_external) is not bool):
            raise ValueError("Invalid V3 state clocks/freshness")
        self._validate_public(state.public_input)
        if tensor_digest(state.public_input) != state.public_sha256:
            raise ValueError("V3 immutable public snapshot changed")
        batch = len(state.public_input["image"])
        shapes = ((state.context, (batch, self.width)), (state.shared, (batch, self.width)),
                  (state.slots, (batch, len(MODALITIES), self.width)), (state.feedback, (batch, 3)))
        if len(state.core) != self.config["depth"] or any(set(s) != set(STATE_FIELDS) for s in state.core):
            raise ValueError("Incomplete V3 core state")
        values = list(shapes) + [(s[key], (batch, self.width)) for s in state.core for key in STATE_FIELDS]
        anchor = next(self.parameters())
        if any(not torch.is_tensor(v) or v.shape != shape or v.device != anchor.device
               or v.dtype != anchor.dtype or not bool(torch.isfinite(v).all()) for v, shape in values):
            raise ValueError("Invalid V3 persistent tensor")

    def state_from_tensors(self, payload):
        state = StateV3(**payload)
        self.validate_state(state)
        return state

    def _public_features(self, public):
        media = [public[key].flatten(1) for key in PUBLIC_FIELDS[:-1]]
        tokens = public["tokens"]
        categorical = F.one_hot(tokens, 128).to(media[0].dtype)
        categorical = F.pad(categorical, (0, 0, 0, self.token_limit - tokens.shape[1])).flatten(1)
        length = media[0].new_full((len(tokens), 1), tokens.shape[1])
        return torch.cat((*media, categorical, length), -1)

    def features(self, state, control):
        self.validate_state(state)
        if not isinstance(control, ControlContext):
            raise ValueError("V3 features require a versioned ControlContext")
        if self.observation == "summary_small":
            return super().features(state, control.remaining / control.initial)
        coverage = torch.stack([state.public_input[m + "_mask"].flatten(1).mean(1)
                                for m in SHAPES], -1)
        clocks = [control.remaining, control.initial, control.remaining / control.initial,
                  state.steps, control.horizon, control.remaining_steps(state),
                  control.elapsed_cpu_seconds, control.elapsed_wall_seconds,
                  -1 if control.cpu_limit_seconds is None else control.cpu_limit_seconds,
                  -1 if control.wall_limit_seconds is None else control.wall_limit_seconds,
                  state.content_revision, state.verified_revision, state.verified_step,
                  -1 if state.verified_step < 0 else state.steps - state.verified_step,
                  float(state.verify_fresh), float(state.stopped), float(state.feedback_external)]
        extra = state.shared.new_tensor([clocks]).expand(len(state.shared), -1)
        if not bool(torch.isfinite(extra).all()):
            raise ValueError("Control clocks exceed model numeric range")
        metadata = torch.cat((state.feedback, extra, coverage), -1)
        if self.observation == "summary_matched":
            summary = torch.cat((state.shared, state.slots.mean(1)), -1)
            latent = summary[:, self._lift_indices] * self._lift_scales
        else:
            latent = torch.cat((state.context, state.shared, state.slots.flatten(1),
                                *(s[k] for s in state.core for k in STATE_FIELDS)), -1)
            if self.observation == "full_public":
                latent = torch.cat((latent, self._public_features(state.public_input)), -1)
        return torch.cat((latent, metadata), -1)

    def action_mask(self, state, control, legal_mask=None):
        if state.stopped:
            raise ValueError("Cannot choose an action after STOP")
        legal = torch.ones((len(state.shared), len(ACTIONS)), dtype=torch.bool, device=state.shared.device)
        if state.verify_fresh:
            legal[:, ACTIONS.index("verify")] = False
        if state.steps >= control.horizon:
            legal[:, :-1] = False
        if legal_mask is not None:
            supplied = torch.as_tensor(legal_mask, device=legal.device)
            if supplied.dtype != torch.bool or supplied.shape not in ((len(ACTIONS),), legal.shape):
                raise ValueError("Affordability mask must be Boolean [7] or [batch,7]")
            legal &= supplied
        if not bool(legal.any(-1).all()):
            raise ValueError("No feasible action; runtime must reserve a legal delivery path")
        return legal

    def policy(self, state, control, *, legal_mask=None):
        features = self.features(state, control)
        legal = self.action_mask(state, control, legal_mask)
        logits = self.actor(features).masked_fill(~legal, -torch.inf)
        return logits.log_softmax(-1), self.critic(features.detach())[:, 0]

    def advance(self, state, action, public, feedback_override=None):
        self.validate_state(state)
        if tensor_digest(public) != state.public_sha256:
            raise ValueError("Public input changed during a V3 episode")
        if action == "verify" and state.verify_fresh:
            raise ValueError("Fresh verification is already cached; repeated dispatch is forbidden")
        base, aux = super().advance(state, action, state.public_input, feedback_override)
        content = action in ACTIONS[:5]
        verified = action == "verify"
        result = StateV3(**base.tensors(), public_input=state.public_input, public_sha256=state.public_sha256,
                         content_revision=state.content_revision + int(content),
                         verified_revision=state.content_revision if verified else state.verified_revision,
                         verified_step=base.steps if verified else state.verified_step,
                         feedback_external=feedback_override is not None if verified else state.feedback_external)
        return result, {**aux, "v3_receipt": {"schema": PROFILE, "action": action,
                        "content_revision": result.content_revision, "verification_computed": verified,
                        "verification_fresh": result.verify_fresh, "cache_hit": False}}

    def controller_accounting(self):
        heads = (self.actor, self.critic, self.delivery_critic)
        return {"observation": self.observation, "feature_width": self.feature_width,
                "controller_parameters": sum(p.numel() for head in heads for p in head.parameters()),
                "dense_macs_per_three_heads": sum(layer.in_features * layer.out_features
                    for head in heads for layer in head if isinstance(layer, nn.Linear)),
                "summary_independent_latent_coordinates": 2 * self.width,
                "matched_lift_is_redundant": self.observation == "summary_matched",
                "timing_includes_validation_and_feature_construction": True}
