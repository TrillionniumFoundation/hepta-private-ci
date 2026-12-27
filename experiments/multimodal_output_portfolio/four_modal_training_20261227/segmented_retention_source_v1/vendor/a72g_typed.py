"""Interpret retained typed words without forward, constructors or resealing."""
from dataclasses import fields, is_dataclass
from fractions import Fraction
import ast
import hashlib
import io
import math
import re
import struct
import numpy as np
import n4_fraction
from n4_return_reader import check_npy

INERT = "__retained_class__"


class ImmutableNPYCache:
    """One explicitly scoped readback; no object-id or writable-array cache.

    Every appearance is independently checked against its complete NPY bytes
    and declaration. A hit shares only an identical immutable bytes-backed
    ndarray. The cache is never used to restore a live numerical owner.
    """
    CAP_BYTES = 128 << 20
    CAP_ENTRIES = 32768

    def __init__(self):
        self.entries = {}
        self.bytes = self.hits = self.misses = self.appearances = 0
        self.closed = False

    def array(self, raw, row):
        if self.closed:
            raise ValueError("Closed readback cache")
        if (type(raw) is not bytes or len(raw) > 16 << 20
                or type(row) is not dict or set(row) != {"content", "bytes", "dtype", "shape"}
                or type(row["content"]) is not str
                or re.fullmatch(r"npy:[0-9a-f]{64}", row["content"]) is None):
            raise ValueError("Bounded complete immutable NPY content")
        check_npy(raw, row)
        key = row["content"]
        if hashlib.sha256(raw).hexdigest() != key[4:]:
            raise ValueError("Original NPY content identity differs")
        self.appearances += 1
        if key in self.entries:
            previous, result = self.entries[key]
            if (raw != previous or result.dtype.str != row["dtype"]
                    or list(result.shape) != row["shape"] or result.flags.writeable):
                raise ValueError("Cached complete NPY bytes/declaration differ")
            self.hits += 1
            return result
        if (self.bytes + len(raw) > self.CAP_BYTES
                or len(self.entries) >= self.CAP_ENTRIES):
            raise ValueError("Fixed128MiB/32768 immutable NPY cache bound")
        # check_npy above has checked magic/version, exact header fields,
        # dimensions, dtype and the complete, no-trailing-bytes body length.
        version = tuple(raw[6:8])
        width = 2 if version == (1, 0) else 4
        offset = 8 + width + int.from_bytes(raw[8:8 + width], "little")
        header = ast.literal_eval(raw[8 + width:offset].decode(
            "utf8" if version == (3, 0) else "latin1"))
        result = np.ndarray(shape=header["shape"], dtype=np.dtype(header["descr"]),
                            buffer=raw, offset=offset,
                            order="F" if header["fortran_order"] else "C")
        result.setflags(write=False)
        self.entries[key] = (raw, result)
        self.bytes += len(raw); self.misses += 1
        return result

    def report(self):
        return {"schema": "ndu.T.immutable-readback-cache.v3",
                "unique_NPY_bytes": self.bytes, "unique_contents": self.misses,
                "array_appearances": self.appearances, "cache_hits": self.hits,
                "cap_bytes": self.CAP_BYTES, "cap_entries": self.CAP_ENTRIES,
                "closed": self.closed, "held_entries": len(self.entries),
                "held_NPY_bytes": 0 if self.closed else self.bytes,
                "every_appearance_hash_and_declaration_checked": True,
                "backing_storage_is_original_immutable_bytes": True}

    def close(self):
        self.entries.clear()
        self.closed = True
        return self.report()


