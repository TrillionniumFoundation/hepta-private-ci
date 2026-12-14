"""Narrow, non-executing reader for this experiment's float32 state dictionaries and AdamW scalar steps.

Only OrderedDict, FloatStorage and _rebuild_tensor_v2 are admitted. It neither
imports torch nor invokes pickle-selected code. It is not a general checkpoint
loader. Files must be bound by the experiment's manifest before calling it.
"""
import collections
import hashlib
import io
import pickle
import zipfile

import numpy as np


def state_hash(state):
    digest = hashlib.sha256()
    for key, value in sorted(state.items()):
        if not isinstance(key, str) or not isinstance(value, np.ndarray):
            raise ValueError("expected string-to-tensor state dictionary")
        digest.update(key.encode())
        digest.update(np.ascontiguousarray(value).tobytes())
    return digest.hexdigest()


def rebuild(storage, offset, shape, stride, requires_grad, backward_hooks, metadata=None):
    if not isinstance(storage, np.ndarray) or storage.ndim != 1:
        raise ValueError("storage contract mismatch")
    if not isinstance(shape, tuple) or not isinstance(stride, tuple) or len(shape) != len(stride):
        raise ValueError("tensor geometry contract mismatch")
    if not 0 <= len(shape) <= 2 or any(type(v) is not int or v <= 0 for v in shape):
        raise ValueError("only scalar or nonempty one/two-dimensional tensors are admitted")
    if type(offset) is not int or offset < 0 or any(type(v) is not int or v < 0 for v in stride):
        raise ValueError("negative tensor geometry")
    last = offset + sum((size - 1) * step for size, step in zip(shape, stride))
    if last >= len(storage):
        raise ValueError("tensor view exceeds bound storage")
    if requires_grad not in (True, False) or backward_hooks not in (None, {}):
        raise ValueError("unsupported tensor attributes")
    return np.ndarray(shape, dtype=storage.dtype, buffer=storage,
                      offset=4 * offset, strides=tuple(4 * v for v in stride)).copy()


class Reader(pickle.Unpickler):
    def __init__(self, data, archive, prefix, dtype):
        super().__init__(io.BytesIO(data))
        self.archive, self.prefix, self.dtype, self.storage = archive, prefix, dtype, {}

    def find_class(self, module, name):
        allowed = {("collections", "OrderedDict"): collections.OrderedDict,
                   ("torch", "FloatStorage"): "float32",
                   ("torch._utils", "_rebuild_tensor_v2"): rebuild}
        if (module, name) not in allowed:
            raise pickle.UnpicklingError("checkpoint class is outside the narrow tensor allowlist")
        return allowed[(module, name)]

    def persistent_load(self, value):
        if not isinstance(value, tuple) or len(value) != 5:
            raise ValueError("storage identifier contract mismatch")
        kind, dtype, key, location, count = value
        if kind != "storage" or dtype != "float32" or not isinstance(key, str) or not key.isdecimal():
            raise ValueError("unsupported storage")
        if type(count) is not int or not 0 < count < 1000000 or not isinstance(location, str):
            raise ValueError("storage bounds mismatch")
        if key not in self.storage:
            raw = self.archive.read(self.prefix + "/data/" + key)
            if len(raw) != count * 4:
                raise ValueError("storage size mismatch")
            self.storage[key] = np.frombuffer(raw, dtype=self.dtype).copy()
        elif len(self.storage[key]) != count:
            raise ValueError("conflicting storage size")
        return self.storage[key]


def load_checkpoint(path):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or sum(v.file_size for v in archive.infolist()) > 16000000:
            raise ValueError("duplicate or oversized checkpoint entries")
        candidates = [name for name in names if name.endswith("/data.pkl")]
        if len(candidates) != 1:
            raise ValueError("checkpoint pickle identity ambiguous")
        prefix = candidates[0].removesuffix("/data.pkl")
        byteorder = archive.read(prefix + "/byteorder")
        if byteorder not in (b"little", b"big"):
            raise ValueError("unsupported tensor byte order")
        dtype = np.dtype("<f4" if byteorder == b"little" else ">f4")
        payload = archive.read(candidates[0])
        if len(payload) > 1000000:
            raise ValueError("oversized state dictionary")
        result = Reader(payload, archive, prefix, dtype).load()
        if not isinstance(result, dict):
            raise ValueError("checkpoint must be a dictionary")
        return result
