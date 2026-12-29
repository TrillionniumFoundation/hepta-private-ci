"""One-call owner for the declared InitialState feature-control research profile."""
from dataclasses import asdict
import json

import torch
from torch import nn

from experiments.multimodal_output_portfolio.initial_state_hcsn_20261228.model import (
    InitialStatePortfolio,
)
from tools.hcsn.ndu_same_forward_20261228.evidence import (
    canonical, digest, rng_state, tensor_pin,
)
from .control import NduProfile, evaluate, gradient_presence


def _model_binding(model, empty_grad):
    if type(model) is not InitialStatePortfolio:
        raise ValueError("exact_initial_state_model_required")
    if model.width != 12 or model.dimension not in range(1, 5):
        raise ValueError("bounded_model_profile")
    for name in ("encode", "refine", "decode", "log_policy", "enumerate", "costs"):
        if getattr(getattr(model, name), "__func__", None) is not getattr(InitialStatePortfolio, name):
            raise ValueError("replaced_model_method")
    if model.state_features is not InitialStatePortfolio.state_features:
        raise ValueError("replaced_state_features")
    width, dimension = model.width, model.dimension
    shapes = {"initializer": (width, 8 * width), "actor": (9 * width + 1, 5)}
    for mode in range(4):
        shapes["encoders." + str(mode)] = (dimension, width)
        shapes["rates." + str(mode)] = (9 * width + 1, 2 * width)
        shapes["readouts." + str(mode)] = (2 * width, dimension)
    actual = {name: module for name, module in model.named_modules() if type(module) is nn.Linear}
    if set(actual) != set(shapes):
        raise ValueError("linear_topology_changed")
    for name, module in actual.items():
        if ((module.in_features, module.out_features) != shapes[name]
                or getattr(module.forward, "__func__", None) is not nn.Linear.forward):
            raise ValueError("linear_operator_changed")
    modules = []
    for name, module in model.named_modules():
        if type(module) not in (InitialStatePortfolio, nn.ModuleList, nn.Linear):
            raise ValueError("unexpected_module")
        if (module.training or module._forward_hooks or module._forward_pre_hooks
                or module._backward_hooks or module._backward_pre_hooks):
            raise ValueError("foreign_hook_or_training_mode")
        modules.append((name, id(module), type(module).__qualname__))
    params = tuple(model.named_parameters())
    if len(params) != 29 or sum(p.numel() for _, p in params) > 14_000:
        raise ValueError("parameter_cap")
    rows = []
    for name, parameter in params:
        if (parameter.device.type != "cpu" or parameter.dtype != torch.float64
                or not parameter.requires_grad or parameter._backward_hooks):
            raise ValueError("cpu_float64_trainable_parameter_required")
        if empty_grad and parameter.grad is not None:
            raise ValueError("preexisting_gradient")
        if not bool(torch.isfinite(parameter).all()):
            raise ValueError("nonfinite_parameter")
        rows.append({"name": name, "object_id": id(parameter),
                     "version": parameter._version, **tensor_pin(parameter)})
    if tuple(model.named_buffers()):
        raise ValueError("unexpected_buffer")
    return {"object_id": id(model), "dimension": model.dimension, "width": model.width,
            "modules": modules, "parameters": rows}


def _public_root_keys(features, observed):
    """Caller already checked bounded CPU input; no hidden target or row ID in key."""
    keys = []
    for row, mode in enumerate(observed.tolist()):
        keys.append(canonical({
            "observed_modality": mode,
            "observed_feature_hex": [float(x).hex() for x in features[row, mode]],
        }).decode("utf-8"))
    if len(set(keys)) != len(keys):
        raise ValueError("repeated_public_root_requires_conditional_grouping")
    return keys


