"""One observed forward law with an explicitly qualified gradient representation.

The frozen forward-only Hepta sampler defines the observed outcome. The v5
gradient representation is attempted afterwards on the SAME innovations.
Its numerical rejection cannot erase, replace, or resample that outcome.
This adapter does not make either primitive total or supply missing gradients.
"""

from dataclasses import dataclass
from enum import Enum
import hashlib
from pathlib import Path

import torch


PROFILE = "hepta.common-primal.explicit-gradient.research.v2"


class GradientRequest(Enum):
    OMIT = "not_requested"
    REQUIRE = "required"


class GradientUnavailable(RuntimeError):
    """An update is forbidden; its already recorded primal remains valid."""


@dataclass(frozen=True)
class Rejection:
    reason: str
    origin: str
    exception_type: str
    message: str


@dataclass(frozen=True)
class Observation:
    kind: str
    primal: object
    differentiable: object
    request: GradientRequest
    rejection: Rejection | None
    primal_sha256: str

    def for_training(self):
        if self.request is not GradientRequest.REQUIRE or self.rejection is not None:
            reason = self.rejection.message if self.rejection else "Gradient was not requested"
            raise GradientUnavailable(reason)
        payload = _sample_payload if self.kind == "scalar_interval" else _core_payload
        if (tensor_tree_digest(payload(self.primal)) != self.primal_sha256
                or tensor_tree_digest(payload(self.differentiable)) != self.primal_sha256):
            raise GradientUnavailable("An observed or represented primal changed after sampling")
        return self.differentiable


def tensor_tree_digest(value):
    """Bit-preserving identity, including dtype, shape, order, and signed zero."""
    digest = hashlib.sha256()

    def add(item):
        if torch.is_tensor(item):
            array = item.detach().cpu().contiguous().numpy()
            digest.update(b"tensor\0" + str((str(item.dtype), item.shape)).encode() + b"\0")
            digest.update(array.tobytes())
        elif isinstance(item, dict):
            digest.update(b"dict\0")
            for key in sorted(item):
                digest.update(repr(key).encode() + b"\0")
                add(item[key])
        elif isinstance(item, (list, tuple)):
            digest.update(type(item).__name__.encode() + str(len(item)).encode() + b"\0")
            for child in item:
                add(child)
        else:
            digest.update(type(item).__name__.encode() + b":" + repr(item).encode() + b"\0")

    add(value)
    return digest.hexdigest()


def _sample_payload(sample):
    endpoint = getattr(sample, "unreset_endpoint_audit_only", None)
    if endpoint is None:
        endpoint = sample.unreset_endpoint
    return {"voltage": sample.voltage, "hit": sample.hit, "endpoint": endpoint,
            "conditional_bridge_probability": sample.conditional_bridge_probability}


def _core_payload(result):
    value, state, auxiliary = result
    # Training-only scores and diagnostic first-passage arithmetic are not the
    # generated state. The deployed trace remains in the separately recorded primal.
    return {"value": value, "state": state,
            "innovations": [{key: row[key] for key in ("gaussian", "uniform")}
                            for row in auxiliary["trace"]]}


def _core_identity(core):
    return tensor_tree_digest({"parameters_and_buffers": core.state_dict(),
                               "configuration": {name: getattr(core, name) for name in
                                                 ("width", "depth", "mode", "boundary_mode", "sampled_profile")},
                               "training_modes": {name: module.training for name, module in core.named_modules()},
                               "requires_grad": {name: parameter.requires_grad for name, parameter in core.named_parameters()}})


def _input_identity(values):
    return tensor_tree_digest({"values": values, "requires_grad": [value.requires_grad for value in values]})


# Exact source+function+message allowlist. Input/shape/identity errors and all
# unknown exceptions are measurement/program errors and propagate unchanged.
_SITES = {
    ("sampled_hepta_torch_logmass_v5.py", "_finite", "FloatingPointError"): {
        "Saturated first-passage arithmetic", "Nonfinite first-passage derivatives",
        "Saturated conditional-survivor arithmetic", "Nonfinite conditional transport derivatives",
        "Nonfinite auxiliary endpoint or bridge probability", "Nonfinite sampled-kernel result"},
    ("sampled_hepta_torch_logmass_v5.py", "_terms", "FloatingPointError"): {
        "First-passage probabilities outside the declared log-complement domain"},
    ("sampled_hepta_torch_logmass_v5.py", "_survivor_transport", "FloatingPointError"): {
        "Survivor outside the declared direct-CDF research domain"},
    ("sampled_hepta_torch_logmass_v5.py", "forward", "FloatingPointError"): {
        "Rare-hit log complement is not finite and negative"},
    ("hepta_transport_stability_v3.py", "_profile", "ArithmeticError"): {
        "Outside the declared near-barrier research domain", "Nonfinite near-barrier coefficients"},
    ("hepta_transport_stability_v3.py", "_sinhc_components", "ArithmeticError"): {
        "The registered hyperbolic series domain is [0,1]"},
    ("hepta_transport_stability_v3.py", "near_barrier_transport", "ArithmeticError"): {
        "Stable quadrature cap cannot meet the declared analytic error limit",
        "Nonfinite stable transport result"},
    ("sampled_hepta_kernel_v3.py", "terms", "ArithmeticError"): {
        "CDF saturated/cancelled: use a stable production-tail implementation"},
}


