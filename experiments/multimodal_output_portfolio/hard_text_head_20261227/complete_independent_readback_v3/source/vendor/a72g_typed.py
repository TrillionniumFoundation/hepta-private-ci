"""Interpret retained typed words without forward, constructors or resealing."""
from dataclasses import fields
import io
import struct
import numpy as np
import n4_fraction

INERT = "__retained_class__"

def _classes():
    import natural400_adaptive_actor_core as core
    import natural400_input as inp
    import natural400_heads as heads
    import initial_walsh_field as initial
    import natural400_readout as old_readout
    import learned_mass_readout as readout
    import natural400_kernel as kernel
    import natural400_media as media
    import memory_codec as memory
    import qvi_batch as q
    values = (core.Owner, core.Tree, core.Node, inp.Weights, inp.Tape,
              heads.HeadOwner, heads.HeadTape, initial.Owner, initial.Tape,
              old_readout.StateWords, old_readout.Tape, readout.Owner, readout.Tape,
              kernel.FrozenInnovationKernel, kernel.SignalStep,
              media.ObservedPacket, memory.Memory, q.State, q.Step, q.Rollout)
    return {c.__module__ + "." + c.__qualname__: c for c in values}

def decode_capture(capture, *, actual_actor24_classes=False):
    """Actual classes require a separately authenticated original actor24 capture.

    Only its saved fields and seals are restored. No initializer/forward runs;
    an old Tree is never renamed, missing fields are never manufactured. The
    consumer verifies completed normal/source/archive/capture admission first.
    """
    if type(actual_actor24_classes) is not bool:
        raise TypeError("Explicit restoration role")
    allowed = _classes() if actual_actor24_classes else {}
    seen, active = {}, set()
    count = 0
    def walk(value, depth=0):
        nonlocal count
        count += 1
        if count > 2_000_000 or depth > 256:
            raise ValueError("Finite retained graph bound")
        if value is None or type(value) in (str, bool, int):
            return value
        if type(value) is not dict:
            raise TypeError("Original independent-reader descriptor")
        keys = set(value)
        if keys == n4_fraction.FIELDS:
            return n4_fraction.decode(value)
        if keys == {"python_float_hex", "ieee754_le_hex"}:
            item = struct.unpack("<d", bytes.fromhex(value["ieee754_le_hex"]))[0]
            if item.hex() != value["python_float_hex"]:
                raise ValueError("Exact original scalar word")
            return item
        if keys == {"numpy_scalar_dtype", "raw_hex"}:
            dtype = np.dtype(value["numpy_scalar_dtype"])
            raw = bytes.fromhex(value["raw_hex"])
            if dtype.hasobject or dtype.fields is not None or len(raw) != dtype.itemsize:
                raise ValueError("Bounded numeric original scalar")
            return np.frombuffer(raw, dtype=dtype)[0]
        if keys == {"python_bytes", "length"}:
            raw = capture["byte_values"][value["python_bytes"]]
            if type(raw) is not bytes or len(raw) != value["length"]:
                raise ValueError("Original immutable payload words")
            return raw
        if keys == {"object_ref"}:
            token = value["object_ref"]
            if token in active or token not in seen:
                raise ValueError("No absent/cyclic retained model objects")
            return seen[token]
        token = value.get("object_id")
        if type(token) is not int or token in seen or token in active:
            raise ValueError("Unique expanded object identifier")
        active.add(token)
        if keys == {"object_id", "array"}:
            row = value["array"]
            raw = capture["array_bytes"][row["content"]]
            if len(raw) > 16 << 20:
                raise ValueError("Bounded retained numerical array")
            result = np.load(io.BytesIO(raw), allow_pickle=False, max_header_size=65536)
            if (type(result) is not np.ndarray or result.dtype.hasobject
                    or result.dtype.str != row["dtype"] or list(result.shape) != row["shape"]):
                raise ValueError("Array declaration differs")
            result.setflags(write=False)
        elif keys == {"object_id", "tuple"}:
            result = tuple(walk(v, depth + 1) for v in value["tuple"])
        elif keys == {"object_id", "list"}:
            result = [walk(v, depth + 1) for v in value["list"]]
        elif keys == {"object_id", "dict_items"}:
            result = {}
            for key, item in value["dict_items"]:
                key = walk(key, depth + 1)
                if key in result:
                    raise ValueError("Duplicate original mapping key")
                result[key] = walk(item, depth + 1)
        elif keys == {"object_id", "class", "fields"}:
            supplied = value["fields"]
            if len({name for name, _ in supplied}) != len(supplied):
                raise ValueError("Duplicate retained field")
            if actual_actor24_classes:
                cls = allowed.get(value["class"])
                if cls is None or tuple(name for name, _ in supplied) != tuple(f.name for f in fields(cls)):
                    raise ValueError("Only complete frozen actor24 dataclass fields")
                result = object.__new__(cls)
                for name, item in supplied:
                    object.__setattr__(result, name, walk(item, depth + 1))
            else:
                result = {INERT: value["class"]}
                for name, item in supplied:
                    if name == INERT:
                        raise ValueError("Reserved inert field")
                    result[name] = walk(item, depth + 1)
        else:
            raise ValueError("No opaque module/Path/loader or unsupported descriptor")
        active.remove(token); seen[token] = result
        return result
    return walk(capture["value"])