class InitialStateNduAttempt:
    """No detached feature, external seed, actor law, or old tape import API."""

    def __init__(self, model, profile, source_freeze_sha256):
        if type(profile) is not NduProfile:
            raise ValueError("exact_profile_required")
        profile.validate()
        self._model, self._profile = model, profile
        self._source_sha = source_freeze_sha256
        self._report = {
            "schema": "hepta.initial-state-ndu-attempt.v1", "stage": "NEW",
            "source_freeze_sha256": source_freeze_sha256,
            "forward_boundary": "InitialStatePortfolio.costs",
            "profile": asdict(profile), "first_error": None,
            "cleanup_errors": [], "rejections": [], "forward_attempts": 0,
            "forward_completed": 0, "backward_attempts": 0, "backward_completed": 0,
            "linear_attempts": {}, "linear_completed": {}, "hook_removed": 0,
            "hook_installed": 0, "node_prefix": [], "gradient_prefix": [],
            "research_only": True, "physical_law_qualified": False,
            "native_episode_account": False, "interval_gradient": False,
        }
        self._features = self._observed = None
        self._costs = self._path_logs = self._errors = None
        self._actor_inputs, self._actor_logits = [], []
        self._binding = self._rng = self._captured_pins = None
        self._root = self._terminal = self._values = self._qs = self._weights = None
        self._grads = {}
        self._valuation = {"values": {}, "action_values": {}, "weights": {}}
        self._returned = None

    def _enter(self, expected, stage):
        if self._report["stage"] != expected:
            if len(self._report["rejections"]) < 16:
                self._report["rejections"].append(
                    {"requested": stage, "actual": self._report["stage"]})
            raise RuntimeError("attempt_state_reject")
        self._report["stage"] = stage

    def _fail(self, phase, error):
        if self._report["first_error"] is None:
            self._report["first_error"] = {
                "phase": phase, "type": type(error).__name__, "message": str(error)[:1024]}
        self._report["stage"] = "FAILED"

    def _tensors(self):
        tensors = {"features": self._features, "observed": self._observed,
                   "costs": self._costs, "path_logs": self._path_logs, "errors": self._errors}
        for index, (state, logits) in enumerate(zip(self._actor_inputs, self._actor_logits)):
            tensors["actor_state_" + str(index)] = state
            tensors["actor_logits_" + str(index)] = logits
        return tensors

    def _pins(self):
        return {name: {"object_id": id(value), "version": value._version, **tensor_pin(value)}
                for name, value in self._tensors().items() if value is not None}

    def _check(self, empty_grad):
        if digest(_model_binding(self._model, empty_grad)) != digest(self._binding):
            raise ValueError("parameter_or_module_binding_changed")
        if digest(self._pins()) != digest(self._captured_pins):
            raise ValueError("retained_tensor_binding_changed")
        if rng_state()["sha256"] != self._rng["sha256"]:
            raise ValueError("rng_binding_changed")
        if asdict(self._profile) != self._report["profile"]:
            raise ValueError("profile_binding_changed")


    def capture(self, features, observed):
        self._enter("NEW", "CAPTURING")
        handles, primary = [], None
        try:
            self._profile.validate()
            if (type(self._source_sha) is not str or len(self._source_sha) != 64
                    or any(c not in "0123456789abcdef" for c in self._source_sha)):
                raise ValueError("source_freeze_identity_required")
            if not torch.is_grad_enabled():
                raise ValueError("grad_mode_required")
            self._binding = _model_binding(self._model, True)
            self._report["parameter_binding"] = self._binding
            if (features.device.type != "cpu" or features.dtype != torch.float64
                    or features.layout != torch.strided or features.ndim != 3
                    or not 1 <= features.shape[0] <= 4
                    or tuple(features.shape[1:]) != (4, self._model.dimension)):
                raise ValueError("bounded_feature_input")
            if (observed.device.type != "cpu" or observed.dtype != torch.int64
                    or tuple(observed.shape) != tuple(features.shape[:1])
                    or bool((observed < 0).any()) or bool((observed > 3).any())):
                raise ValueError("observed_modality_input")
            if (not bool(torch.isfinite(features).all())
                    or bool((features.abs() > 1.0).any())):
                raise ValueError("declared_feature_domain")
            self._features, self._observed = features.detach().clone(), observed.detach().clone()
            public_keys = _public_root_keys(self._features, self._observed)
            self._report["public_root_keys"] = public_keys
            self._rng = rng_state()
            self._report["rng_before"] = self._rng
            self._report["actor_output_pins"] = []
            counts = {name: 0 for name, module in self._model.named_modules()
                      if type(module) is nn.Linear}
            self._report["linear_attempts"] = dict(counts)
            self._report["linear_completed"] = dict(counts)

            def before(name):
                def observe(module, args):
                    counters = self._report["linear_attempts"]
                    counters[name] += 1
                    if sum(counters.values()) > 114:
                        raise ValueError("linear_call_cap")
                return observe

            def after(name):
                def observe(module, args, output):
                    self._report["linear_completed"][name] += 1
                    if name == "actor":
                        if len(self._actor_logits) >= 5:
                            raise ValueError("actor_output_cap")
                        self._actor_inputs.append(args[0])
                        self._actor_logits.append(output)
                        self._report["actor_output_pins"].append(tensor_pin(output))
                return observe

            for name, module in self._model.named_modules():
                if type(module) is nn.Linear:
                    handles.append(module.register_forward_pre_hook(before(name)))
                    self._report["hook_installed"] += 1
                    handles.append(module.register_forward_hook(after(name)))
                    self._report["hook_installed"] += 1
            self._report["forward_attempts"] += 1
            returned = self._model.costs(self._features, self._observed, self._profile.step_cost)
            self._returned = returned
            self._costs, self._path_logs, self._errors = returned
            self._report["forward_completed"] += 1
            expected = dict(counts)
            for mode in self._observed.tolist():
                expected["encoders." + str(mode)] += 1
            expected["initializer"] = 1
            expected["actor"] = 5
            for mode in range(4):
                expected["rates." + str(mode)] = 5
                expected["readouts." + str(mode)] = 21
            if (self._report["linear_attempts"] != expected
                    or self._report["linear_completed"] != expected):
                raise ValueError("actual_module_schedule_changed")
            shape = (features.shape[0], 21)
            for value in (self._costs, self._path_logs, self._errors):
                if (tuple(value.shape) != shape or value.dtype != torch.float64
                        or value.device.type != "cpu" or not value.requires_grad
                        or not bool(torch.isfinite(value).all())):
                    raise ValueError("original_return_binding")
            self._captured_pins = self._pins()
            self._report["captured_tensor_pins"] = self._captured_pins
        except BaseException as error:
            primary = error
            self._fail("capture", error)
            raise
        finally:
            cleanup_primary = None
            for handle in reversed(handles):
                try:
                    handle.remove()
                    self._report["hook_removed"] += 1
                except BaseException as error:
                    self._report["cleanup_errors"].append(
                        {"phase": "hook_remove", "type": type(error).__name__,
                         "message": str(error)[:1024]})
                    if cleanup_primary is None:
                        cleanup_primary = error
            if primary is None and cleanup_primary is not None:
                self._fail("hook_remove", cleanup_primary)
                raise cleanup_primary
        try:
            self._check(True)
            self._report["stage"] = "CAPTURED"
        except BaseException as error:
            self._fail("capture_binding", error)
            raise
        return self.report()

    def value(self):
        self._enter("CAPTURED", "VALUING")
        try:
            self._check(True)
            result = evaluate(self._costs, self._path_logs, self._actor_logits,
                              self._profile, self._report["node_prefix"], self._valuation)
            self._root, self._terminal, self._values, self._qs, self._weights = result
            self._check(True)
            self._report["root_value_hex"] = float(self._root.detach()).hex()
            self._report["stage"] = "VALUED"
        except BaseException as error:
            self._fail("value", error)
            raise
        return self.report()


    def backward(self):
        self._enter("VALUED", "BACKWARD")
        primary = None
        try:
            self._check(True)
            self._report["backward_attempts"] += 1
            self._root.backward()
            self._report["backward_completed"] += 1
        except BaseException as error:
            primary = error
            self._fail("backward", error)
            raise
        finally:
            cleanup_primary = None
            for name, parameter in self._model.named_parameters():
                try:
                    grad = parameter.grad
                    row = {"name": name, "present": grad is not None}
                    if grad is not None:
                        retained = grad.detach().clone()
                        self._grads[name] = retained
                        row.update(tensor_pin(retained))
                        row["finite"] = bool(torch.isfinite(retained).all())
                    self._report["gradient_prefix"].append(row)
                except BaseException as error:
                    self._report["cleanup_errors"].append(
                        {"phase": "gradient_observation", "name": name,
                         "type": type(error).__name__, "message": str(error)[:1024]})
                    if cleanup_primary is None:
                        cleanup_primary = error
            if primary is None and cleanup_primary is not None:
                self._fail("gradient_observation", cleanup_primary)
                raise cleanup_primary
        try:
            self._check(False)
            names = [name for name, _ in self._model.named_parameters()]
            required = gradient_presence(self._profile.mode, names, self._observed.tolist())
            for row in self._report["gradient_prefix"]:
                if row["present"] != required[row["name"]]:
                    raise ValueError("unexpected_gradient_presence")
                if row["present"] and not row["finite"]:
                    raise ValueError("nonfinite_gradient")
            self._report["stage"] = "CONSUMED"
        except BaseException as error:
            self._fail("backward_binding", error)
            raise
        return self.report()

    def report(self):
        # Deep JSON copy; caller mutation cannot alter retained bindings or errors.
        return json.loads(canonical(self._report))

    def gradients(self):
        if self._report["stage"] != "CONSUMED":
            raise RuntimeError("completed_attempt_required")
        # Detached observations cannot be imported into this owner as a tape.
        return {name: None if name not in self._grads else self._grads[name].clone()
                for name in (row["name"] for row in self._binding["parameters"])}
