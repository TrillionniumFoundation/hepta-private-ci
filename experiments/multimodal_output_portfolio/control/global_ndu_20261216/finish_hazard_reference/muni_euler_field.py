"""Frozen MUNI feature field: explicit inputs, paid CFG query, no asset loading."""
from dataclasses import dataclass
import hashlib
import json
import time

import torch


MUNI_CODE = "581bcab7921f2046342c294dc4559c806d5e301c"
FLOW_BLOB = "1a159225ca2c8322f024a24d00e5d55afc52e662"
MLP_BLOB = "78250faa1392b28dc4f49c034592a083459ddccb"
MUNI_CHECKPOINT = "067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523"
WIDTH = 768


def digest(value):
    flat = value.detach().reshape(-1)
    h = hashlib.sha256()
    for start in range(0, flat.numel(), 262144):
        raw = flat[start:start + 262144].contiguous().cpu()
        h.update(raw.view(torch.uint8).numpy().tobytes())
    return h.hexdigest()


def checked_hash(value, length=64):
    if (type(value) is not str or len(value) != length
            or any(c not in "0123456789abcdef" for c in value)):
        raise ValueError("expected a lowercase hexadecimal digest")
    return value


def tensor(value, shape, device=None):
    if (not isinstance(value, torch.Tensor) or value.dtype != torch.float32
            or value.device.type not in ("cpu", "cuda") or value.requires_grad
            or tuple(value.shape) != tuple(shape)
            or (device is not None and value.device != device)
            or not bool(torch.isfinite(value).all())):
        raise ValueError("finite detached F32 tensor with declared shape/device required")
    return value


def precision(device):
    flags = {"cpu_autocast": torch.is_autocast_enabled("cpu"),
             "cuda_autocast": torch.is_autocast_enabled("cuda"),
             "matmul_tf32": bool(torch.backends.cuda.matmul.allow_tf32),
             "cudnn_tf32": bool(torch.backends.cudnn.allow_tf32),
             "matmul_precision": torch.get_float32_matmul_precision(),
             "mkldnn_matmul_precision": torch.backends.mkldnn.matmul.fp32_precision}
    if flags["cpu_autocast"] or flags["cuda_autocast"]:
        raise ValueError("autocast is outside this F32 profile")
    if flags["matmul_precision"] != "highest":
        raise ValueError("all admitted devices require highest F32 matmul precision")
    if device.type == "cpu" and flags["mkldnn_matmul_precision"] != "ieee":
        raise ValueError("CPU MKLDNN matmul must explicitly use IEEE F32")
    if device.type == "cuda" and (flags["matmul_tf32"] or flags["cudnn_tf32"]):
        raise ValueError("CUDA TF32/reduced matmul precision is outside this profile")
    return flags


def state_records(model):
    if (not isinstance(model, torch.nn.Module)
            or any(m.training for m in model.modules())
            or any(p.requires_grad or p.grad is not None for p in model.parameters())):
        raise ValueError("field must already be eval, frozen, and have no gradients")
    rows = {}
    for name, value in model.state_dict().items():
        if not isinstance(value, torch.Tensor):
            raise ValueError("only tensor model state is supported")
        tensor(value, value.shape)
        if not value.is_contiguous():
            raise ValueError("model state must be contiguous")
        rows[name] = {"shape": list(value.shape), "dtype": str(value.dtype),
                      "sha256": digest(value)}
    if not rows:
        raise ValueError("an externally bound model state is required")
    return rows


@dataclass(frozen=True)
class Observation:
    state: torch.Tensor
    context: torch.Tensor
    prefix_index: int
    path_time: float
    remaining_after_reserve: int