class CommonPrimal:
    """Adapter bound to immutable, source-verified CPU-f64 backend modules.

record_primal(kind, ordinal, payload, digest) must persist/read back or raise.
It is called before any gradient attempt; it must not mutate payload tensors.
No generator argument exists: all random innovations must already be supplied.
"""

    def __init__(self, backend, record_primal):
        self.backend = backend
        self.record_primal = record_primal
        self.observations = []
        self.aborted = False
        self.closed = False
        self.models = {}
        self.scalar_inputs = []

    def _recognized(self, error):
        trace = error.__traceback__
        while trace.tb_next is not None:
            trace = trace.tb_next
        filename = Path(trace.tb_frame.f_code.co_filename).resolve()
        function = trace.tb_frame.f_code.co_name
        key = (filename.name, function, type(error).__name__)
        if (filename.parent != self.backend.package_path
                or str(error) not in _SITES.get(key, ())):
            return None
        return Rejection("gradient_numeric_domain", filename.name + ":" + function,
                         type(error).__name__, str(error))

    def _observe(self, kind, request, forward, differentiate, payload):
        if not isinstance(request, GradientRequest) or self.aborted or self.closed:
            raise ValueError("An open path and an explicit GradientRequest are required")
        try:
            self.backend.verify()
            with torch.no_grad():
                primal = forward()
            identity = tensor_tree_digest(payload(primal))
            self.record_primal(kind, len(self.observations), primal, identity)
            if identity != tensor_tree_digest(payload(primal)):
                raise RuntimeError("The primal recorder changed its observed outcome")
            represented, rejection = None, None
            if request is GradientRequest.REQUIRE:
                try:
                    with torch.enable_grad():
                        represented = differentiate()
                except Exception as error:
                    rejection = self._recognized(error)
                    if rejection is None:
                        raise
                if represented is not None and tensor_tree_digest(payload(represented)) != identity:
                    rejection = Rejection("primal_bit_mismatch", kind, "ParityError",
                                          "Gradient representation differs from the recorded primal")
                    represented = None
            result = Observation(kind, primal, represented, request, rejection, identity)
            self.observations.append(result)
            return result
        except Exception:
            self.aborted = True
            raise

    def sample(self, *parameters, gaussian, uniform, request):
        if len(parameters) != 6:
            raise ValueError("Supply x, b, mu, sigma, dt, reset")
        noise = {"gaussian": gaussian, "uniform": uniform}
        values = (*parameters, gaussian, uniform)
        identity = _input_identity(values)
        self.scalar_inputs.append((values, identity))

        def invoke(function):
            result = function(*parameters, **noise)
            if _input_identity(values) != identity:
                raise RuntimeError("Scalar parameters or innovations changed during sampling")
            return result

        return self._observe("scalar_interval", request,
                             lambda: invoke(self.backend.forward.sample_interval_forward),
                             lambda: invoke(self.backend.gradient.sample_interval), _sample_payload)

    def core_step(self, core, x, state, *, dt, innovations, request):
        if type(core) is not self.backend.core.SampledHeptaCore or innovations is None:
            raise ValueError("The exact frozen core and explicit innovations are required")
        model_sha = _core_identity(core)
        previous_core, previous_sha = self.models.setdefault(id(core), (core, model_sha))
        if previous_core is not core or previous_sha != model_sha:
            self.aborted = True
            raise ValueError("Core parameters changed within an unfinished path")
        # The original core consumes no RNG when complete innovations are given.
        before = tensor_tree_digest((core.state_dict(), x, state, innovations))

        def invoke():
            result = core.step(x, state, dt=dt, innovations=innovations)
            if (_core_identity(core) != model_sha
                    or tensor_tree_digest((core.state_dict(), x, state, innovations)) != before):
                raise RuntimeError("A core call mutated frozen parameters, input, state, or innovations")
            return result

        return self._observe("recurrent_core", request, invoke, invoke, _core_payload)

    def checked_gradients(self, loss, parameters):
        """Seal the WHOLE path before differentiation; never return partial gradients.

The optimizer must only consume this returned tuple. Its params/Adam state are
untouched when any forward or representation failed. A caller bypassing this
entry point is outside this profile.
"""
        if self.closed:
            raise GradientUnavailable("The whole-path gradient gate was already consumed")
        self.closed = True
        if self.aborted or not self.observations:
            raise GradientUnavailable("The complete path was aborted or empty")
        self.backend.verify()
        if any(_core_identity(core) != original for core, original in self.models.values()):
            raise GradientUnavailable("Core parameters or configuration changed after sampling and before the update gate")
        if any(_input_identity(values) != original for values, original in self.scalar_inputs):
            raise GradientUnavailable("Scalar parameters or innovations changed after sampling and before the update gate")
        for observation in self.observations:
            observation.for_training()
        if not torch.is_tensor(loss) or loss.ndim != 0 or not bool(torch.isfinite(loss)):
            raise GradientUnavailable("The complete training objective must be a finite scalar")
        parameters = tuple(parameters)
        if not parameters or any(parameter.grad is not None for parameter in parameters):
            raise ValueError("Complete trainable parameters with cleared gradients are required")
        with torch.enable_grad():
            values = torch.autograd.grad(loss, parameters, allow_unused=False)
        if any(not bool(torch.isfinite(value).all()) for value in values):
            raise GradientUnavailable("A full-path derivative is nonfinite")
        return values

    def optimizer_step(self, optimizer, loss):
        """Perform no optimizer action until every path representation passes.

Optimizer failures after this gate are ordinary training failures. This method
does not claim to roll back an arbitrary optimizer's internal side effects.
"""
        parameters = tuple(parameter for group in optimizer.param_groups for parameter in group["params"])
        if len({id(parameter) for parameter in parameters}) != len(parameters):
            raise ValueError("Duplicate optimizer parameters are not supported")
        gradients = self.checked_gradients(loss, parameters)
        for parameter, gradient in zip(parameters, gradients, strict=True):
            parameter.grad = gradient.detach()
        try:
            optimizer.step()
        finally:
            optimizer.zero_grad(set_to_none=True)
