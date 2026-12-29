"""Bounded observation helpers for the new, unexecuted six-forward qualification."""
import torch

from experiments.multimodal_output_portfolio.initial_state_hcsn_20261228.model import InitialStatePortfolio
from tools.hcsn.ndu_same_forward_20261228.evidence import digest, rng_state, tensor_pin
from .attempt import _model_binding
from .oracle_math import seeds


def error_row(phase, error):
    return {"phase": phase, "type": type(error).__name__, "message": str(error)[:1024]}


def numeric_parameters(model):
    return {name: tensor_pin(parameter) for name, parameter in model.named_parameters()}


def retain_gradients(model, row):
    retained = {}
    first = None
    for name, parameter in model.named_parameters():
        try:
            gradient = parameter.grad
            item = {"name": name, "present": gradient is not None}
            if gradient is not None:
                retained[name] = gradient.detach().clone()
                item.update(tensor_pin(retained[name]))
                item["finite"] = bool(torch.isfinite(retained[name]).all())
            row["gradient_prefix"].append(item)
        except BaseException as error:
            row["cleanup_errors"].append(error_row("gradient_observation:" + name, error))
            if first is None:
                first = error
    return retained, first


class Work:
    def __init__(self):
        self.rows = []
        self.models = []
        self.owners = {}

    def new_model(self, label, initial_state=None):
        if len(self.rows) >= 6:
            raise RuntimeError("initialization_cap")
        row = {"label": label, "initialization_attempts": 1, "initialization_completed": 0,
               "oracle_forward_attempts": 0, "oracle_forward_completed": 0,
               "oracle_backward_attempts": 0, "oracle_backward_completed": 0,
               "gradient_prefix": [], "cleanup_errors": [], "first_error": None}
        self.rows.append(row)
        row["rng_before_initialization"] = rng_state()
        try:
            model = InitialStatePortfolio(4, width=12, seed=2801).double().eval()
            self.models.append(model)
            row["model_object_id"] = id(model)
            row["initialization_completed"] = 1
            row["rng_after_initialization"] = rng_state()
            row["fresh_numeric_parameters"] = numeric_parameters(model)
            if initial_state is not None:
                model.load_state_dict(initial_state, strict=True)
            row["admitted_parameter_binding"] = _model_binding(model, True)
        except BaseException as error:
            row["first_error"] = error_row("initialization_or_load", error)
            raise
        return model, row

    def attach(self, row, owner):
        self.owners[row["label"]] = owner

    def observe(self, row):
        owner = self.owners.get(row["label"])
        if owner is not None:
            row["owner"] = owner.report()

    def summary(self):
        out = {"initializations": 0, "initializations_completed": 0,
               "forward_attempts": 0, "forward_completed": 0,
               "backward_attempts": 0, "backward_completed": 0}
        for row in self.rows:
            self.observe(row)
            own = row.get("owner", {})
            out["initializations"] += row["initialization_attempts"]
            out["initializations_completed"] += row["initialization_completed"]
            for name in ("forward_attempts", "forward_completed",
                         "backward_attempts", "backward_completed"):
                out[name] += row["oracle_" + name] + own.get(name, 0)
        return out


def fresh_oracle(model, row, features, observed, profile):
    """One separate original forward, then one analytic-seeded backward."""
    binding = _model_binding(model, True)
    inputs = features.detach().clone()
    modes = observed.detach().clone()
    before_rng = rng_state()
    row["rng_before_forward"] = before_rng
    row["input_pin"] = tensor_pin(inputs)
    row["observed_pin"] = tensor_pin(modes)
    actual_logits, handles = [], []
    modules = {name: module for name, module in model.named_modules()
               if type(module) is torch.nn.Linear}
    attempts = {name: 0 for name in modules}
    completed = dict(attempts)
    row["linear_attempts"], row["linear_completed"] = attempts, completed
    primary = None

    def before(name):
        def callback(module, args):
            attempts[name] += 1
            if sum(attempts.values()) > 114:
                raise RuntimeError("oracle_linear_cap")
        return callback

    def after(name):
        def callback(module, args, output):
            completed[name] += 1
            if name == "actor":
                if len(actual_logits) >= 5:
                    raise RuntimeError("oracle_actor_cap")
                actual_logits.append(output)
        return callback

    try:
        for name, module in modules.items():
            handles.append(module.register_forward_pre_hook(before(name)))
            handles.append(module.register_forward_hook(after(name)))
        row["oracle_forward_attempts"] += 1
        returned = model.costs(inputs, modes, profile.step_cost)
        row["oracle_forward_completed"] += 1
        row["returned_pins"] = {}
        costs, path_logs, errors = returned
        for name, value in (("costs", costs), ("path_logs", path_logs), ("errors", errors)):
            row["returned_pins"][name] = tensor_pin(value)
    except BaseException as error:
        primary = error
        row["first_error"] = error_row("oracle_forward", error)
        raise
    finally:
        first_cleanup = None
        for handle in reversed(handles):
            try:
                handle.remove()
            except BaseException as error:
                row["cleanup_errors"].append(error_row("oracle_hook_remove", error))
                if first_cleanup is None:
                    first_cleanup = error
        row["hooks_installed"] = len(handles)
        row["hooks_removed"] = len(handles) - sum(
            e["phase"] == "oracle_hook_remove" for e in row["cleanup_errors"])
        if primary is None and first_cleanup is not None:
            row["first_error"] = error_row("oracle_hook_remove", first_cleanup)
            raise first_cleanup
    expected = dict(attempts)
    for mode in range(4):
        expected["encoders." + str(mode)] = 1
        expected["rates." + str(mode)] = 5
        expected["readouts." + str(mode)] = 21
    expected["initializer"], expected["actor"] = 1, 5
    if len(actual_logits) != 5 or attempts != expected or attempts != completed:
        raise RuntimeError("oracle_schedule")
    if digest(_model_binding(model, True)) != digest(binding):
        raise RuntimeError("oracle_parameter_mutation")
    oracle = seeds(costs.detach().tolist(),
                   [[actual_logits[node][batch].detach().tolist() for node in range(5)]
                    for batch in range(4)],
                   profile.mode, profile.kappa, profile.temperature)
    row["analytic_root_hex"] = float(oracle["mean_root"]).hex()
    cost_seed = torch.tensor(oracle["cost_seeds"], dtype=torch.float64)
    tensors, cotangents = [costs], [cost_seed]
    if profile.mode == "policy":
        for node in range(5):
            tensors.append(actual_logits[node])
            cotangents.append(torch.tensor(
                [oracle["actor_logits_seeds"][batch][node] for batch in range(4)],
                dtype=torch.float64))
    primary = None
    retained = {}
    try:
        row["oracle_backward_attempts"] += 1
        torch.autograd.backward(tensors, cotangents)
        row["oracle_backward_completed"] += 1
    except BaseException as error:
        primary = error
        row["first_error"] = error_row("oracle_backward", error)
        raise
    finally:
        retained, cleanup = retain_gradients(model, row)
        if primary is None and cleanup is not None:
            row["first_error"] = error_row("oracle_gradient_observation", cleanup)
            raise cleanup
    if digest(_model_binding(model, False)) != digest(binding):
        raise RuntimeError("oracle_parameter_changed_after_backward")
    row["rng_after_backward"] = rng_state()
    if row["rng_after_backward"]["sha256"] != before_rng["sha256"]:
        raise RuntimeError("oracle_rng_changed")
    row["numeric_parameters_after"] = numeric_parameters(model)
    return oracle, retained
