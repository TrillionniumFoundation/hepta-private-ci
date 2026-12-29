"""One original public-only forward; world targets are admitted only afterwards."""
import torch
from torch import nn

from .binding import public_inputs, model_binding, rng_state, tensor_pin, copied_json
from .config import ARMS, COHORTS, WORLDS, DIMENSION, MAC_PER_PUBLIC_ROW
from .io_bound import canonical
from .objective import assess, observations


class CohortAttempt:
    def __init__(self, model, arm, budget, label):
        if arm not in ARMS:
            raise ValueError("arm")
        self._model, self._arm, self._budget = model, arm, budget
        self._public = self._observed = self._predictions = self._paths = None
        self._actors, self._scores, self._grads = [], {}, {}
        self._binding = self._captured = self._score_pins = self._rng = None
        self._report = {"schema": "ndu.public-cohort.attempt.v1", "label": label, "arm": arm,
            "stage": "NEW", "first_error": None, "cleanup_errors": [],
            "forward_attempts": 0, "forward_completed": 0,
            "backward_attempts": 0, "backward_completed": 0,
            "linear_attempts": {}, "linear_completed": {},
            "hook_installed": 0, "hook_removed": 0, "gradient_prefix": [],
            "rejections": [], "node_prefix_by_split": {}, "observations": {},
            "private_worlds_passed_to_forward": 0, "public_root_count": COHORTS,
            "population_conditional_law_identified": False, "all_parameters_identifiable": False}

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

    def _public_tensors(self):
        values = {"public_features": self._public, "observed": self._observed,
                  "predictions": self._predictions, "path_logs": self._paths}
        values.update({f"actor_{i}": x for i, x in enumerate(self._actors)})
        return {name: x for name, x in values.items() if x is not None}

    def _flatten_scores(self):
        result = {}
        def visit(prefix, item):
            if isinstance(item, torch.Tensor):
                result[prefix] = item
            elif isinstance(item, dict):
                for key, value in item.items():
                    visit(prefix + "/" + str(key), value)
            elif isinstance(item, (tuple, list)):
                for index, value in enumerate(item):
                    visit(prefix + "/" + str(index), value)
        visit("score", self._scores)
        return result

    def _pins(self, values):
        return {name: {"object_id": id(x), "version": x._version,
                       **tensor_pin(x, self._budget)} for name, x in values.items()}

    def failure_tensors(self):
        result = self._public_tensors()
        result.update(self._flatten_scores())
        result.update({"gradient_clone/" + name: x for name, x in self._grads.items()})
        return result

    def _check(self, empty=True):
        if canonical(model_binding(self._model, self._budget, empty)) != canonical(self._binding):
            raise ValueError("parameter_or_module_changed")
        if canonical(self._pins(self._public_tensors())) != canonical(self._captured):
            raise ValueError("public_tape_changed")
        if self._score_pins is not None and canonical(self._pins(self._flatten_scores())) != canonical(self._score_pins):
            raise ValueError("assessor_tape_changed")
        if rng_state()["sha256"] != self._rng["sha256"]:
            raise ValueError("rng_changed_after_capture")

    def capture(self):
        self._enter("NEW", "CAPTURING")
        handles, primary = [], None
        try:
            if not torch.is_grad_enabled():
                raise ValueError("grad_mode_required")
            self._binding = model_binding(self._model, self._budget)
            self._report["parameter_binding"] = self._binding
            self._public, self._observed, keys = public_inputs(self._budget)
            self._report["public_roots"] = keys
            self._rng = rng_state()
            self._report["rng_sha256_before"] = self._rng["sha256"]
            counts = {name: 0 for name, module in self._model.named_modules() if type(module) is nn.Linear}
            self._report["linear_attempts"], self._report["linear_completed"] = dict(counts), dict(counts)

            def before(name):
                def hook(module, args):
                    number = args[0].numel() // module.in_features
                    self._budget.add("linear_calls", 1)
                    self._budget.add("forward_weight_macs", number * module.in_features * module.out_features)
                    self._budget.add("forward_bias_adds", number * module.out_features)
                    self._report["linear_attempts"][name] += 1
                return hook

            def after(name):
                def hook(module, args, output):
                    self._report["linear_completed"][name] += 1
                    if name == "actor":
                        if len(self._actors) >= 5:
                            raise ValueError("actor_count_cap")
                        self._actors.append(output)
                return hook

            for name, module in self._model.named_modules():
                if type(module) is nn.Linear:
                    handles.append(module.register_forward_pre_hook(before(name)))
                    handles.append(module.register_forward_hook(after(name)))
                    self._report["hook_installed"] += 2
            self._budget.add("forwards", 1)
            self._report["forward_attempts"] += 1
            self._predictions, self._paths = self._model.enumerate(self._public, self._observed)
            self._report["forward_completed"] += 1
            expected = dict(counts)
            expected.update(initializer=1, actor=5)
            for mode in range(4):
                expected[f"encoders.{mode}"] = 1
                expected[f"rates.{mode}"] = 5
                expected[f"readouts.{mode}"] = 21
            if self._report["linear_attempts"] != expected or self._report["linear_completed"] != expected:
                raise ValueError("original_linear_schedule")
            if (tuple(self._predictions.shape) != (COHORTS, 21, 4, DIMENSION)
                    or self._predictions.dtype != torch.float64 or not self._predictions.requires_grad):
                raise ValueError("original_prediction_graph")
            if not bool(torch.isfinite(self._predictions).all()):
                raise ValueError("public_prediction_finite")
            self._captured = self._pins(self._public_tensors())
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

    def value(self, bank, splits):
        self._enter("CAPTURED", "VALUING")
        try:
            self._check()
            if splits not in (("train",), ("train", "eval")):
                raise ValueError("fixed_assessor_splits")
            for split in splits:
                contexts = tuple(c for c in bank.contexts if c.split == split)
                if len(contexts) != WORLDS:
                    raise ValueError("eight_assessor_worlds")
                self._budget.add("target_materialized_words", WORLDS * 4 * DIMENSION)
                targets = torch.tensor([c.values for c in contexts], dtype=torch.float64)
                prefix = []
                self._report["node_prefix_by_split"][split] = prefix
                self._scores[split] = {"node_prefix": prefix}
                assess(self._predictions, targets, self._observed, self._paths,
                       self._actors, self._budget, self._scores[split])
                self._report["observations"][split] = observations(self._scores[split], [c.index for c in contexts])
            self._report["training_objective"] = float(self._scores["train"]["roots"][self._arm].detach())
            self._report["same_public_graph_for_all_worlds_and_splits"] = True
            self._report["public_actor_logits"] = [x.detach().tolist() for x in self._actors]
            self._score_pins = self._pins(self._flatten_scores())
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
            if tuple(self._scores) != ("train",):
                raise ValueError("evaluation_law_never_backward")
            self._budget.add("backwards", 1)
            self._budget.add("backward_weight_mac_reserve", 2 * COHORTS * MAC_PER_PUBLIC_ROW)
            self._report["backward_attempts"] += 1
            self._scores["train"]["roots"][self._arm].backward()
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
                        self._budget.add("gradient_clone_words", grad.numel())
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
            if any(not row["present"] or not row["finite"] for row in self._report["gradient_prefix"]):
                raise ValueError("gradient_presence_or_finite")
            self._report["stage"] = "CONSUMED"
        except BaseException as error:
            self._fail("backward_binding", error)
            raise

    def finish_evaluation(self):
        self._enter("VALUED", "EVALUATING")
        try:
            if tuple(self._scores) != ("train", "eval"):
                raise ValueError("both_evaluation_laws_required")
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
