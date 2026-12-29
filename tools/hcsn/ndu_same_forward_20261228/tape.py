"""One real HCSN forward and one root backward; float research only."""
from dataclasses import asdict
import json

import torch

from tools.hcsn.event_encoder_task_20261228.models import Classifier
from tools.hcsn.linear_work_scan_20261228.stem import LinearWorkStem

from .evidence import MAX_INPUT_WORDS, Progress, canonical, digest, parameter_binding
from .evidence import rng_state, tensor_pin
from .tree import build_plan, quarter_brier_terminal, value_tree


class ForwardNduAttempt:
    """No constructor accepts detached logits, features, a seed or a tape.

    Python privacy is not a capability boundary. The fixed-source prototype
    assumes a non-concurrent, honest host and does not grant deployment rights.
    """

    def __init__(self, model, contract):
        self._model = model
        self._contract = contract
        self._progress = Progress()
        self._plan = None
        self._binding = None
        self._rng_expected = None
        self._input = None
        self._input_pin = None
        self._features = None
        self._logits = None
        self._forward_pins = None
        self._terminal = None
        self._root = None
        self._node_values = {}
        self._grads = {}

    def _observe_rng(self, label, check=True):
        value = rng_state()
        self._progress.rng_observations.append({"phase": label, **value})
        if check and value["sha256"] != self._rng_expected:
            raise RuntimeError("rng_state_changed")
        return value["sha256"]

    def _finish_rng_observation(self, label, started):
        if not started or any(r["phase"] == label
                              for r in self._progress.rng_observations):
            return
        try:
            self._observe_rng(label, check=False)
        except BaseException as cleanup:
            self._progress.cleanup_errors.append(
                {"phase": label, "type": type(cleanup).__name__,
                 "message": str(cleanup)[:1024]})
            if self._progress.first_error is None:
                self._progress.fail(label, cleanup)
                raise

    def _check_binding(self, empty_grad=True):
        if not torch.is_grad_enabled():
            raise RuntimeError("gradient_mode_required")
        current = parameter_binding(self._model, require_empty_grad=empty_grad)
        if current != self._binding:
            raise RuntimeError("parameter_or_profile_changed")
        if digest(asdict(self._contract)) != self._plan.contract_digest:
            raise RuntimeError("contract_changed")
        if self._input_pin is not None:
            current_input = {"sample_ids": self._input_pin["sample_ids"],
                             "object_id": id(self._input), "version": self._input._version,
                             "tensor": tensor_pin(self._input)}
            if current_input != self._input_pin:
                raise RuntimeError("owned_input_changed")
        if self._forward_pins is not None:
            current_pins = (tensor_pin(self._features), self._features._version,
                            tensor_pin(self._logits), self._logits._version)
            if current_pins != self._forward_pins:
                raise RuntimeError("retained_forward_changed")

    def _prepared(self, index, node):
        self._progress.prepared_nodes.append(
            {"index": index, "clock": node.clock,
             "public_prefix": node.public_prefix,
             "members": node.members, "children": node.children})

    def _head_hook(self, _module, args, output):
        self._progress.head_hook_calls += 1
        if self._progress.head_hook_calls != 1:
            raise RuntimeError("head_called_more_than_once")
        if len(args) != 1 or not isinstance(args[0], torch.Tensor):
            raise RuntimeError("feature_capture_shape")
        self._features = args[0]
        self._logits = output
        if not isinstance(output, torch.Tensor):
            raise RuntimeError("logit_tensor_required")
        if not self._features.requires_grad or not output.requires_grad:
            raise RuntimeError("detached_forward")
        self._features.retain_grad()
        output.retain_grad()

    def capture(self, inputs, sample_ids):
        self._progress.enter("NEW", "CAPTURING")
        handle = None
        try:
            self._plan = build_plan(self._contract, self._prepared)
            if (type(self._model) is not Classifier
                    or self._model.arm != "hcsn_full"
                    or type(self._model.body) is not LinearWorkStem
                    or self._model.body.config.width != 64
                    or self._model.body.config.layers != 2
                    or self._model.body.config.input_dim != 9
                    or self._model.body.config.heads
                    or any(m.training for m in self._model.modules())):
                raise ValueError("fixed_eval_hcsn_profile_required")
            if any(m._forward_hooks or m._forward_pre_hooks or m._backward_hooks
                   for m in self._model.modules()):
                raise ValueError("foreign_module_hooks")
            if not torch.is_grad_enabled():
                raise RuntimeError("gradient_mode_required")
            self._binding = parameter_binding(self._model, require_empty_grad=True)
            expected_ids = tuple(s.sample_id for s in self._contract.samples)
            if type(sample_ids) is not tuple or sample_ids != expected_ids:
                raise ValueError("row_order_or_resampling")
            if (not isinstance(inputs, torch.Tensor) or inputs.ndim != 3
                    or inputs.shape[0] != self._plan.rows
                    or not 1 <= inputs.shape[1] <= 16 or inputs.shape[2] != 9
                    or inputs.numel() > MAX_INPUT_WORDS
                    or inputs.device.type != "cpu"
                    or inputs.dtype not in (torch.float32, torch.float64)
                    or not bool(torch.isfinite(inputs).all())
                    or bool((inputs.abs() > 8).any())):
                raise ValueError("input_profile")
            if any(p.dtype != inputs.dtype for p in self._model.parameters()):
                raise ValueError("one_dtype_required")
            self._input = inputs.detach().clone()
            self._input_pin = {"sample_ids": sample_ids,
                               "object_id": id(self._input), "version": self._input._version,
                               "tensor": tensor_pin(self._input)}
            self._rng_expected = self._observe_rng("forward_before", check=False)
            handle = self._model.head.register_forward_hook(self._head_hook)
            self._progress.forward_attempts += 1
            output = self._model(self._input)  # The only model call in this module.
            self._progress.forward_completed += 1
            if (self._progress.head_hook_calls != 1 or output is not self._logits
                    or output.shape != (self._plan.rows, 6)
                    or self._features.shape != (self._plan.rows, 192)
                    or not bool(torch.isfinite(output).all())
                    or not bool(torch.isfinite(self._features).all())):
                raise RuntimeError("actual_forward_binding")
            self._forward_pins = (tensor_pin(self._features), self._features._version,
                                  tensor_pin(output), output._version)
            self._observe_rng("forward_after")
            self._check_binding()
            self._progress.stage = "CAPTURED"
            return self
        except BaseException as error:
            self._progress.fail("capture", error)
            raise
        finally:
            cleanup_to_raise = None
            if handle is not None:
                try:
                    handle.remove()
                    self._progress.hook_removed = True
                except BaseException as cleanup:
                    self._progress.cleanup_errors.append(
                        {"phase": "hook_remove", "type": type(cleanup).__name__,
                         "message": str(cleanup)[:1024]})
                    if self._progress.first_error is None:
                        self._progress.fail("hook_remove", cleanup)
                        cleanup_to_raise = cleanup
            self._finish_rng_observation(
                "forward_after", self._progress.forward_attempts > 0)
            if cleanup_to_raise is not None:
                raise cleanup_to_raise


    def _valued_node(self, index, node, value, growth):
        self._node_values[index] = value  # Keep the live partial graph on failure.
        self._progress.node_observations.append(
            {"index": index, "clock": node.clock, "mass": len(node.members),
             "growth_hex": float(growth).hex(),
             "value_hex": float(value.detach()).hex(),
             "finite": bool(torch.isfinite(value))})

    def _begin_node(self, _index):
        self._progress.node_attempts += 1

    def value(self):
        self._progress.enter("CAPTURED", "VALUING")
        try:
            self._check_binding()
            self._observe_rng("value_before")
            targets = torch.tensor([s.target for s in self._contract.samples],
                                   dtype=torch.long)
            self._terminal = quarter_brier_terminal(
                self._logits, targets, self._plan.terminal_total_fee)
            self._terminal.retain_grad()
            self._root, _ = value_tree(
                self._plan, self._terminal, self._valued_node, self._begin_node)
            if not self._root.requires_grad:
                raise RuntimeError("detached_value")
            self._observe_rng("value_after")
            self._progress.stage = "VALUED"
            return float(self._root.detach())
        except BaseException as error:
            self._progress.fail("value", error)
            raise
        finally:
            started = any(r["phase"] == "value_before"
                          for r in self._progress.rng_observations)
            self._finish_rng_observation("value_after", started)

    def _collect_gradients(self):
        for name, parameter in self._model.named_parameters():
            if name in self._grads:
                continue
            if parameter.grad is None:
                self._progress.gradient_prefix.append(
                    {"name": name, "present": False})
                continue
            saved = parameter.grad.detach().clone()
            self._grads[name] = saved
            self._progress.gradient_prefix.append(
                {"name": name, "present": True,
                 "finite": bool(torch.isfinite(saved).all()),
                 **tensor_pin(saved)})

    def _backward_graph(self):
        self._progress.backward_attempts += 1
        try:
            self._root.backward()  # Once: all leaves and shared parameters sum.
        except BaseException as error:
            self._progress.fail("backward_graph", error)
            raise
        finally:
            try:
                # Observe and retain partial .grad; never zero or retry it.
                self._collect_gradients()
            except BaseException as cleanup:
                self._progress.cleanup_errors.append(
                    {"phase": "gradient_observation", "type": type(cleanup).__name__,
                     "message": str(cleanup)[:1024]})
                if self._progress.first_error is None:
                    self._progress.fail("gradient_observation", cleanup)
                    raise

    def backward(self):
        self._progress.enter("VALUED", "BACKWARD")
        try:
            self._check_binding()
            self._observe_rng("backward_before")
            self._backward_graph()
            self._observe_rng("backward_after")
            self._check_binding(empty_grad=False)
            if (len(self._grads) != len(self._binding["parameters"])
                    or any(not bool(torch.isfinite(g).all())
                           for g in self._grads.values())
                    or self._logits.grad is None
                    or self._features.grad is None
                    or self._terminal.grad is None):
                raise ArithmeticError("incomplete_or_nonfinite_gradient")
            self._progress.backward_completed += 1
            self._progress.stage = "CONSUMED"
            return self.report()
        except BaseException as error:
            self._progress.fail("backward", error)
            raise
        finally:
            self._finish_rng_observation(
                "backward_after", self._progress.backward_attempts > 0)

    def observations(self):
        """Detached copies only; none can be re-imported as this attempt's tape."""
        values = {"logits": self._logits, "features": self._features,
                  "terminal": self._terminal, "root": self._root}
        for name, value in tuple(values.items()):
            if isinstance(value, torch.Tensor):
                values[name] = value.detach().clone()
                values[name + "_gradient"] = (
                    None if not (value.is_leaf or value.retains_grad)
                    or value.grad is None else value.grad.detach().clone())
            else:
                values[name] = None
        return values

    def partial_node_values(self):
        return {i: v.detach().clone() for i, v in self._node_values.items()}

    def parameter_gradients(self):
        return {name: value.clone() for name, value in self._grads.items()}

    @staticmethod
    def _pin_if_tensor(value):
        if not isinstance(value, torch.Tensor):
            return None
        try:
            return tensor_pin(value)
        except Exception as error:
            return {"unreadable": type(error).__name__}

    def report(self):
        return json.loads(canonical({
            "schema": "hepta.hcsn.same-forward-float-ndu.v1",
            "research_only": True,
            "native_authority": False,
            "interval_or_q32_gradient_claim": False,
            "episode_account_qualification": False,
            "contract_digest": None if self._plan is None else self._plan.contract_digest,
            "input": self._input_pin,
            "model_binding": self._binding,
            "features": self._pin_if_tensor(self._features),
            "logits": self._pin_if_tensor(self._logits),
            "terminal": self._pin_if_tensor(self._terminal),
            "value_hex": (None if self._root is None
                          else float(self._root.detach()).hex()),
            "progress": self._progress.snapshot(),
        }))
