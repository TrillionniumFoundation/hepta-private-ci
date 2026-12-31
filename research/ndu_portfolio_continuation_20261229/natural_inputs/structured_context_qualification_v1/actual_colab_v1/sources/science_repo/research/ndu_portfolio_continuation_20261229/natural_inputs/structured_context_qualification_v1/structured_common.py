"""Shared tensor-level checks; these functions run only in the frozen qualification."""
import math
import torch
from model_data import group
from qualified_context_io import norm, tensor_digest
from structured_context_stream import ContextStream
from structured_cases import CLOSE_ATOL, CLOSE_RTOL, PROFILE
from structured_io import generation

def finite(value):
    return bool(torch.isfinite(value).all())

def close_record(actual, expected, atol=CLOSE_ATOL, rtol=CLOSE_RTOL):
    same_schema = (actual.shape == expected.shape and actual.dtype == expected.dtype
                   and actual.device == expected.device)
    good = same_schema and finite(actual) and finite(expected)
    difference = actual.detach()-expected.detach() if same_schema else None
    return dict(shape=list(actual.shape), dtype=str(actual.dtype), same_schema=same_schema,
        finite=good, max_absolute_error=float(difference.abs().max()) if good else None,
        l2_difference=norm(difference) if good else None,
        actual_l2=norm(actual), reference_l2=norm(expected),
        atol=atol, rtol=rtol, passed=bool(good and torch.allclose(actual,expected,atol=atol,rtol=rtol)))

def flat_states(states):
    return [value for pair in states for value in pair]

def state_tensor(states):
    return torch.stack([value.detach() for value in flat_states(states)])

def state_record(states):
    return dict(slot_state_sha256=tensor_digest(state_tensor(states)),
                state_elements=sum(v.numel() for v in flat_states(states)))

def loss_for(kind, output, target, lengths):
    if kind == "image":
        return (output-target).square().mean()
    mask = torch.arange(4096)[None,:] < lengths[:,None]
    return ((output-target).square()*mask).sum()/mask.sum()

def new_stream(ev, kind, label, model, head, source_sha):
    digest, declaration = generation(model,head,kind,source_sha)
    stream = ContextStream(model,head,kind,digest)
    ev.episode(kind,label,stream)
    ev.live["last_generation"] = declaration
    return stream

def active_named(model):
    return [(name,value) for name,value in model.named_parameters() if value.requires_grad]

def group_comparison(actual, expected):
    if set(actual) != set(expected):
        raise ValueError("gradient names must agree")
    tensors, groups = {}, {}
    for name in actual:
        tensors[name] = close_record(actual[name],expected[name])
    for key in ("input_encoder","recurrent_or_mlp_body","output_decoder"):
        names = [name for name in actual if group(name) == key]
        if not names:
            raise ValueError("three nonempty original gradient groups")
        difference = torch.cat([(actual[n]-expected[n]).detach().reshape(-1) for n in names])
        groups[key] = dict(names=names, parameters=sum(actual[n].numel() for n in names),
            max_absolute_error=float(difference.abs().max()) if finite(difference) else None,
            l2_difference=norm(difference), passed=all(tensors[n]["passed"] for n in names))
    return dict(tensors=tensors, groups=groups, passed=all(v["passed"] for v in tensors.values()))

def checked_row(kind, loaded_batch):
    value, target, lengths = loaded_batch
    value = value[0:1].detach().clone().requires_grad_(True)
    target = target[0:1].detach().clone()
    lengths = None if lengths is None else lengths[0:1].detach().clone()
    if kind == "speech" and int(lengths[0]) != PROFILE[kind]["valid_samples"]:
        raise ValueError("predeclared first speech row")
    return value,target,lengths
