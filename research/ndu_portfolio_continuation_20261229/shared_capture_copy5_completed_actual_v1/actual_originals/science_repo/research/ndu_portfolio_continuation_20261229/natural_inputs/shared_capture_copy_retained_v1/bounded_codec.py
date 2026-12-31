"""Fixed-shape lossless F32 codec for a new owner profile; old ZIP is unsupported."""
import hashlib
from pathlib import Path
import sys
import time
from .retained_contract import Unsupported, SHAPES
from .typed_wire import TensorBytes, encode_tree, decode_tree

_STATE_SHA = "41ddfda5397c239081b800cba5bd2fe51b69182c04ae72e1f287504c180d70e4"
_STATS = {"encode_attempts": 0, "decode_attempts": 0, "completed_encodes": 0,
          "completed_decodes": 0, "failed_attempts": 0, "wire_bytes_written": 0,
          "wire_bytes_read": 0, "tensor_bytes_written": 0, "host_nanoseconds": 0}

def metrics():
    return dict(_STATS)

def _dependencies():
    import torch
    import state_codec
    if (sys.version_info[:3] != (3, 12, 3) or torch.__version__ != "2.9.1+cpu"
            or sys.byteorder != "little"):
        raise Unsupported("new codec first scope is the actual frozen CPU runtime")
    path = Path(state_codec.__file__).resolve(strict=True)
    if (hashlib.sha256(path.read_bytes()).hexdigest() != _STATE_SHA
            or Path(state_codec.clone_tree.__code__.co_filename).resolve() != path):
        raise Unsupported("exact unchanged clone_tree source")
    return torch, state_codec

def _to_wire(item, torch, depth=0):
    if depth > 12:
        raise Unsupported("conversion depth")
    if type(item) is torch.Tensor:
        if (item.device.type != "cpu" or item.dtype != torch.float32
                or item.layout != torch.strided or item.is_conj() or item.is_neg()
                or bool(item.__dict__) or tuple(item.shape) not in tuple(SHAPES.values())):
            raise Unsupported("plain CPU F32 tensor, no subclass or hidden Python state")
        copied = item.detach().contiguous().clone()
        if (copied.untyped_storage().nbytes() != copied.numel() * 4
                or not bool(torch.isfinite(copied).all())):
            raise Unsupported("finite complete cloned storage")
        return TensorBytes(tuple(copied.shape), copied.numpy().tobytes(order="C"))
    if item is None or type(item) in (bool, int, str):
        return item
    if type(item) is dict:
        if len(item) > 64 or any(type(k) is not str for k in item):
            raise Unsupported("exact mapping")
        return {k: _to_wire(v, torch, depth + 1) for k, v in item.items()}
    if type(item) in (tuple, list):
        if len(item) > 256:
            raise Unsupported("exact bounded sequence")
        values = [_to_wire(v, torch, depth + 1) for v in item]
        return tuple(values) if type(item) is tuple else values
    raise Unsupported("no custom payload types")

def _from_wire(item, torch):
    if type(item) is TensorBytes:
        value = torch.frombuffer(bytearray(item.data), dtype=torch.float32).reshape(item.shape).clone()
        if not bool(torch.isfinite(value).all()):
            raise Unsupported("nonfinite serialized state")
        return value
    if type(item) is dict:
        return {k: _from_wire(v, torch) for k, v in item.items()}
    if type(item) in (tuple, list):
        values = [_from_wire(v, torch) for v in item]
        return tuple(values) if type(item) is tuple else values
    return item

def encode(value):
    """Every occurrence is separate, as in the original clone_tree contract."""
    _STATS["encode_attempts"] += 1
    start = time.perf_counter_ns()
    try:
        torch, _ = _dependencies()
        raw, stats, _ = encode_tree(_to_wire(value, torch))
        _STATS["completed_encodes"] += 1
        _STATS["wire_bytes_written"] += len(raw)
        _STATS["tensor_bytes_written"] += stats["tensor_bytes"]
        return raw
    except BaseException:
        _STATS["failed_attempts"] += 1
        raise
    finally:
        _STATS["host_nanoseconds"] += time.perf_counter_ns() - start

def decode(raw):
    _STATS["decode_attempts"] += 1
    start = time.perf_counter_ns()
    try:
        torch, _ = _dependencies()
        result = _from_wire(decode_tree(raw), torch)
        _STATS["completed_decodes"] += 1
        _STATS["wire_bytes_read"] += len(raw)
        return result
    except BaseException:
        _STATS["failed_attempts"] += 1
        raise
    finally:
        _STATS["host_nanoseconds"] += time.perf_counter_ns() - start
