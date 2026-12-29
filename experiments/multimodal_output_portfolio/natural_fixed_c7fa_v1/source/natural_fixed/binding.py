"""Same-object CPU/f64 bindings for a new, explicitly wider research profile."""
import json
import random
import struct

import numpy as np
import torch
from torch import nn

from experiments.multimodal_output_portfolio.initial_state_hcsn_20261228.model import (
    DirectFeatures, InitialStatePortfolio,
)
from .config import (DIMENSION, WIDTH, DIRECT_WIDTH, MODEL_ORDER,
                     HCSN_PARAMETERS, DIRECT_PARAMETERS)
from .io_bound import canonical, sha


def tensor_bytes(value, budget):
    if value.device.type != "cpu" or value.layout != torch.strided:
        raise ValueError("cpu_strided_tensor_required")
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
    kind = "direct" if type(model) is DirectFeatures else "enum"
    if type(model) not in (DirectFeatures, InitialStatePortfolio) or model.dimension != DIMENSION:
        raise ValueError("exact_original_model_and_dimension_required")
    for name in ("_global_forward_hooks", "_global_forward_pre_hooks", "_global_backward_hooks", "_global_backward_pre_hooks"):
        if getattr(nn.modules.module, name):
            raise ValueError("foreign_global_hook")
    if kind == "enum":
        if model.width != WIDTH:
            raise ValueError("width")
        for name in ("encode", "refine", "decode", "log_policy", "enumerate", "costs", "run"):
            if getattr(getattr(model, name), "__func__", None) is not getattr(InitialStatePortfolio, name):
                raise ValueError("replaced_model_method")
        if model.state_features is not InitialStatePortfolio.state_features:
            raise ValueError("replaced_state_features")
        shapes = {"initializer": (WIDTH, 8 * WIDTH), "actor": (9 * WIDTH + 1, 5)}
        shapes.update({f"encoders.{m}": (DIMENSION, WIDTH) for m in range(4)})
        shapes.update({f"rates.{m}": (9 * WIDTH + 1, 2 * WIDTH) for m in range(4)})
        shapes.update({f"readouts.{m}": (2 * WIDTH, DIMENSION) for m in range(4)})
        tensors, words = 29, HCSN_PARAMETERS
    else:
        if getattr(model.forward, "__func__", None) is not DirectFeatures.forward:
            raise ValueError("replaced_direct_forward")
        shapes = {f"encoders.{m}": (DIMENSION, DIRECT_WIDTH) for m in range(4)}
        shapes["readout"] = (DIRECT_WIDTH, 4 * DIMENSION)
        tensors, words = 10, DIRECT_PARAMETERS
    linear = {name: module for name, module in model.named_modules() if type(module) is nn.Linear}
    if set(linear) != set(shapes):
        raise ValueError("linear_topology")
    modules = []
    for name, module in model.named_modules():
        if type(module) not in (type(model), nn.ModuleList, nn.Linear):
            raise ValueError("foreign_module")
        if (module.training or module._forward_hooks or module._forward_pre_hooks
                or module._backward_hooks or module._backward_pre_hooks):
            raise ValueError("foreign_hook_or_training_mode")
        modules.append((name, id(module), type(module).__qualname__))
    for name, module in linear.items():
        if ((module.in_features, module.out_features) != shapes[name]
                or getattr(module.forward, "__func__", None) is not nn.Linear.forward):
            raise ValueError("linear_operator")
    parameters = tuple(model.named_parameters())
    if len(parameters) != tensors or sum(value.numel() for _, value in parameters) != words:
        raise ValueError("exact_parameter_count")
    rows = []
    for name, value in parameters:
        if (value.device.type != "cpu" or value.dtype != torch.float64
                or not value.requires_grad or value._backward_hooks):
            raise ValueError("parameter_kind")
        if empty_grad and value.grad is not None:
            raise ValueError("preexisting_grad")
        if not bool(torch.isfinite(value).all()) or bool((value.abs() > 8.0).any()):
            raise ValueError("parameter_domain")
        rows.append({"name": name, "object_id": id(value), "version": value._version,
                     **tensor_pin(value, budget)})
    if tuple(model.named_buffers()):
        raise ValueError("foreign_buffer")
    return {"kind": kind, "object_id": id(model), "modules": modules, "parameters": rows,
            "words": words, "tensors": tensors}


def parameter_content_digest(binding):
    return sha(canonical([{key: row[key] for key in ("name", "shape", "dtype", "bytes", "sha256")}
                          for row in binding["parameters"]]))


def public_keys(features, observed, expected):
    result = []
    for i, mode in enumerate(observed.tolist()):
        raw = struct.pack("<768f", *features[i, mode].tolist())
        key = sha(MODEL_ORDER[mode].encode() + b"\0" + raw)
        if key != expected[i]:
            raise ValueError("observed_feature_identity")
        result.append(key)
    if len(set(result)) != len(result):
        raise ValueError("duplicate_within_training_microbatch")
    return result


def copied_json(value):
    return json.loads(canonical(value))
