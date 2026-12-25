"""Read the four public float32 tensors without importing Torch or running a model.

Only OrderedDict, FloatStorage and the tensor rebuild descriptor are admitted.
The resulting identities must be compared with the subsequent real Torch load.
"""
import collections
import hashlib
import io
import json
import pickle
import struct
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent


class FloatStorage:
    pass


def rebuild(storage, offset, size, stride, requires_grad, hooks, metadata=None):
    size = tuple(int(v) for v in size); stride = tuple(int(v) for v in stride)
    wanted = []; total = 1
    for value in reversed(size):
        wanted.append(total); total *= value
    assert tuple(reversed(wanted)) == stride, "ONLY_CONTIGUOUS_STATE_TENSORS"
    assert not requires_grad and not hooks, "STATE_ONLY"
    assert offset >= 0 and offset + total <= storage.size
    return storage[offset:offset + total].reshape(size)


class RestrictedStateReader(pickle.Unpickler):
    def __init__(self, stream, archive, prefix):
        super().__init__(stream); self.archive = archive; self.prefix = prefix

    def find_class(self, module, name):
        allowed = {("collections", "OrderedDict"): collections.OrderedDict,
                   ("torch", "FloatStorage"): FloatStorage,
                   ("torch._utils", "_rebuild_tensor_v2"): rebuild}
        if (module, name) not in allowed:
            raise ValueError("UNEXPECTED_PICKLE_GLOBAL:" + module + "." + name)
        return allowed[module, name]

    def persistent_load(self, identifier):
        assert len(identifier) == 5
        category, storage, key, device, count = identifier
        assert category == "storage" and storage is FloatStorage and device == "cpu"
        assert isinstance(key, str) and key.isdigit()
        raw = self.archive.read(self.prefix + "data/" + key)
        assert len(raw) == 4 * count
        return np.frombuffer(raw, dtype="<f4")


def read(path):
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist(); pickles = [name for name in names if name.endswith("/data.pkl")]
        assert len(pickles) == 1
        prefix = pickles[0][:-len("data.pkl")]
        if prefix + "byteorder" in names:
            assert archive.read(prefix + "byteorder") == b"little"
        return RestrictedStateReader(io.BytesIO(archive.read(pickles[0])), archive, prefix).load()


def identity(state):
    h = hashlib.sha256()
    for key in sorted(state):
        a = np.ascontiguousarray(state[key])
        h.update(key.encode() + b"\0torch.float32\0")
        h.update(json.dumps(list(a.shape)).encode() + b"\0" + a.tobytes())
    return h.hexdigest()


def main():
    cases = json.loads((ROOT / "ASSET_SPEC.json").read_text())["cases"]
    records = []
    for case in cases:
        path = ROOT / "original" / case["path"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == case["sha256"]
        state = read(path)
        expected = {"features.1.weight": (32, 784), "features.1.bias": (32,),
                    "classifier.weight": (10, 32), "classifier.bias": (10,)}
        assert set(state) == set(expected)
        assert all(state[k].shape == v and state[k].dtype == np.float32 and np.isfinite(state[k]).all()
                   for k, v in expected.items())
        arrays = []
        for key in sorted(state):
            a = state[key].astype(np.float64)
            item = {"key": key, "shape": list(a.shape), "elements": int(a.size),
                    "nonzero": int(np.count_nonzero(a)), "Frobenius_norm": float(np.linalg.norm(a)),
                    "minimum": float(a.min()), "maximum": float(a.max()),
                    "tensor_bytes_sha256": hashlib.sha256(state[key].tobytes()).hexdigest()}
            if a.ndim == 2:
                item["row_norms"] = np.linalg.norm(a, axis=1).tolist()
                item["singular_values_F64_numerical"] = np.linalg.svd(a, compute_uv=False).tolist()
            arrays.append(item)
        records.append({"id": case["id"], "checkpoint_sha256": case["sha256"],
                        "tensor_identity_for_Torch_crosscheck": identity(state),
                        "parameters": int(sum(a.size for a in state.values())), "tensors": arrays})
    result = {"schema": "heptatrader.wsp.diagnosis_repair.public_checkpoint_inspection.v1",
              "at_utc": datetime.now(timezone.utc).isoformat(), "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "cases": records, "Torch_parity_pending": True,
              "scope": "Restricted public serialization decode and numerical parameter statistics only; no forward, diagnosis or label-based selection",
              "source_model_calls": 0, "optimizer_updates": 0, "test_inputs_accessed": False,
              "frozen_experiment_source_changed": False}
    path = ROOT / "PUBLIC_CHECKPOINT_STRUCTURAL_AUDIT.json"
    path.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"file": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                      "cases": [{"id": x["id"], "parameters": x["parameters"],
                                 "identity": x["tensor_identity_for_Torch_crosscheck"]} for x in records],
                      "model_calls": 0}))


if __name__ == "__main__":
    main()
