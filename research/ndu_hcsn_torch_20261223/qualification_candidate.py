"""Ordinary Torch autograd calls; no alternate implementation of the candidate."""
import numpy as np
from qualification_reference import BODY_NAMES
from qualification_records import arrays_identity


def tensor_array(value):
    if value is None:
        raise ValueError("A requested first-order Torch gradient is missing")
    return np.array(value.detach().cpu().numpy(), order="C", copy=True)


def module_values(module):
    return {name: tensor_array(getattr(module, name)) for name in BODY_NAMES}


def make(context, hidden, body, dtype, steps, train_body=True, noncontiguous=False):
    torch = context.torch
    tdtype = getattr(torch, dtype)
    module = context.phase.PhaseInitial(context.candidate, body, steps=steps,
                                        dtype=tdtype, train_body=train_body)
    if noncontiguous:
        wide = torch.zeros((len(hidden), 32), dtype=tdtype)
        wide[:, ::2].copy_(torch.tensor(np.array(hidden, copy=True), dtype=tdtype))
        h = wide[:, ::2].detach().requires_grad_(True)
    else:
        h = torch.tensor(np.array(hidden, copy=True), dtype=tdtype, requires_grad=True)
    return module, h


def gradient_arrays(hidden_bar, parameter_bars):
    result = dict(hidden_grad=tensor_array(hidden_bar))
    result.update({name+"_grad": tensor_array(value)
                   for name, value in zip(BODY_NAMES, parameter_bars)})
    return result


def evaluate(context, hidden, body, dtype, steps, seed, noncontiguous=False, capture=None):
    observed = {} if capture is None else capture
    module, h = make(context, hidden, body, dtype, steps,
                     noncontiguous=noncontiguous)
    before = dict(hidden=tensor_array(h), **module_values(module))
    y = module(h)
    observed["latent"] = tensor_array(y)
    seed_tensor = context.torch.tensor(np.array(seed, copy=True), dtype=getattr(context.torch, dtype))
    parameters = tuple(getattr(module, name) for name in BODY_NAMES)
    bars = context.torch.autograd.grad(y, (h, *parameters), seed_tensor,
                                      allow_unused=False, create_graph=False)
    observed.update(gradient_arrays(bars[0], bars[1:]))
    after = dict(hidden=tensor_array(h), **module_values(module))
    if arrays_identity(before) != arrays_identity(after):
        raise AssertionError("Valid Torch forward/backward mutated inputs or parameters")
    if any(not np.isfinite(value).all() for value in observed.values()):
        raise ArithmeticError("Nonfinite Torch output or first derivative")
    return observed, dict(inputs_unchanged=True, storage_dtype=dtype,
                          hidden_contiguous=h.is_contiguous(), hidden_stride=list(h.stride()),
                          all_requested_gradients_present=True,
                          parameter_requires_grad=[p.requires_grad for p in parameters])
