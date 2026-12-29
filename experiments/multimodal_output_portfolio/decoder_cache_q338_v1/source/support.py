"""Bounded observations for the original-versus-cache numerical qualifier."""
import hashlib
import math
import time
import torch

START = time.monotonic()
LIMITS = {
    "initializations_attempted": 4, "initializations_completed": 4,
    "forwards_attempted": 12, "forwards_completed": 12,
    "backwards_attempted": 12, "backwards_completed": 12,
    "linear_calls": 1056, "forward_weight_macs": 101831136,
    "forward_bias_adds": 4040160,
    "backward_weight_mac_reserve": 203662272,
    "tensor_hash_bytes": 134217728, "comparison_cells": 8388608,
}
COUNTS = {key: 0 for key in LIMITS}


def deadline():
    if time.monotonic() - START >= 120:
        raise TimeoutError("qualifier absolute 120-second deadline")


def charge(key, value=1):
    if not isinstance(value, int) or value < 0:
        raise ValueError("invalid work increment")
    COUNTS[key] += value
    if COUNTS[key] > LIMITS[key]:
        raise RuntimeError("work cap: " + key)
    deadline()


def tensor_pin(tensor):
    deadline()
    value = tensor.detach().contiguous().cpu()
    charge("tensor_hash_bytes", value.numel() * value.element_size())
    raw = value.numpy().tobytes(order="C")
    return {"shape": list(value.shape), "dtype": str(value.dtype),
            "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def parameter_pins(model):
    return {name: tensor_pin(value) for name, value in model.named_parameters()}


def require(condition, name, records):
    records.append({"name": name, "pass": bool(condition)})
    if not condition:
        raise AssertionError(name)


def comparison(left, right, name, records, *, atol=2e-12, rtol=2e-11):
    deadline()
    if left.shape != right.shape or left.dtype != right.dtype:
        raise AssertionError(name + " shape or dtype")
    charge("comparison_cells", left.numel())
    finite = bool(torch.isfinite(left).all() and torch.isfinite(right).all())
    delta = (left - right).abs()
    bound = atol + rtol * torch.maximum(left.abs(), right.abs())
    passed = finite and bool((delta <= bound).all())
    record = {"name": name, "pass": passed, "shape": list(left.shape),
              "finite": finite, "atol": atol, "rtol": rtol,
              "max_absolute_error": float(delta.max()) if bool(torch.isfinite(delta).all()) else None,
              "max_absolute_reference": float(left.abs().max()) if bool(torch.isfinite(left).all()) else None,
              "left": tensor_pin(left), "right": tensor_pin(right)}
    records.append(record)
    if not passed:
        raise AssertionError(name + " numerical tolerance")


class LinearObserver:
    def __init__(self, model):
        self.handles = []
        self.calls = []
        self.logits = []
        self.weight_macs = 0
        self.bias_adds = 0
        self.model = model

    def attach(self):
        for name, module in self.model.named_modules():
            if not isinstance(module, torch.nn.Linear):
                continue

            def observe(layer, inputs, output, name=name):
                deadline()
                rows = inputs[0].numel() // layer.in_features
                macs = rows * layer.in_features * layer.out_features
                adds = rows * layer.out_features if layer.bias is not None else 0
                charge("linear_calls")
                charge("forward_weight_macs", macs)
                charge("forward_bias_adds", adds)
                self.weight_macs += macs
                self.bias_adds += adds
                self.calls.append({"name": name, "rows": rows,
                    "in_features": layer.in_features, "out_features": layer.out_features,
                    "weight_macs": macs, "bias_adds": adds})
                if name == "actor":
                    self.logits.append(output)

            self.handles.append(module.register_forward_hook(observe))
        return self

    def close(self):
        errors = []
        for handle in self.handles:
            try:
                handle.remove()
            except BaseException as error:
                errors.append({"handle_id": str(getattr(handle, "id", "unknown")),
                               "type": type(error).__name__, "message": str(error)})
        self.handles.clear()
        return errors


def objective(predictions, paths, logits, target, observed, arm):
    if len(logits) != 5:
        raise AssertionError("five retained actor calls")
    logs = tuple(value.log_softmax(-1) for value in logits)
    rebuilt = [logs[0][:, 0]]
    rebuilt += [logs[0][:, a + 1] + logs[a + 1][:, 0] for a in range(4)]
    rebuilt += [logs[0][:, a + 1] + logs[a + 1][:, b + 1]
                for a in range(4) for b in range(4)]
    if not torch.equal(torch.stack(rebuilt, 1), paths):
        raise AssertionError("actual original path law")
    hidden = 1 - torch.nn.functional.one_hot(observed, 4).to(target.dtype)
    errors = ((predictions - target[:, None]).square().mean(-1)
              * hidden[:, None]).sum(-1) / 3
    scaled = 768 * errors
    steps = torch.tensor([0] + [1] * 4 + [2] * 16, dtype=target.dtype)
    terminal = -scaled / (1 + scaled) - steps / 64
    if arm == "fixed_mu":
        return terminal.mean()
    kappa = 1 / 16 if arm == "ndu" else 0.0
    growth = math.exp(kappa)
    values = {i: terminal[:, i] for i in range(5, 21)}
    for i in (4, 3, 2, 1, 0):
        deadline()
        children = range(1, 5) if i == 0 else range(5 + 4 * (i - 1), 9 + 4 * (i - 1))
        continuation = [4 * growth * values[j] / (4 + (1 - growth) * values[j])
                        for j in children]
        values[i] = (logs[i].exp() * torch.stack([terminal[:, i]] + continuation, -1)).sum(-1)
    return values[0].mean()
