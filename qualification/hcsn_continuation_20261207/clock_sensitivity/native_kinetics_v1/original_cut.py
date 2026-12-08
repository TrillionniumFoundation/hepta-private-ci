"""Load the one original twelve-context cut. Historical bytes grant no CURRENT."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tarfile
import time
import zipfile

import numpy as np

PREFIX = "qualification/hcsn_continuation_20261207/clock_sensitivity/"
ARCHIVE_SHA = "9ba674a71afddc185bb6e75305aff025e6d58f57d31e6b562c0d1a8c655ec715"
FILES = {
    "ANCHOR.json": (1557, "40c13a4513bd3d5d4b6fbd956b26cba72b682700278424aa7c0da2c21c1fb8d6"),
    "capsule/CONTRACT.json": (74544, "e3ca992e16a2ee78dfd4465c67a47fa623883286cbbc8ca1fde7af400cf8804a"),
    "capsule/MANIFEST.json": (165, "2c1e88cb1bb7128b4341988871c1250df13518858de6d4af365ade3619944c10"),
    "capsule/arrays.npz": (649079, "0d47bd223db9939e63cabd47a655bbf6b3769a6e7ec6ab4343b6cbf08b02e706"),
    "EVENTS.npz": (710, "0b1d58cccbfe873bee41676f03a7e1ee26b63c85417bece87902317d87ebee7e"),
}
ROSTER = tuple(f"{seed}__{backend}__{dt}" for seed in (860201, 860203)
    for backend in ("hcsn", "tanh", "ordinary_linear") for dt in (0.025, 0.0125))


def empty_load_cost():
    return {name: 0 for name in ("archive_bytes_read", "original_member_bytes_read",
        "source_bytes_read", "decoded_arrays", "decoded_array_bytes", "context_copies",
        "context_copy_bytes", "context_rehashed_bytes", "original_load_seconds",
        "original_load_cpu_seconds", "context_restore_seconds", "context_restore_cpu_seconds",
        "original_engine_constructor_attempts", "loaded_member_rehashed_bytes",
        "prefix_copy_bytes", "prefix_seconds", "prefix_cpu_seconds")}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_module(name, path):
    path = path.resolve(strict=True)
    if name in sys.modules:
        old = sys.modules[name]
        if Path(old.__file__).resolve(strict=True) != path:
            raise ValueError("source module name already belongs to a different file: " + name)
        return old
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def decoded(raw, maximum_members, capture, label, cost):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        members = archive.infolist()
        if len(members) > maximum_members or len({m.filename for m in members}) != len(members):
            raise ValueError("original NPZ member roster")
        if sum(m.file_size for m in members) > 64 * 1024 * 1024:
            raise ValueError("original NPZ expanded bound")
    values = {}
    with np.load(io.BytesIO(raw), allow_pickle=False) as data:
        for name in data.files:
            value = data[name]
            # Retain an actual returned array before dtype/hash/domain checks.
            capture[label + "__" + name] = value
            cost["decoded_arrays"] += 1
            cost["decoded_array_bytes"] += value.nbytes
            if value.dtype.hasobject or (value.dtype.kind == "f" and not np.isfinite(value).all()):
                raise ValueError("original nonfinite/object array")
            values[name] = value
    return values


class OriginalCut:
    """Complete immutable-origin data; this type never authorizes numerical use."""
    @classmethod
    def read(cls, archive_path, source_root, capture, cost):
        began, cpu = time.perf_counter(), time.process_time()
        try:
            return cls._read(archive_path, source_root, capture, cost)
        finally:
            cost["original_load_seconds"] += time.perf_counter() - began
            cost["original_load_cpu_seconds"] += time.process_time() - cpu

    @classmethod
    def _read(cls, archive_path, source_root, capture, cost):
        root = Path(source_root).resolve(strict=True)
        with Path(archive_path).open("rb") as handle:
            raw = handle.read(2_718_842)
        cost["archive_bytes_read"] += len(raw)
        if len(raw) != 2_718_841 or sha(raw) != ARCHIVE_SHA:
            raise ValueError("original complete archive identity")
        payloads = {}
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
            roster = archive.getmembers()
            if len(roster) != 89 or len({m.name for m in roster}) != len(roster):
                raise ValueError("original exact tar roster")
            for name, (size, expected) in FILES.items():
                member = archive.getmember(name)
                if not member.isfile() or member.size != size:
                    raise ValueError("original capsule member extent: " + name)
                body = archive.extractfile(member).read(size + 1)
                capture["original_bytes__" + name] = body
                cost["original_member_bytes_read"] += len(body)
                if len(body) != size or sha(body) != expected:
                    raise ValueError("original capsule member SHA: " + name)
                payloads[name] = body
        contract = json.loads(payloads["capsule/CONTRACT.json"])
        anchor = json.loads(payloads["ANCHOR.json"])
        manifest = json.loads(payloads["capsule/MANIFEST.json"])
        if manifest != {name: FILES["capsule/" + name][1] for name in ("CONTRACT.json", "arrays.npz")}:
            raise ValueError("original complete manifest binding")
        if anchor["manifest_sha256"] != FILES["capsule/MANIFEST.json"][1]:
            raise ValueError("original anchor/manifest binding")
        if tuple(model["id"] for model in contract["models"]) != ROSTER or tuple(anchor["model_ids"]) != ROSTER:
            raise ValueError("original full three-backend two-seed two-mesh roster")
        if contract["schema"] != "hepta.learned-dynamics-capsule.v1" or len(contract["source_sha256"]) != 78:
            raise ValueError("original schema or complete source closure")
        for name, expected in contract["source_sha256"].items():
            path = (root / name).resolve(strict=True)
            if not path.is_relative_to(root):
                raise ValueError("original source escaped owned snapshot")
            body = path.read_bytes()
            cost["source_bytes_read"] += len(body)
            if sha(body) != expected:
                raise ValueError("original source changed: " + name)
        here = root / PREFIX
        for path in (here, here / "cold_dynamics", here / "feedback_plane", here / "state_development"):
            sys.path.insert(0, str(path))
        codec = source_module("codec", here / "cold_dynamics/codec.py")
        legacy = source_module("kinetic_original_engine", here / "cold_dynamics/engine.py")
        if codec.environment() != contract["environment"]:
            raise ValueError("original complete numerical runtime identity")
        if codec.components(contract) != anchor["components"] or contract["checkpoint_seconds"] != 1.0:
            raise ValueError("original complete state components or cut time")
        arrays = decoded(payloads["capsule/arrays.npz"], 408, capture, "original", cost)
        expected_keys = set()
        for model in contract["models"]:
            if (model["phase"] != "after_full_step" or model["dt"] not in (0.025, 0.0125)
                    or model["input_factor"] != round(0.025 / model["dt"])
                    or model["tick"] * model["dt"] != 1.0
                    or model["tick"] % model["input_factor"]):
                raise ValueError("original physical cut/phase identity")
            if not codec.required(model).issubset(model["arrays"]):
                raise ValueError("original complete model roster")
            for name, record in model["arrays"].items():
                key = model["id"] + "__" + name
                if key in expected_keys or key not in arrays or codec.array_record(arrays[key]) != record:
                    raise ValueError("original array identity: " + key)
                expected_keys.add(key)
        if len(expected_keys) != 408 or set(arrays) != expected_keys:
            raise ValueError("original twelve-context array closure")
        events = decoded(payloads["EVENTS.npz"], 1, capture, "original_events", cost)
        if set(events) != {"raw"}:
            raise ValueError("original public event names")
        event = events["raw"]
        if event.dtype != np.float64 or event.ndim != 3 or event.shape[0] != 4 or event.shape[1] < 40 or event.shape[2] != 5:
            raise ValueError("original exact public event schema")
        result = cls()
        result._arrays, result._event, result._payloads = arrays, event, payloads
        result.codec, result.legacy, result.source_root = codec, legacy, root
        for value in (*arrays.values(), event):
            value.setflags(write=False)
        return result

    def original_payloads(self, cost):
        for name, (size, digest) in FILES.items():
            body = self._payloads[name]
            cost["loaded_member_rehashed_bytes"] += len(body)
            if type(body) is not bytes or len(body) != size or sha(body) != digest:
                raise ValueError("loaded original member was rebound: " + name)
        return dict(self._payloads)

    def event_prefix(self, capture, cost):
        # Re-decode the bounded, exact original event member rather than trust a
        # frozen flag on a public ndarray/dict. This never advances a model.
        began, cpu = time.perf_counter(), time.process_time()
        try:
            payloads = self.original_payloads(cost)
            values = decoded(payloads["EVENTS.npz"], 1, capture, "prefix_events", cost)
            value = values["raw"][:, :40].copy()
            capture["original_prefix"] = value
            cost["prefix_copy_bytes"] += value.nbytes
            return value
        finally:
            cost["prefix_seconds"] += time.perf_counter() - began
            cost["prefix_cpu_seconds"] += time.process_time() - cpu

    def context(self, context_id, capture, cost):
        began, cpu = time.perf_counter(), time.process_time()
        try:
            # Fresh original JSON prevents mutable descriptor rebinding from
            # changing which complete raw bytes qualify for this restore.
            contract = json.loads(self.original_payloads(cost)["capsule/CONTRACT.json"])
            models = [model for model in contract["models"] if model["id"] == context_id]
            if len(models) != 1:
                raise ValueError("context absent from original twelve-context cut")
            model, values = models[0], {}
            for name, record in model["arrays"].items():
                value = self._arrays[context_id + "__" + name].copy()
                capture["restore__" + context_id + "__" + name] = value
                cost["context_copies"] += 1
                cost["context_copy_bytes"] += value.nbytes
                cost["context_rehashed_bytes"] += value.nbytes
                if self.codec.array_record(value) != record:
                    raise ValueError("original context array was rebound: " + name)
                values[name] = value
            # The original constructor validates native geometry/clock/R/state;
            # it neither initializes nor advances a replacement prefix.
            cost["original_engine_constructor_attempts"] += 1
            result = self.legacy.Engine(model, values)
            capture.update({"restored__" + context_id + "__" + name: value for name, value in result.a.items()})
            return result
        finally:
            cost["context_restore_seconds"] += time.perf_counter() - began
            cost["context_restore_cpu_seconds"] += time.process_time() - cpu
