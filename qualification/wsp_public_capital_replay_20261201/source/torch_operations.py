"""Torch operations for one fixed public stored edit; imported only after admission."""
import ctypes
import hashlib
import io
import json
import math
import sys


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def tensor_pin(tensor, torch, allowed=None):
    """Hash literal contiguous CPU bytes, without NumPy or a numerical reduction."""
    allowed = (torch.float32, torch.int64) if allowed is None else allowed
    if sys.byteorder != "little" or tensor.dtype not in allowed:
        raise ValueError("little-endian declared tensor storage required")
    host = tensor.detach().to(device="cpu", copy=True).contiguous()
    size = host.numel() * host.element_size()
    digest = hashlib.sha256()
    for offset in range(0, size, 1 << 20):
        digest.update(ctypes.string_at(host.data_ptr() + offset, min(1 << 20, size - offset)))
    return {"dtype": str(host.dtype), "shape": list(host.shape), "bytes": size,
            "sha256": digest.hexdigest()}


def parameter_pins(model, torch, check):
    result = {}
    for name, p in sorted(model.named_parameters()):
        check()
        if p.dtype != torch.float32 or p.requires_grad:
            raise ValueError("all parameters must be FP32 with gradients disabled")
        result[name] = tensor_pin(p, torch)
    return result


def buffer_pins(model, torch, check):
    """Registered buffers only, including rotary frequencies; no dynamic-state claim."""
    allowed = (torch.float32, torch.float64, torch.int64, torch.int32,
               torch.int16, torch.int8, torch.uint8, torch.bool)
    result = {}
    for name, value in sorted(model.named_buffers()):
        check()
        if (value.requires_grad or value.dtype not in allowed
                or (value.is_floating_point() and not bool(torch.isfinite(value).all()))):
            raise ValueError("undeclared/nonfinite registered buffer")
        result[name] = tensor_pin(value, torch, allowed)
    return result


def load_delta(raw, torch, contract, author_run):
    # This is the only pickle reader. No unsafe fallback or allowlisted globals.
    value = torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True)
    if (type(value) is not dict or set(value) != {"lm", "delta", "stats"}
            or value["lm"] != "Qwen/Qwen2.5-0.5B"
            or type(value["delta"]) is not dict or set(value["delta"]) != set(contract.NAMES)
            or value["stats"] != author_run["delta_stats"]):
        raise ValueError("stored delta outer identity")
    result, pins = {}, {}
    for name, d in value["delta"].items():
        if type(d) is not dict or set(d) != {"idx", "val", "shape"}:
            raise ValueError("only original sparse vectors are admitted")
        idx, val = d["idx"], d["val"]
        if (type(idx) is not torch.Tensor or type(val) is not torch.Tensor
                or idx.device.type != "cpu" or val.device.type != "cpu"
                or idx.dtype != torch.int64 or val.dtype != torch.float32
                or tuple(idx.shape) != (896,) or tuple(val.shape) != (896,)
                or not idx.is_contiguous() or not val.is_contiguous()
                or not bool(torch.isfinite(val).all()) or not bool((val != 0).all())):
            raise ValueError("three finite, nonzero, contiguous 896-element vectors required")
        contract.validate_descriptor(name, d["shape"], idx.tolist())
        result[name] = {"idx": idx, "val": val, "shape": tuple(d["shape"])}
        pins[name] = {"indices": tensor_pin(idx, torch), "values": tensor_pin(val, torch),
                      "shape": list(d["shape"])}
    return result, pins


