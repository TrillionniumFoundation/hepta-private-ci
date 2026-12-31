"""Read the fixed experiment's saved tensor bytes without importing Torch.

Only three pickle globals are accepted. No model code, constructor, forward,
backward, risk solver, or archive member is executed or extracted.
"""
import collections
import hashlib
import io
import json
import math
import pickle
import zipfile

import numpy as np

ARCHIVE = "/workspace/scratch/282018167c22/ndu_r378_recovered_inputs_v2/ndu_r378_training_full_original.private.zip"
ARCHIVE_BYTES = 82788141
ARCHIVE_SHA256 = "ca8db37ec393acf80153bd41b4d0206b7f3b1ee3ce882a0f7636ee3ae47ee1a8"
DOUBLE_STORAGE = object()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def tensor_identity(value):
    require(isinstance(value, np.ndarray) and value.dtype == np.dtype("<f8"), "binary64 tensor")
    return {"shape": list(value.shape), "dtype": "torch.float64", "device": "cpu",
            "sha256": hashlib.sha256(value.tobytes(order="C")).hexdigest()}


def rebuild(storage, offset, shape, strides, requires_grad, hooks, metadata=None):
    require(type(offset) is int and offset >= 0 and type(requires_grad) is bool, "tensor offset/grad")
    require(isinstance(shape, tuple) and isinstance(strides, tuple) and len(shape) == len(strides), "tensor shape")
    require(len(shape) <= 5 and all(type(n) is int and n >= 0 for n in shape + strides), "bounded strides")
    require(math.prod(shape) <= 4000000 and not hooks and metadata is None, "tensor metadata")
    count = math.prod(shape)
    last = offset + sum((n - 1) * stride for n, stride in zip(shape, strides)) if count else offset - 1
    require(0 <= offset <= storage.size and last < storage.size, "storage view bounds")
    value = np.ndarray(shape, dtype="<f8", buffer=storage, offset=8 * offset,
                       strides=tuple(8 * stride for stride in strides))
    require(value.flags.c_contiguous and np.isfinite(value).all(), "contiguous finite saved tensor")
    value.flags.writeable = False
    return value


class RestrictedTensorUnpickler(pickle.Unpickler):
    def __init__(self, stream, archive, root):
        super().__init__(stream)
        self.archive, self.root, self.storages = archive, root, {}

    def find_class(self, module, name):
        allowed = {("collections", "OrderedDict"): collections.OrderedDict,
                   ("torch", "DoubleStorage"): DOUBLE_STORAGE,
                   ("torch._utils", "_rebuild_tensor_v2"): rebuild}
        require((module, name) in allowed, "unapproved saved pickle global: " + module + "." + name)
        return allowed[(module, name)]

    def persistent_load(self, value):
        require(isinstance(value, tuple) and len(value) == 5, "storage descriptor")
        tag, kind, key, device, count = value
        require(tag == "storage" and kind is DOUBLE_STORAGE and device == "cpu", "CPU double storage")
        require(type(key) is str and key.isascii() and key.isdecimal(), "storage key")
        require(type(count) is int and 0 <= count <= 4000000, "storage count")
        if key not in self.storages:
            raw = self.archive.read(self.root + "data/" + key)
            require(len(raw) == 8 * count, "complete storage bytes")
            self.storages[key] = np.frombuffer(raw, dtype="<f8")
        require(self.storages[key].size == count, "repeated storage identity")
        return self.storages[key]


def read_tensor_artifact(raw):
    require(len(raw) <= 4 << 20, "frozen private file cap")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        require(len(names) <= 128 and len(set(names)) == len(names), "tensor zip member menu")
        roots = [n[:-8] for n in names if n.endswith("data.pkl")]
        require(len(roots) == 1, "one tensor pickle")
        root = roots[0]
        require(archive.read(root + "byteorder") == b"little", "saved byte order")
        require(all(n.startswith(root) and ".." not in n.split("/") for n in names), "tensor zip paths")
        total = 0
        for info in archive.infolist():
            require(not info.is_dir() and info.file_size <= 4 << 20, "tensor member cap")
            data = archive.read(info)
            total += len(data)
        require(total <= 4 << 20, "tensor archive expanded cap")
        stream = io.BytesIO(archive.read(root + "data.pkl"))
        require(len(stream.getbuffer()) <= 256 << 10, "saved metadata cap")
        reader = RestrictedTensorUnpickler(stream, archive, root)
        result = reader.load()
        require(stream.read() == b"", "pickle EOF")
        return result, {"zip_members": len(names), "storages": len(reader.storages), "expanded_bytes": total}


def flatten_tensors(value, prefix=""):
    result = {}
    if isinstance(value, np.ndarray):
        result[prefix] = value
    elif isinstance(value, dict):
        for name, item in value.items():
            require(type(name) in (str, int), "saved mapping key")
            result.update(flatten_tensors(item, prefix + "/" + str(name)))
    elif isinstance(value, (tuple, list)):
        for i, item in enumerate(value):
            result.update(flatten_tensors(item, prefix + "/" + str(i)))
    else:
        require(value is None or type(value) in (str, bool, int, float), "saved primitive")
    return result


def open_original():
    with open(ARCHIVE, "rb") as handle:
        data = handle.read(ARCHIVE_BYTES + 1)
    require(identity(data) == {"bytes": ARCHIVE_BYTES, "sha256": ARCHIVE_SHA256}, "original archive identity")
    return zipfile.ZipFile(io.BytesIO(data))


if __name__ == "__main__":
    rows = []
    with open_original() as archive:
        for name in archive.namelist():
            if name.endswith(".pt"):
                value, metadata = read_tensor_artifact(archive.read(name))
                tensors = flatten_tensors(value)
                rows.append({"path": name, "top_keys": list(value), **metadata,
                             "tensors": len(tensors), "elements": sum(t.size for t in tensors.values()),
                             "first_tensor_paths": list(tensors)[:3]})
    print(json.dumps({"schema": "r378-saved-tensor-reader-inventory-v1", "files": rows,
                      "new_model_calls": 0, "new_risk_calls": 0}, sort_keys=True))