class FieldSession:
    """One bounded input batch; caller authenticates the external admission manifest."""

    def __init__(self, model, expected_state, provenance, initial, context, mean, std,
                 input_pins, steps, scope):
        self.started = time.perf_counter()
        if type(steps) is not int or not 1 <= steps <= 64:
            raise ValueError("steps must be an integer in [1,64]")
        if scope not in ("online", "offline_bank"):
            raise ValueError("scope must be online or offline_bank")
        if (not isinstance(initial, torch.Tensor) or initial.ndim != 3
                or not 1 <= initial.shape[0] <= 64):
            raise ValueError("batch size must be in [1,64]")
        batch, device = initial.shape[0], initial.device
        if scope == "online" and batch != 1:
            raise ValueError("online execution requires batch one")
        tensor(initial, (batch, 1, WIDTH))
        if (not isinstance(context, torch.Tensor)
                or tuple(context.shape) not in ((batch, WIDTH), (batch, 1, WIDTH))):
            raise ValueError("context must have one 768-coordinate condition per input")
        tensor(context, context.shape, device)
        tensor(mean, (WIDTH,), device)
        tensor(std, (WIDTH,), device)
        if not bool((std > 0).all()):
            raise ValueError("image standard deviations must be positive")
        precision_at_start = precision(device)
        if (type(provenance) is not dict
                or set(provenance) != {"mode", "admission_sha256", "model_blob",
                                      "checkpoint_sha256"}):
            raise ValueError("complete external model provenance required")
        checked_hash(provenance["admission_sha256"])
        checked_hash(provenance["model_blob"], 40)
        checked_hash(provenance["checkpoint_sha256"])
        if provenance["mode"] not in ("muni_loaded", "engineering_probe"):
            raise ValueError("unrecognized model provenance mode")
        if provenance["mode"] == "muni_loaded":
            if (provenance["model_blob"] != MLP_BLOB
                    or provenance["checkpoint_sha256"] != MUNI_CHECKPOINT
                    or type(model).__name__ != "MLPFlowDenoiser"
                    or sum(p.numel() for p in model.parameters()) != 69275136):
                raise ValueError("pinned released MUNI image decoder identity required")
        if (getattr(model, "token_dim", None) != WIDTH
                or getattr(model, "num_classes", None) != 1
                or not getattr(model, "has_context", False)):
            raise ValueError("one-class context-conditioned feature field required")
        current = state_records(model)
        if current != expected_state:
            raise ValueError("full model state differs from external bindings")
        if any(v.device != device for v in model.state_dict().values()):
            raise ValueError("field and inputs must share one device")
        if provenance["mode"] == "muni_loaded" and len(current) != 75:
            raise ValueError("released image decoder must bind all 75 state tensors")
        inputs = {"initial": initial, "context": context, "mean": mean, "std": std}
        if type(input_pins) is not dict or set(input_pins) != set(inputs) | {"manifest"}:
            raise ValueError("complete external input pins required")
        for name, value in inputs.items():
            if digest(value) != checked_hash(input_pins[name]):
                raise ValueError("input identity mismatch: " + name)
        checked_hash(input_pins["manifest"])
        self.model, self.expected = model, json.loads(json.dumps(expected_state))
        self.original_inputs, self.input_pins = inputs, dict(input_pins)
        self.initial, self.context, self.mean, self.std = [
            v.detach().clone().contiguous() for v in inputs.values()]
        self.steps, self.batch, self.device = steps, batch, device
        self.grid = torch.linspace(0, 1, steps + 1, device=device, dtype=torch.float32)
        self.grid_pos = torch.zeros((1, 2), device=device, dtype=torch.float32)
        self.labels = torch.zeros(batch, device=device, dtype=torch.long)
        self.cpu_rng = torch.random.get_rng_state().clone()
        self.device_rng = torch.cuda.get_rng_state(device).clone() if device.type == "cuda" else None
        self.closed = False
        self.report = {
            "schema": "hepta.muni-finish-field.v1", "status": "open", "scope": scope,
            "model_provenance": dict(provenance), "model_state": current,
            "input_pins": dict(input_pins), "input_shapes": {k: list(v.shape) for k, v in inputs.items()},
            "profile": {"muni_code": MUNI_CODE, "flow_blob": FLOW_BLOB, "noise_scale": 1,
                        "prediction": "v", "cfg": 4, "rescale": 0, "method": "euler",
                        "schedule": "linear", "dtype": "torch.float32", "device": str(device)},
            "grid": self.grid.cpu().tolist(), "batch": batch,
            "actual": {k: 0 for k in ("field_started", "field_completed", "backbone_started",
                "backbone_returned", "backbone_sample_started", "backbone_sample_returned",
                "euler_updates", "euler_sample_updates", "output_transforms",
                "output_sample_transforms", "policy_callbacks")},
            "backbone_calls": [], "updates": [], "integrity_errors": [],
            "initial_encoder_executed_here": False, "scorer_called_here": False,
            "torch_version": torch.__version__,
            "precision_at_start": precision_at_start,
            "audit_scope": "boundary checks; hashes/clones/validation included in elapsed wall time",
            "training": False, "natural_quality_established": False}

    def observe(self, state, index, remaining):
        if self.closed:
            raise ValueError("closed field session")
        tensor(state, (self.batch, 1, WIDTH), self.device)
        if type(index) is not int or not 0 <= index <= self.steps:
            raise ValueError("prefix index is outside the fixed grid")
        if type(remaining) is not int or not 0 <= remaining <= 2**53:
            raise ValueError("remaining budget must be an exact supported integer")
        return Observation(state.detach().clone(), self.context.clone(), index,
                           float(self.grid[index]), remaining)

    def validate_query(self, state, index):
        if self.closed:
            raise ValueError("closed field session")
        tensor(state, (self.batch, 1, WIDTH), self.device)
        if type(index) is not int or not 0 <= index <= self.steps:
            raise ValueError("prefix index is outside the fixed grid")
        precision(self.device)

    def query(self, state, index):
        self.validate_query(state, index)
        state = state.detach().clone()
        if index == self.steps:
            return PaidField(self, state, index, None)
        count = self.report["actual"]
        count["field_started"] += 1
        u = self.grid[index].expand(self.batch)
        scale = u + (1 - u)
        raw, time_input = state * scale[:, None, None], u / scale
        values = []
        with torch.no_grad():
            for role, context in (("conditional", self.context), ("unconditional", None)):
                precision(self.device)
                arguments = [raw, self.grid_pos, time_input, self.labels]
                watched = arguments + ([] if context is None else [context])
                before = [digest(x) for x in watched]
                row = {"field": count["field_started"], "index": index, "role": role,
                       "status": "started", "raw_sha256": before[0], "time": time_input.cpu().tolist(),
                       "labels": self.labels.cpu().tolist(),
                       "context_sha256": None if context is None else before[-1]}
                self.report["backbone_calls"].append(row)
                count["backbone_started"] += 1
                count["backbone_sample_started"] += self.batch
                output = self.model(*arguments, context=context)
                count["backbone_returned"] += 1
                count["backbone_sample_returned"] += self.batch
                row["status"] = "returned"
                precision(self.device)
                tensor(output, state.shape, self.device)
                if before != [digest(x) for x in watched]:
                    raise ValueError("field mutated its supplied inputs")
                row.update(status="validated", output_sha256=digest(output))
                values.append(output.detach().clone())
            velocity = values[1] + 4 * (values[0] - values[1])
            tensor(velocity, state.shape, self.device)
        count["field_completed"] += 1
        return PaidField(self, state, index, velocity)

    def transform(self, state):
        precision(self.device)
        if self.closed:
            raise ValueError("closed field session")
        tensor(state, (self.batch, 1, WIDTH), self.device)
        self.report["actual"]["output_transforms"] += 1
        self.report["actual"]["output_sample_transforms"] += self.batch
        with torch.no_grad():
            output = state.squeeze(1) * self.std + self.mean
        tensor(output, (self.batch, WIDTH), self.device)
        return output

    def seal(self):
        if self.closed:
            raise ValueError("session already sealed")
        self.closed = True
        errors = self.report["integrity_errors"]
        try:
            self.report["precision_at_seal"] = precision(self.device)
        except Exception as exc:
            errors.append("precision: " + str(exc))
        try:
            if state_records(self.model) != self.expected:
                errors.append("model state changed")
            if any(v.device != self.device for v in self.model.state_dict().values()):
                errors.append("model device changed")
        except Exception as exc:
            errors.append("model binding: " + str(exc))
        for name, value in self.original_inputs.items():
            try:
                tensor(value, self.report["input_shapes"][name], self.device)
                if digest(value) != self.input_pins[name]:
                    errors.append("original input changed: " + name)
            except Exception as exc:
                errors.append("original input domain: " + name + ": " + str(exc))
        for name in ("initial", "context", "mean", "std"):
            if digest(getattr(self, name)) != self.input_pins[name]:
                errors.append("owned input changed: " + name)
        if not torch.equal(torch.random.get_rng_state(), self.cpu_rng):
            errors.append("global CPU RNG changed")
        if self.device_rng is not None and not torch.equal(torch.cuda.get_rng_state(self.device), self.device_rng):
            errors.append("device RNG changed")
        self.report["integrity_passed"] = not errors
        self.report["elapsed_wall_seconds"] = time.perf_counter() - self.started
        if errors:
            raise ValueError("; ".join(errors))


class PaidField:
    """One velocity evaluation, with cached Euler algebra for each requested endpoint."""

    def __init__(self, session, state, index, velocity):
        self.session, self.state, self.index, self.velocity = session, state, index, velocity
        self.cache = {}

    def at(self, destination):
        s = self.session
        if s.closed or destination not in ("next", "finish"):
            raise ValueError("open session and next/finish destination required")
        precision(s.device)
        target = min(self.index + 1, s.steps) if destination == "next" else s.steps
        if target not in self.cache:
            if self.velocity is None:
                value = self.state.clone()
            else:
                u, v = s.grid[self.index], s.grid[target]
                dt = v / (v + (1 - v)) - u / (u + (1 - u))
                with torch.no_grad():
                    value = self.state + dt * self.velocity
                s.report["actual"]["euler_updates"] += 1
                s.report["actual"]["euler_sample_updates"] += s.batch
                tensor(value, self.state.shape, s.device)
                s.report["updates"].append({"from": self.index, "to": target,
                                             "state_sha256": digest(value)})
            self.cache[target] = value
        return self.cache[target].clone()