class FixedEdit:
    """Snapshots only 2688 original words; every restoration hashes all parameters."""
    def __init__(self, model, torch, contract, common, delta, check, cleanup_check):
        self.model, self.torch, self.contract, self.common = model, torch, contract, common
        self.delta, self.check, self.cleanup_check = delta, check, cleanup_check
        self.parameters = dict(model.named_parameters())
        self.original = {}
        self.parameter_hash_passes = 0
        self.buffer_hash_passes = 0
        self.delta_words_submitted = 0
        self.delta_words_api_returned = 0
        self.restore_copy_words_submitted = 0
        self.restore_copy_words_api_returned = 0
        self.last_apply = None
        self.initial = parameter_pins(model, torch, check)
        self.parameter_hash_passes += 1
        self.initial_buffers = buffer_pins(model, torch, check)
        self.buffer_hash_passes += 1
        for name in contract.NAMES:
            p = self.parameters[name]
            if tuple(p.shape) != contract.SHAPES[name] or not p.is_contiguous():
                raise ValueError("model parameter shape/storage mismatch")
            self.original[name] = p.detach().view(-1).index_select(
                0, delta[name]["idx"].to(p.device)).to(device="cpu", copy=True)
        self.initial_sha256 = hashlib.sha256(canonical(self.initial)).hexdigest()
        self.initial_buffer_sha256 = hashlib.sha256(canonical(self.initial_buffers)).hexdigest()

    def apply(self, arm):
        self.last_apply = None
        names = self.contract.selected_names(arm)
        selected = {name: d for name, d in self.delta.items() if name in names}
        # Original author addition semantics on the actual FP32 model device.
        # A failure may have partially written these parameters; caller restores all three.
        self.delta_words_submitted += 896 * len(selected)
        self.common.apply_delta(self.model, selected)
        self.delta_words_api_returned += 896 * len(selected)
        after = parameter_pins(self.model, self.torch, self.check)
        self.parameter_hash_passes += 1
        buffers = buffer_pins(self.model, self.torch, self.check)
        self.buffer_hash_passes += 1
        self.last_apply = {"parameters": after, "registered_buffers": buffers,
                           "registered_buffers_unchanged": buffers == self.initial_buffers}
        if set(after) != set(self.initial):
            raise ValueError("parameter enumeration changed")
        changed = {name for name in after if after[name] != self.initial[name]}
        if changed != set(names) or buffers != self.initial_buffers:
            raise ValueError("changed parameter set differs from the declared arm")
        return self.last_apply

    def restore(self):
        # Copy saved words, never subtract the delta: FP32 addition need not invert.
        with self.torch.no_grad():
            for name in self.contract.NAMES:
                p = self.parameters[name]
                self.restore_copy_words_submitted += 896
                p.view(-1)[self.delta[name]["idx"].to(p.device)] = self.original[name].to(p.device)
                self.restore_copy_words_api_returned += 896
        self.torch.cuda.synchronize(0)
        after = parameter_pins(self.model, self.torch, self.cleanup_check)
        self.parameter_hash_passes += 1
        buffers = buffer_pins(self.model, self.torch, self.cleanup_check)
        self.buffer_hash_passes += 1
        same = after == self.initial
        buffer_same = buffers == self.initial_buffers
        return {"verified": same and buffer_same, "parameters": after,
                "parameters_restored": same, "registered_buffers": buffers,
                "registered_buffers_unchanged": buffer_same,
                "buffers_were_copied_or_repaired": False,
                "buffer_map_sha256": hashlib.sha256(canonical(buffers)).hexdigest(),
                "expected_buffer_map_sha256": self.initial_buffer_sha256,
                "parameter_map_sha256": hashlib.sha256(canonical(after)).hexdigest(),
                "expected_parameter_map_sha256": self.initial_sha256}


class ForwardCounter:
    """Counts root model calls, including failed attempted calls, without extra forwards."""
    def __init__(self, model, torch, check, append, maximum=1280):
        self.torch, self.check, self.append, self.maximum = torch, check, append, maximum
        self.attempted = self.completed = self.sequences = self.input_tokens = 0
        self.pre_hook_entries = 0
        self.cell, self.batch = None, None
        self.pending = None
        self.handles = [model.register_forward_pre_hook(self.before, with_kwargs=True),
                        model.register_forward_hook(self.after, with_kwargs=True)]

    def before(self, module, args, kwargs):
        self.pre_hook_entries += 1
        self.check()
        ids = kwargs.get("input_ids")
        if ids is None and args:
            ids = args[0]
        if (not isinstance(ids, self.torch.Tensor) or ids.ndim != 2
                or not 1 <= ids.shape[0] <= 32 or not 1 <= ids.shape[1] <= 528
                or self.pending is not None or self.attempted >= self.maximum):
            raise ValueError("forward budget/shape/reentrancy contract")
        self.attempted += 1
        self.sequences += int(ids.shape[0])
        self.input_tokens += int(ids.numel())
        self.pending = {"event": "FORWARD_ATTEMPT", "number": self.attempted,
                        "cell": self.cell, "batch": self.batch,
                        "sequences": int(ids.shape[0]), "sequence_length": int(ids.shape[1])}
        self.append(self.pending)

    def after(self, module, args, kwargs, output):
        if self.pending is None:
            raise ValueError("forward completion without an admitted attempt")
        self.completed += 1
        self.append({"event": "FORWARD_RETURN", "number": self.pending["number"],
                     "cell": self.cell, "batch": self.batch})
        self.pending = None

    def record(self):
        return {"attempted": self.attempted, "completed": self.completed,
                "pre_hook_entries": self.pre_hook_entries,
                "sequences": self.sequences, "input_token_elements_including_padding": self.input_tokens,
                "pending": self.pending, "maximum": self.maximum}

    def remove(self):
        for handle in self.handles:
            handle.remove()
