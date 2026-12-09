"""New owner of the UNMODIFIED JointGenerator's real encode/advance/sample APIs.

Every observed stage is executed and retained before optional gradient replay.
This module owns its own complete-path gate; it does not alter the frozen v2
sampler's observations or use its private state to admit a generator update.
"""

from dataclasses import dataclass
import importlib
import json
from pathlib import Path

import torch

from law_consistent_sampler import GradientRequest, GradientUnavailable, tensor_tree_digest


PROFILE = "hepta.joint-generator.common-primal-owner.research.v1"


def _state_payload(result):
    state = result[0] if isinstance(result, tuple) else result
    return state.tensors()


def _emission_payload(result):
    return {"sampled_media": result[0], "final_emission_rng": result[3]}


def complete_payload(value):
    """Serialize complete original results, including gradient-only auxiliaries."""
    if hasattr(value, "tensors"):
        return complete_payload(value.tensors())
    if isinstance(value, dict):
        return {key: complete_payload(child) for key, child in value.items()}
    if isinstance(value, (tuple, list)):
        return type(value)(complete_payload(child) for child in value)
    return value


@dataclass(frozen=True)
class Stage:
    kind: str
    binding: dict
    primal: object
    representation: object
    primal_sha256: str
    primal_complete_sha256: str
    representation_complete_sha256: str | None
    rejection: dict | None

    def payload(self, result):
        return _emission_payload(result) if self.kind == "emit" else _state_payload(result)

    def for_training(self):
        if self.representation is None or self.rejection is not None:
            raise GradientUnavailable("A complete generator stage has no admitted gradient representation")
        if any(tensor_tree_digest(self.payload(value)) != self.primal_sha256
               for value in (self.primal, self.representation)):
            raise GradientUnavailable("A generator stage changed after observation")
        if (tensor_tree_digest(complete_payload(self.primal)) != self.primal_complete_sha256
                or tensor_tree_digest(complete_payload(self.representation)) != self.representation_complete_sha256):
            raise GradientUnavailable("Original generator values or gradient auxiliaries changed")
        return self.representation