def assert_original_words(decoded, original):
    """Compare the full saved graph to the actual return without inert copies.

    This is ordered, typed, signed-zero-preserving equality, not a model call
    or a new owner seal. Pair memoization only avoids rechecking an already
    completely matched pair; alias topology is not part of the old digest.
    """
    memo, active = set(), set()
    visits = matches = arrays = array_bytes = max_depth = 0

    def walk(saved, actual, depth=0):
        nonlocal visits, matches, arrays, array_bytes, max_depth
        visits += 1
        max_depth = max(max_depth, depth)
        if visits > 2_000_000 or depth > 48:
            raise ValueError("Original bounded identity traversal2M/depth48")
        t = type(actual)
        dataclass_value = not isinstance(actual, type) and is_dataclass(actual)
        compound = dataclass_value or t in (tuple, list, dict, np.ndarray)
        pair = (id(saved), id(actual))
        if compound:
            if pair in active:
                raise ValueError("No cyclic original equality graph")
            if pair in memo:
                matches += 1
                return
            active.add(pair)
        if dataclass_value:
            members = fields(actual)
            keys = (INERT,) + tuple(f.name for f in members)
            if (type(saved) is not dict or tuple(saved) != keys
                    or saved[INERT] != t.__module__ + "." + t.__qualname__):
                raise ValueError("Original dataclass and all ordered fields differ")
            for f in members:
                walk(saved[f.name], getattr(actual, f.name), depth + 1)
        elif type(saved) is not t:
            raise TypeError("Original saved/actual value type differs")
        elif actual is None or t is bool:
            if saved is not actual:
                raise ValueError("Original scalar differs")
        elif t is int:
            if actual.bit_length() > 4096 or saved != actual:
                raise ValueError("Original bounded integer differs")
        elif t is float:
            if math.isnan(actual) or struct.pack("<d", saved) != struct.pack("<d", actual):
                raise ValueError("Original exact F64 word differs or is NaN")
        elif t is Fraction:
            if (actual.numerator.bit_length() > 4096 or actual.denominator.bit_length() > 4096
                    or saved != actual):
                raise ValueError("Original bounded Fraction differs")
        elif t in (str, bytes):
            size = len(actual.encode("utf8")) if t is str else len(actual)
            if size > (1 << 20 if t is str else 16 << 20) or saved != actual:
                raise ValueError("Original complete string/payload words differ")
        elif t is np.ndarray:
            if (actual.dtype.hasobject or actual.nbytes > 16 << 20
                    or saved.dtype != actual.dtype or saved.shape != actual.shape):
                raise ValueError("Original array type/shape differs")
            # At most two16MiB fallback C-order copies; usual contiguous
            # arrays use zero-copy views and1MiB comparisons instead.
            def octets(a):
                if a.flags.c_contiguous and a.size:
                    return memoryview(a).cast("B")
                return memoryview(a.tobytes(order="C"))
            a, b = octets(saved), octets(actual)
            for start in range(0, len(a), 1 << 20):
                if a[start:start + (1 << 20)] != b[start:start + (1 << 20)]:
                    raise ValueError("Original array raw words differ")
            arrays += 1; array_bytes += actual.nbytes
        elif t in (tuple, list):
            if len(saved) != len(actual):
                raise ValueError("Original sequence length differs")
            for a, b in zip(saved, actual):
                walk(a, b, depth + 1)
        elif t is dict:
            if len(saved) != len(actual):
                raise ValueError("Original ordered mapping length differs")
            for (ak, av), (bk, bv) in zip(saved.items(), actual.items()):
                walk(ak, bk, depth + 1); walk(av, bv, depth + 1)
        else:
            raise TypeError("Unsupported original identity value: " + t.__name__)
        if compound:
            active.remove(pair); memo.add(pair)

    try:
        walk(decoded, original)
        return {"passed": True, "visits": visits, "max_depth": max_depth,
                "memoized_pair_hits": matches, "unique_compound_pairs": len(memo),
                "arrays_compared": arrays, "array_word_bytes_compared": array_bytes,
                "complete_ordered_typed_words": True,
                "original_model_seal_recomputed": False}
    finally:
        memo.clear(); active.clear()
        walk = None  # Break the recursive closure cycle on either exit path.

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

def decode_capture(capture, *, actual_actor24_classes=False, array_cache=None):
    """Actual classes require a separately authenticated original actor24 capture.

    Only its saved fields and seals are restored. No initializer/forward runs;
    an old Tree is never renamed, missing fields are never manufactured. The
    consumer verifies completed normal/source/archive/capture admission first.
    """
    if type(actual_actor24_classes) is not bool:
        raise TypeError("Explicit restoration role")
    if array_cache is not None and (type(array_cache) is not ImmutableNPYCache
                                   or actual_actor24_classes is not False):
        raise TypeError("Scoped cache is only for inert saved-word verification")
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
            result = (np.load(io.BytesIO(raw), allow_pickle=False, max_header_size=65536)
                      if array_cache is None else array_cache.array(raw, row))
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
    try:
        return walk(capture["value"])
    finally:
        seen.clear(); active.clear()
        walk = None  # Release the last graph without waiting for cyclic GC.
