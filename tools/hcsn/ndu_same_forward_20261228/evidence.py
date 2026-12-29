"""Bounded read-only identities and progress for a float research attempt."""
from dataclasses import asdict, dataclass, field
import hashlib
import json
import random

import numpy as np
import torch

MAX_PARAMETER_WORDS = 100_000
MAX_INPUT_WORDS = 16 * 16 * 9


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def tensor_pin(value):
    if value.device.type != "cpu" or value.layout != torch.strided:
        raise ValueError("cpu_strided_tensor_required")
    raw = value.detach().contiguous().numpy().tobytes(order="C")
    return {"shape": list(value.shape), "dtype": str(value.dtype),
            "device": str(value.device), "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest()}


def rng_state():
    py = random.getstate()
    np_state = np.random.get_state()
    state = {
        "python": py,
        "numpy": [np_state[0], np_state[1].tolist(), int(np_state[2]),
                  int(np_state[3]), float(np_state[4])],
        "torch_cpu_hex": torch.get_rng_state().numpy().tobytes().hex(),
    }
    return {"sha256": digest(state), "state": state}


def observe_case_model_work(result, row, summary):
    """Keep the case's primary exception when its final snapshot also fails."""
    try:
        result["model_work"] = summary()
    except BaseException as cleanup:
        observed = {"phase": "case_model_observation", "case": row["label"],
                    "type": type(cleanup).__name__, "message": str(cleanup)[:1024]}
        result["cleanup_errors"].append(observed)
        row["complete"] = False
        if row["first_error"] is None:
            row["first_error"] = dict(observed)
            raise


def parameter_binding(model, require_empty_grad=False):
    params = tuple(model.named_parameters())
    if (not params or len(params) > 64
            or sum(p.numel() for _, p in params) > MAX_PARAMETER_WORDS):
        raise ValueError("parameter_cap")
    rows = []
    for name, parameter in params:
        if (parameter.device.type != "cpu"
                or parameter.dtype not in (torch.float32, torch.float64)
                or not parameter.requires_grad):
            raise ValueError("cpu_float_trainable_parameter_required")
        if parameter._backward_hooks:
            raise ValueError("foreign_parameter_hooks")
        if require_empty_grad and parameter.grad is not None:
            raise ValueError("preexisting_gradient")
        if not bool(torch.isfinite(parameter).all()):
            raise ValueError("nonfinite_parameter")
        rows.append({"name": name, "object_id": id(parameter),
                     "version": parameter._version,
                     "requires_grad": parameter.requires_grad,
                     **tensor_pin(parameter)})
    named_buffers = tuple(model.named_buffers())
    if (len(named_buffers) > 64
            or sum(v.numel() for _, v in named_buffers) > MAX_PARAMETER_WORDS):
        raise ValueError("buffer_cap")
    buffers = [{"name": name, "object_id": id(value),
                "version": value._version, **tensor_pin(value)}
               for name, value in named_buffers]
    profile = {"arm": model.arm, "object_id": id(model),
               "config": asdict(model.body.config),
               "modules": [(name, id(module), type(module).__module__,
                            type(module).__qualname__, module.training)
                           for name, module in model.named_modules()]}
    return {"parameters": rows, "buffers": buffers, "profile": profile,
            "sha256": digest({"parameters": rows, "buffers": buffers,
                              "profile": profile})}


@dataclass
class Progress:
    stage: str = "NEW"
    first_error: dict | None = None
    cleanup_errors: list = field(default_factory=list)
    rejected_calls: list = field(default_factory=list)
    rejected_call_count: int = 0
    forward_attempts: int = 0
    forward_completed: int = 0
    head_hook_calls: int = 0
    hook_removed: bool = False
    prepared_nodes: list = field(default_factory=list)
    node_attempts: int = 0
    node_observations: list = field(default_factory=list)
    backward_attempts: int = 0
    backward_completed: int = 0
    gradient_prefix: list = field(default_factory=list)
    rng_observations: list = field(default_factory=list)

    def fail(self, phase, error):
        if self.first_error is None:
            self.first_error = {"phase": phase, "type": type(error).__name__,
                                "message": str(error)[:1024]}
        self.stage = "FAILED"

    def enter(self, expected, phase):
        if self.stage != expected:
            self.rejected_call_count += 1
            if len(self.rejected_calls) < 32:
                self.rejected_calls.append({"requested": phase, "actual": self.stage})
            raise RuntimeError("attempt_state_reject")
        self.stage = phase

    def snapshot(self):
        # No tensors or mutable private graph are exported through this report.
        return json.loads(canonical(asdict(self)))
