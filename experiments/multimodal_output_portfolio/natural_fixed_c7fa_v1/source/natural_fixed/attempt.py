"""One real original forward and at most one backward; failed attempts never replay."""
import torch
from torch import nn

from experiments.multimodal_output_portfolio.initial_state_hcsn_20261228.model import feature_loss
from .binding import (copied_json, model_binding, public_keys, rng_state, tensor_pin)
from .config import (ARMS, BATCH, DIMENSION, STEP_FEE, HCSN_MAC_PER_ROW,
                     DIRECT_MAC_PER_ROW)
from .io_bound import canonical, sha
from .objective import assess, rows


class NaturalAttempt:
    def __init__(self, model, arm, requests, budget, label):
        if arm not in ARMS or len(requests) != BATCH:
            raise ValueError("fixed_attempt_profile")
        self._model, self._arm, self._requests, self._budget = model, arm, requests, budget
        self._kind = "direct" if arm == "direct_supervised" else "enum"
        self._features = self._observed = self._errors = self._paths = self._costs = None
        self._direct_output = self._modality_errors = None
        self._actors, self._readout_errors = [], {m: [] for m in range(4)}
        self._result, self._grads, self._captured, self._binding = {}, {}, None, None
        self._rng, self._value_pin = None, None
        self._report = {"schema": "ndu.natural-fixed.attempt.v1", "label": label,
            "arm": arm, "stage": "NEW", "first_error": None, "cleanup_errors": [],
            "forward_attempts": 0, "forward_completed": 0,
            "backward_attempts": 0, "backward_completed": 0,
            "linear_attempts": {}, "linear_completed": {},
            "hook_installed": 0, "hook_removed": 0, "gradient_prefix": [],
            "rejections": [], "node_prefix": [], "parameter_words": None,
            "physical_conditional_law_estimator": False}

    def _enter(self, expected, stage):
        if self._report["stage"] != expected:
            self._report["rejections"].append({"requested": stage, "actual": self._report["stage"]})
            raise RuntimeError("attempt_state")
        self._budget.checkpoint()
        self._report["stage"] = stage

    def _fail(self, phase, error):
        if self._report["first_error"] is None:
            self._report["first_error"] = {"phase": phase, "type": type(error).__name__, "message": str(error)[:1024]}
        self._report["stage"] = "FAILED"

    def retained_tensors(self):
        values = {"features": self._features, "observed": self._observed,
                  "costs": self._costs, "path_logs": self._paths, "errors": self._errors,
                  "direct_output": self._direct_output, "modality_errors": self._modality_errors}
        values.update({f"actor_{i}": value for i, value in enumerate(self._actors)})
        return {name: value for name, value in values.items() if value is not None}

    def _pins(self):
        return {name: {"object_id": id(value), "version": value._version,
                       **tensor_pin(value, self._budget)} for name, value in self.retained_tensors().items()}

    def failure_tensors(self):
        values = dict(self.retained_tensors())
        def visit(prefix, item):
            if isinstance(item, torch.Tensor):
                values[prefix] = item
            elif isinstance(item, dict):
                for key, value in item.items():
                    visit(prefix + "/" + str(key), value)
            elif isinstance(item, (tuple, list)):
                for index, value in enumerate(item):
                    visit(prefix + "/" + str(index), value)
        visit("valuation", self._result)
        return values

    def _check(self, empty=True):
        if canonical(model_binding(self._model, self._budget, empty)) != canonical(self._binding):
            raise ValueError("parameter_or_module_changed")
        if canonical(self._pins()) != canonical(self._captured):
            raise ValueError("retained_tensor_changed")
        if rng_state()["sha256"] != self._rng["sha256"]:
            raise ValueError("rng_changed_after_capture")
        if self._value_pin is not None:
            if tensor_pin(self._result["root"], self._budget) != self._value_pin:
                raise ValueError("root_value_changed")

    def capture(self):
        self._enter("NEW", "CAPTURING")
        handles, primary = [], None
        try:
            if not torch.is_grad_enabled():
                raise ValueError("grad_mode_required")
            self._binding = model_binding(self._model, self._budget)
            self._report["parameter_words"] = self._binding["words"]
            self._report["parameter_binding"] = self._binding
            self._budget.add("feature_materialized_words", BATCH * 4 * DIMENSION)
            self._features = torch.tensor([context.values for context, _ in self._requests], dtype=torch.float64)
            self._observed = torch.tensor([mode for _, mode in self._requests], dtype=torch.int64)
            keys = public_keys(self._features, self._observed,
                               [context.public_roots[mode] for context, mode in self._requests])
            self._report["public_roots"] = keys
            self._rng = rng_state()
            self._report["rng_sha256_before"] = self._rng["sha256"]
            counts = {name: 0 for name, module in self._model.named_modules() if type(module) is nn.Linear}
            self._report["linear_attempts"], self._report["linear_completed"] = dict(counts), dict(counts)

            def before(name):
                def observe(module, args):
                    number = args[0].numel() // module.in_features
                    self._budget.add("linear_calls", 1)
                    self._budget.add("forward_weight_macs", number * module.in_features * module.out_features)
                    self._budget.add("forward_bias_adds", number * module.out_features)
                    self._report["linear_attempts"][name] += 1
                return observe

            def after(name):
                def observe(module, args, output):
                    self._report["linear_completed"][name] += 1
                    if name == "actor":
                        if len(self._actors) >= 5:
                            raise ValueError("actor_output_cap")
                        self._actors.append(output)
                    if name.startswith("readouts."):
                        mode = int(name.rsplit(".", 1)[1])
                        if len(self._readout_errors[mode]) >= 21:
                            raise ValueError("readout_output_cap")
                        self._budget.add("metric_squared_error_cells", BATCH * DIMENSION)
                        with torch.no_grad():
                            self._readout_errors[mode].append((output.detach() - self._features[:, mode]).square().mean(-1))
                    if name == "readout":
                        self._budget.add("metric_squared_error_cells", BATCH * 4 * DIMENSION)
                        with torch.no_grad():
                            self._modality_errors = (output.detach().reshape(BATCH, 4, DIMENSION) - self._features).square().mean(-1)
                return observe

            for name, module in self._model.named_modules():
                if type(module) is nn.Linear:
                    handles.append(module.register_forward_pre_hook(before(name)))
                    handles.append(module.register_forward_hook(after(name)))
                    self._report["hook_installed"] += 2
            self._budget.add("forwards", 1)
            self._budget.add(self._kind + "_forwards", 1)
            self._report["forward_attempts"] += 1
            if self._kind == "enum":
                self._costs, self._paths, self._errors = self._model.costs(self._features, self._observed, STEP_FEE)
                self._modality_errors = torch.stack([torch.stack(self._readout_errors[m], 1) for m in range(4)], 2)
            else:
                self._direct_output = self._model(self._features, self._observed)
                self._errors = feature_loss(self._direct_output, self._features, self._observed)
            self._report["forward_completed"] += 1
            expected = dict(counts)
            for mode in self._observed.tolist():
                expected[f"encoders.{mode}"] += 1
            if self._kind == "enum":
                expected.update(initializer=1, actor=5)
                for mode in range(4):
                    expected[f"rates.{mode}"] = 5
                    expected[f"readouts.{mode}"] = 21
            else:
                expected["readout"] = 1
            if self._report["linear_attempts"] != expected or self._report["linear_completed"] != expected:
                raise ValueError("original_linear_schedule")
            expected_shape = (BATCH, 21) if self._kind == "enum" else (BATCH,)
            if (tuple(self._errors.shape) != expected_shape or not self._errors.requires_grad
                    or self._errors.dtype != torch.float64):
                raise ValueError("original_error_shape_or_graph")
            if not bool(torch.isfinite(self._errors).all()):
                raise ValueError("original_error_finite")
            mask = 1.0 - torch.nn.functional.one_hot(self._observed, 4).to(torch.float64)
            reconstructed = (self._modality_errors * (mask[:, None, :] if self._kind == "enum" else mask)).sum(-1) / 3.0
            if not torch.allclose(reconstructed, self._errors.detach(), rtol=1e-12, atol=1e-15):
                raise ValueError("per_modality_assessor_binding")
            self._captured = self._pins()
        except BaseException as error:
            primary = error
            self._fail("capture", error)
            raise
        finally:
            cleanup = None
            for handle in reversed(handles):
                try:
                    handle.remove()
                    self._report["hook_removed"] += 1
                except BaseException as error:
                    self._report["cleanup_errors"].append({"phase": "hook_remove", "type": type(error).__name__, "message": str(error)[:1024]})
                    cleanup = error if cleanup is None else cleanup
            if primary is None and cleanup is not None:
                self._fail("hook_remove", cleanup)
                raise cleanup
        try:
            self._check()
            self._report["stage"] = "CAPTURED"
        except BaseException as error:
            self._fail("capture_binding", error)
            raise

    def value(self):
        self._enter("CAPTURED", "VALUING")
        try:
            self._check()
            self._result["node_prefix"] = self._report["node_prefix"]
            self._result = assess(self._errors, self._paths, self._actors, self._arm, self._budget, self._result)
            if not self._result["root"].requires_grad:
                raise ValueError("detached_root")
            self._value_pin = tensor_pin(self._result["root"], self._budget)
            self._report["root_value"] = float(self._result["root"].detach())
            self._report["rows"] = rows(self._result, self._errors, self._modality_errors, self._requests)
            signatures = []
            for i, key in enumerate(self._report["public_roots"]):
                values = [tensor_pin(value[i], self._budget) for value in self._actors]
                if self._kind == "direct":
                    values = [tensor_pin(self._direct_output[i], self._budget)]
                signatures.append({"public_root": key, "policy_signature": sha(canonical(values))})
            self._report["public_policy_signatures"] = signatures
            self._check()
            self._report["stage"] = "VALUED"
        except BaseException as error:
            self._fail("value", error)
            raise

    def backward(self):
        self._enter("VALUED", "BACKWARD")
        primary = None
        try:
            self._check()
            self._budget.add("backwards", 1)
            self._budget.add(self._kind + "_backwards", 1)
            macs = HCSN_MAC_PER_ROW if self._kind == "enum" else DIRECT_MAC_PER_ROW
            self._budget.add("backward_weight_mac_reserve", 2 * BATCH * macs)
            self._report["backward_attempts"] += 1
            self._result["root"].backward()
            self._report["backward_completed"] += 1
        except BaseException as error:
            primary = error
            self._fail("backward", error)
            raise
        finally:
            cleanup = None
            for name, parameter in self._model.named_parameters():
                try:
                    grad = parameter.grad
                    row = {"name": name, "present": grad is not None}
                    if grad is not None:
                        self._grads[name] = grad.detach().clone()
                        row.update(tensor_pin(self._grads[name], self._budget))
                        row["finite"] = bool(torch.isfinite(self._grads[name]).all())
                    self._report["gradient_prefix"].append(row)
                except BaseException as error:
                    self._report["cleanup_errors"].append({"phase": "gradient_snapshot", "name": name, "type": type(error).__name__, "message": str(error)[:1024]})
                    cleanup = error if cleanup is None else cleanup
            if primary is None and cleanup is not None:
                self._fail("gradient_snapshot", cleanup)
                raise cleanup
        try:
            self._check(empty=False)
            for row in self._report["gradient_prefix"]:
                required = not (self._arm == "fixed_mu_supervised" and row["name"].startswith("actor."))
                if row["present"] != required or (required and not row["finite"]):
                    raise ValueError("gradient_presence_or_finite")
            self._report["stage"] = "CONSUMED"
        except BaseException as error:
            self._fail("backward_binding", error)
            raise

    def finish_evaluation(self):
        self._enter("VALUED", "EVALUATING")
        try:
            self._check()
            self._report["stage"] = "EVALUATED_WITHOUT_BACKWARD"
        except BaseException as error:
            self._fail("evaluation_binding", error)
            raise

    def take_gradients(self):
        self._enter("CONSUMED", "GRADIENTS_TRANSFERRED")
        result, self._grads = self._grads, {}
        return result

    def report(self):
        return copied_json(self._report)