class JointGeneratorOwner:
    """Linear episode owner with source, model, public-input and action bindings.

The supplied recorder must persist/read back the complete primal and binding.
An owner can only encode once, advance its current owned stage and emit once
after STOP. New primitive failures abort this owner without a retry or redraw.
"""

    def __init__(self, backend, model, public, *, request, recorder, logical_credits=190):
        if not isinstance(request, GradientRequest):
            raise ValueError("Select the gradient request explicitly")
        package = backend.core.__package__
        self.model_module = importlib.import_module(package + ".sampled_model_v3")
        self.codec = importlib.import_module(package + ".observable_codec_v3")
        budget = importlib.import_module(package + ".budget_v3")
        if type(model) is not self.model_module.SampledJointGeneratorV3:
            raise ValueError("Use the exact original sampled JointGenerator class")
        self.backend, self.model, self.request, self.recorder = backend, model, request, recorder
        self.public = {name: value.detach().clone() for name, value in public.items()}
        self.public_sha = tensor_tree_digest(self.public)
        self.model_sha = self.model_identity()
        self.budget = budget.ServiceBudget(logical_credits)
        self._budget_sha = tensor_tree_digest(self.budget.receipt())
        self._stages, self._bindings, self._current = [], [], None
        self.aborted = self.closed = self.delivered = False
        self.media_receipt = None
        self._media_receipt_sha = None
        sites = json.loads(Path(__file__).with_name("GRADIENT_NUMERICAL_SITES.json").read_text())
        self.sites = {(row["file"], row["function"], row["exception_type"]): set(row["messages"]) for row in sites}

    @property
    def stages(self):
        return tuple(self._stages)

    def model_identity(self):
        model = self.model
        return tensor_tree_digest({
            "parameters": model.state_dict(), "all_buffers": dict(model.named_buffers()),
            "config": model.config,
            "width": model.width, "structure": repr(model),
            "public_controller": {name: getattr(model, name) for name in
                                  ("observation", "token_limit", "feature_width", "ordered_width", "public_width")},
            "core": {name: getattr(model.core, name) for name in
                     ("width", "depth", "mode", "boundary_mode", "sampled_profile")},
            "modules": {name: (type(module).__module__, type(module).__qualname__, module.training)
                        for name, module in model.named_modules()},
            "requires_grad": {name: value.requires_grad for name, value in model.named_parameters()}})

    def _frozen(self):
        self.backend.verify()
        if (self.model_identity() != self.model_sha
                or tensor_tree_digest(self.public) != self.public_sha
                or tensor_tree_digest(self.budget.receipt()) != self._budget_sha):
            raise GradientUnavailable("Model, configuration, owned public input, or budget changed within the episode")
        for stage, original in zip(self._stages, self._bindings, strict=True):
            if (tensor_tree_digest(stage.binding) != original
                    or tensor_tree_digest(complete_payload(stage.primal)) != stage.primal_complete_sha256):
                raise GradientUnavailable("An owned action binding or observed stage changed")
        if (self.media_receipt is None) != (self._media_receipt_sha is None):
            raise GradientUnavailable("The observed media receipt changed")
        if self.media_receipt is not None:
            if tensor_tree_digest(self.media_receipt) != self._media_receipt_sha:
                raise GradientUnavailable("The observed media receipt changed")
            observed, hashes = self.codec.read_observation(self.media_receipt["directory"])
            if (hashes != self.media_receipt["files"] or tensor_tree_digest(
                    {name: torch.from_numpy(value) for name, value in observed.items()}) != self.media_receipt["observed_sha256"]):
                raise GradientUnavailable("The delivered media bytes changed before the gate")

    def _charge(self, action):
        self._frozen()
        self.budget = self.budget.charge(action)
        self._budget_sha = tensor_tree_digest(self.budget.receipt())

    def _recognized(self, error):
        trace = error.__traceback__
        while trace.tb_next is not None:
            trace = trace.tb_next
        file = Path(trace.tb_frame.f_code.co_filename).resolve()
        key = (file.name, trace.tb_frame.f_code.co_name, type(error).__name__)
        if file.parent != self.backend.package_path or str(error) not in self.sites.get(key, ()):
            return None
        return {"reason": "gradient_numeric_domain", "site": key, "message": str(error)}

    def _dispatch(self, kind, details, function, payload, destination=None):
        if self.closed or self.aborted or self.delivered:
            raise ValueError("The generator episode is not open")
        try:
            self._frozen()
            binding = {"profile": PROFILE, "ordinal": len(self._stages), "operation": kind,
                       "model_sha256": self.model_sha, "public_sha256": self.public_sha,
                       "previous_binding": self._bindings[-1] if self._bindings else None,
                       "logical_program_budget": self.budget.receipt(), **details}
            with torch.no_grad():
                primal = function()
            self._frozen()
            identity = tensor_tree_digest(payload(primal))
            complete_identity = tensor_tree_digest(complete_payload(primal))
            binding_sha = tensor_tree_digest(binding)
            self.recorder(kind, len(self._stages), primal, json.loads(json.dumps(binding)), identity)
            if tensor_tree_digest(complete_payload(primal)) != complete_identity:
                raise RuntimeError("The recorder changed a generated primal")
            if destination is not None:
                observed = self.codec.quantize_sample({name: value[0].detach().numpy() for name, value in primal[0].items()})
                recovered, hashes = self.codec.write_observation(observed, destination)
                self.media_receipt = {"files": hashes, "directory": str(destination),
                                      "observed_sha256": tensor_tree_digest({name: torch.from_numpy(value) for name, value in recovered.items()})}
                self._media_receipt_sha = tensor_tree_digest(self.media_receipt)
            represented, rejection = None, None
            if self.request is GradientRequest.REQUIRE:
                try:
                    with torch.enable_grad():
                        represented = function()
                except Exception as error:
                    rejection = self._recognized(error)
                    if rejection is None:
                        raise
                if represented is not None and tensor_tree_digest(payload(represented)) != identity:
                    rejection = {"reason": "primal_bit_mismatch", "site": kind,
                                 "message": "Full generator representation changed observed values or emission RNG"}
                    represented = None
            self._frozen()
            represented_identity = None if represented is None else tensor_tree_digest(complete_payload(represented))
            stage = Stage(kind, binding, primal, represented, identity, complete_identity,
                          represented_identity, rejection)
            self._stages.append(stage)
            self._bindings.append(binding_sha)
            return stage
        except Exception:
            self.aborted = True
            raise

    def encode(self):
        if self._current is not None or self._stages:
            raise ValueError("A new owner encodes exactly once")
        self._charge("encode")
        self._current = self._dispatch("encode", {}, lambda: self.model.encode(self.public), _state_payload)
        return self._current

    def _state(self, stage):
        if stage is not self._current:
            raise ValueError("Advance only this owner's current state; old episodes and replay branches are distinct owners")
        result = stage.for_training() if stage.rejection is None and stage.representation is not None else stage.primal
        return result[0] if isinstance(result, tuple) else result

    def advance(self, stage, action, *, innovations=None, feedback=None):
        state = self._state(stage)
        before = tensor_tree_digest(state.tensors())
        # Own all supplied data before either forward; no external RNG is accepted.
        owned = None if innovations is None else [{key: value.detach().clone() for key, value in row.items()} for row in innovations]
        arrived = None if feedback is None else feedback.detach().clone()
        noise_sha = tensor_tree_digest((owned, arrived))
        self._charge(action)

        def invoke():
            result = self.model.advance(state, action, self.public, feedback_override=arrived, innovations=owned)
            if (tensor_tree_digest(state.tensors()) != before
                    or tensor_tree_digest((owned, arrived)) != noise_sha):
                raise RuntimeError("A generator action changed its input state or owned innovations")
            return result

        self._current = self._dispatch("advance", {"action": action, "input_state_sha256": before,
                                                     "innovation_feedback_sha256": noise_sha}, invoke, _state_payload)
        return self._current

    def emit(self, stage, *, seed, directory):
        state = self._state(stage)
        if not state.stopped or type(seed) is not int or not 0 <= seed < 2**63:
            raise ValueError("STOP and an explicit int63 emission seed are required")
        before = tensor_tree_digest(state.tensors())
        self._charge("delivery")

        def invoke():
            rng = torch.Generator(device="cpu").manual_seed(seed)
            result = self.model.sample(state, rng, deterministic=False)
            if tensor_tree_digest(state.tensors()) != before:
                raise RuntimeError("Emission changed the original stopped state")
            return (*result, rng.get_state().clone())

        result = self._dispatch("emit", {"emission_seed": seed, "input_state_sha256": before},
                                invoke, _emission_payload, Path(directory))
        self.delivered = True
        return result

    def checked_gradients(self, loss, parameter_names):
        if self.closed or self.aborted or not self.delivered or self.request is not GradientRequest.REQUIRE:
            raise GradientUnavailable("An entire delivered, gradient-requested episode is required")
        self.closed = True
        self._frozen()
        for stage in self._stages:
            stage.for_training()
        if not torch.is_tensor(loss) or loss.ndim != 0 or not bool(torch.isfinite(loss)):
            raise GradientUnavailable("The complete training objective must be a finite scalar")
        named = dict(self.model.named_parameters())
        names = tuple(parameter_names)
        if not names or len(set(names)) != len(names) or any(name not in named for name in names):
            raise ValueError("Declare a unique trainable parameter mask from this exact model")
        parameters = tuple(named[name] for name in names)
        if any(value.grad is not None or not value.requires_grad for value in parameters):
            raise ValueError("Declared parameters must require gradients and have cleared .grad")
        with torch.enable_grad():
            values = torch.autograd.grad(loss, parameters, allow_unused=False)
        if any(not bool(torch.isfinite(value).all()) for value in values):
            raise GradientUnavailable("A complete generator gradient is nonfinite")
        return dict(zip(names, values, strict=True))
