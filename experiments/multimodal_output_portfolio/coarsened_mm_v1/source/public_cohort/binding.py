"""Same-object original-body bindings; public inputs have no world argument."""
import json
import random
import numpy as np
import torch
from torch import nn

from experiments.multimodal_output_portfolio.initial_state_hcsn_20261228.model import InitialStatePortfolio
from .config import (DIMENSION, WIDTH, COHORTS, PARAMETERS, PARAMETER_TENSORS,
                     TEMPLATE_AMPLITUDE_HEX, TEMPLATE_SHA256, MODEL_ORDER)
from .io_bound import canonical, sha


def tensor_bytes(value, budget):
    if value.device.type != "cpu" or value.layout != torch.strided:
        raise ValueError("cpu_strided_required")
    budget.add("model_hash_bytes", value.numel() * value.element_size())
    return value.detach().contiguous().numpy().tobytes(order="C")


def tensor_pin(value, budget):
    raw = tensor_bytes(value, budget)
    return {"shape": list(value.shape), "dtype": str(value.dtype),
            "bytes": len(raw), "sha256": sha(raw)}


def rng_state():
    state = np.random.get_state()
    raw = {"python": random.getstate(),
           "numpy": [state[0], state[1].tolist(), int(state[2]), float(state[3]), float(state[4])],
           "torch_cpu_hex": torch.get_rng_state().numpy().tobytes().hex()}
    return {"sha256": sha(canonical(raw)), "state": raw}


def model_binding(model, budget, empty_grad=True):
    if type(model) is not InitialStatePortfolio or model.dimension != DIMENSION or model.width != WIDTH:
        raise ValueError("exact_original_model_profile")
    for key in ("_global_forward_hooks", "_global_forward_pre_hooks", "_global_backward_hooks", "_global_backward_pre_hooks"):
        if getattr(nn.modules.module, key):
            raise ValueError("foreign_global_hook")
    for key in ("encode", "refine", "decode", "log_policy", "enumerate", "costs", "run"):
        if getattr(getattr(model, key), "__func__", None) is not getattr(InitialStatePortfolio, key):
            raise ValueError("replaced_original_method")
    if model.state_features is not InitialStatePortfolio.state_features:
        raise ValueError("replaced_state_features")
    shapes = {"initializer": (WIDTH, 8 * WIDTH), "actor": (9 * WIDTH + 1, 5)}
    shapes.update({f"encoders.{m}": (DIMENSION, WIDTH) for m in range(4)})
    shapes.update({f"rates.{m}": (9 * WIDTH + 1, 2 * WIDTH) for m in range(4)})
    shapes.update({f"readouts.{m}": (2 * WIDTH, DIMENSION) for m in range(4)})
    linear = {name: value for name, value in model.named_modules() if type(value) is nn.Linear}
    if set(linear) != set(shapes):
        raise ValueError("linear_topology")
    modules = []
    for name, value in model.named_modules():
        if type(value) not in (InitialStatePortfolio, nn.ModuleList, nn.Linear):
            raise ValueError("foreign_module")
        if value.training or value._forward_hooks or value._forward_pre_hooks or value._backward_hooks or value._backward_pre_hooks:
            raise ValueError("foreign_hook_or_training_mode")
        modules.append((name, id(value), type(value).__qualname__))
    for name, value in linear.items():
        if ((value.in_features, value.out_features) != shapes[name]
                or getattr(value.forward, "__func__", None) is not nn.Linear.forward):
            raise ValueError("linear_operator")
    parameters = tuple(model.named_parameters())
    if len(parameters) != PARAMETER_TENSORS or sum(p.numel() for _, p in parameters) != PARAMETERS:
        raise ValueError("parameter_count")
    rows = []
    for name, value in parameters:
        if (value.device.type != "cpu" or value.dtype != torch.float64
                or not value.requires_grad or value._backward_hooks):
            raise ValueError("parameter_kind")
        if empty_grad and value.grad is not None:
            raise ValueError("preexisting_grad")
        if not bool(torch.isfinite(value).all()) or bool((value.abs() > 8).any()):
            raise ValueError("parameter_domain")
        rows.append({"name": name, "object_id": id(value), "version": value._version,
                     **tensor_pin(value, budget)})
    if tuple(model.named_buffers()):
        raise ValueError("foreign_buffer")
    return {"object_id": id(model), "modules": modules, "parameters": rows,
            "words": PARAMETERS, "tensors": PARAMETER_TENSORS}


def parameter_content_digest(binding):
    fields = ("name", "shape", "dtype", "bytes", "sha256")
    return sha(canonical([{key: row[key] for key in fields} for row in binding["parameters"]]))


def public_inputs(budget):
    """No data, bank, hidden target, split, context id or RNG is accepted."""
    amplitude = float.fromhex(TEMPLATE_AMPLITUDE_HEX)
    budget.add("template_materialized_words", DIMENSION)
    template = torch.tensor([amplitude if j % 2 == 0 else -amplitude
                             for j in range(DIMENSION)], dtype=torch.float64)
    raw = tensor_bytes(template, budget)
    if len(raw) != 6144 or sha(raw) != TEMPLATE_SHA256:
        raise ValueError("fixed_public_template_pin")
    budget.add("public_materialized_words", COHORTS * 4 * DIMENSION)
    features = torch.zeros((COHORTS, 4, DIMENSION), dtype=torch.float64)
    keys = []
    for mode in range(COHORTS):
        budget.add("public_template_copy_words", DIMENSION)
        features[mode, mode] = template
        payload = b"mode-only-v1\0" + MODEL_ORDER[mode].encode() + b"\0" + raw
        budget.add("public_root_hash_bytes", len(payload))
        keys.append(sha(payload))
    budget.add("mode_index_words", COHORTS)
    observed = torch.arange(COHORTS, dtype=torch.int64)
    return features, observed, keys


def copied_json(value):
    return json.loads(canonical(value))
