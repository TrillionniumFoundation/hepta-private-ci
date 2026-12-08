"""Exact old TRAIN inputs/heads/end states; no regeneration or implicit refitting."""
import hashlib
import io
import json
from pathlib import Path
import time
import zipfile

import numpy as np

from original_cut import PREFIX, source_module

DESCRIPTORS_SHA = "91373b8f0701be45206952ef72db5244749f0ac8cf1384262ecbd93538c0523c"
OLD_BASE = Path("/home/qian-qi/hepta-cells-ca1a-clock-20261207-audit/v2")
TRAIN = "observability_train_controlled_v2/results/"
HEADS = "supervised_coefficient_basis_fit_v1/results/"
SEEDS = (930823, 930827)
MODELS = (860201, 860203)
BACKENDS = ("hcsn", "tanh", "ordinary_linear")
MESHS = ("0.025", "0.0125")


def empty_input_cost():
    return {k: 0 for k in ("file_bytes", "npy_member_bytes", "decoded_arrays", "decoded_bytes",
        "decoded_target_positions", "finite_positions", "raw_hash_bytes", "old_final_arrays",
        "seconds", "cpu_seconds", "event_decodes")}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact_file(path, expected, cost, size=None):
    with Path(path).open("rb") as handle:
        raw = handle.read((size if size is not None else 32 * 1024 * 1024) + 1)
    cost["file_bytes"] += len(raw)
    if (size is not None and len(raw) != size) or len(raw) > 32 * 1024 * 1024 or sha(raw) != expected:
        raise ValueError("frozen old input file identity: " + str(path))
    return raw


def array_from_npy(body, record, capture, cost):
    if len(body) != record["npy_bytes"] or sha(body) != record["npy_sha256"]:
        raise ValueError("complete selected original NPY member identity")
    cost["npy_member_bytes"] += len(body)
    value = np.load(io.BytesIO(body), allow_pickle=False)
    capture["old_selected__" + record["key"]] = value
    cost["decoded_arrays"] += 1
    cost["decoded_bytes"] += value.nbytes
    raw = value.tobytes(order="C")
    cost["raw_hash_bytes"] += len(raw)
    cost["finite_positions"] += value.size
    if (value.dtype.str != record["dtype"] or list(value.shape) != record["shape"]
            or len(raw) != record["bytes"] or sha(raw) != record["raw_sha256"]
            or not np.isfinite(value).all()):
        raise ValueError("decoded old full array identity")
    if record["key"].endswith("__target_10"):
        cost["decoded_target_positions"] += value.size
    value.setflags(write=False)
    return value


class FrozenTrain:
    @classmethod
    def read(cls, base, cut, source_root, capture, load_cost, cost):
        began, cpu = time.perf_counter(), time.process_time()
        try:
            here = Path(__file__).resolve().parent
            raw = exact_file(here / "reuse_inspection_v1/restored/REUSE-DESCRIPTORS.json", DESCRIPTORS_SHA, cost)
            descriptors = json.loads(raw)
            bodies = {}
            for record in descriptors["source_files"]:
                relative = Path(record["path"]).relative_to(OLD_BASE)
                bodies[str(relative)] = exact_file(Path(base) / relative, record["sha256"], cost, record["bytes"])
            result = cls()
            result.arrays, result.events, result.old_final = {}, {}, {}
            if len(descriptors["arrays"]) != 50:
                raise ValueError("fixed fifty-array old input roster")
            for archive in (TRAIN + "TRAIN.npz", HEADS + "BASIS_HEADS.npz"):
                with zipfile.ZipFile(io.BytesIO(bodies[archive])) as saved:
                    for record in descriptors["arrays"]:
                        if record["archive"] == archive:
                            key = record["key"]
                            if key in result.arrays:
                                raise ValueError("duplicate frozen old input key")
                            result.arrays[key] = array_from_npy(saved.read(key + ".npy"), record, capture, cost)
            module = source_module("kinetic_event_stream", Path(source_root) / PREFIX / "event_continuation/event_stream.py")
            original_prefix = cut.event_prefix(capture, load_cost)
            origin = json.loads(cut.original_payloads(load_cost)["capsule/CONTRACT.json"])
            origin = {m["id"]: m for m in origin["models"]}
            result.prefix = original_prefix
            for seed in SEEDS:
                name = TRAIN + f"TRAIN-{seed}.events"
                expected = json.loads(bodies[TRAIN + "MANIFEST.json"])[f"TRAIN-{seed}.events"]
                stream = module.EventStreamV1.from_bytes(bodies[name], expected)
                cost["event_decodes"] += 1
                event = stream.raw()
                capture[f"event__{seed}"] = event
                if (event.shape != (4, 104, 5) or stream.members != tuple(f"original-900101-row-{i}" for i in range(4))
                        or event[:, :40].tobytes() != original_prefix.tobytes()):
                    raise ValueError("complete original prefix and member identity")
                result.events[seed] = event
                result.old_final[seed] = result._final(Path(base), seed, bodies, cut, origin, capture, cost)
            return result
        finally:
            cost["seconds"] += time.perf_counter() - began
            cost["cpu_seconds"] += time.process_time() - cpu

    @staticmethod
    def _final(base, seed, bodies, cut, origin, capture, cost):
        manifest = json.loads(bodies[TRAIN + "MANIFEST.json"])
        stem = f"state-{seed}/"
        raw = {name: exact_file(base / TRAIN / (stem + name), manifest[stem + name], cost)
            for name in ("ANCHOR.json", "capsule/CONTRACT.json", "capsule/MANIFEST.json", "capsule/arrays.npz")}
        contract, local = json.loads(raw["capsule/CONTRACT.json"]), json.loads(raw["capsule/MANIFEST.json"])
        if local != {n: sha(raw["capsule/" + n]) for n in ("CONTRACT.json", "arrays.npz")}:
            raise ValueError("old final manifest closure")
        result, keys = {}, set()
        with np.load(io.BytesIO(raw["capsule/arrays.npz"]), allow_pickle=False) as data:
            for model in contract["models"]:
                identifier = model["id"]
                if identifier not in origin or model["backend"] not in ("hcsn", "ordinary_linear") or model["tick"] != 104 * model["input_factor"]:
                    raise ValueError("old final exact model clock/roster")
                values = {}
                for name, identity in model["arrays"].items():
                    key = identifier + "__" + name
                    value = data[key]
                    capture["old_final__" + str(seed) + "__" + key] = value
                    cost["old_final_arrays"] += 1
                    cost["decoded_arrays"] += 1
                    cost["decoded_bytes"] += value.nbytes
                    cost["raw_hash_bytes"] += value.nbytes
                    cost["finite_positions"] += value.size
                    if cut.codec.array_record(value) != identity or not np.isfinite(value).all():
                        raise ValueError("old final complete array identity")
                    if not name.startswith(("fast.", "eligibility.", "slow.")) and origin[identifier]["arrays"].get(name) != identity:
                        raise ValueError("old final changed original static parameter")
                    values[name] = value
                    keys.add(key)
                result[identifier] = values
            if set(data.files) != keys or len(result) != 8:
                raise ValueError("old final full state closure")
        return result

    def old_feature(self, seed, model):
        return np.asarray([self.arrays[f"{seed}__{model}__{dt}__aligned"] for dt in MESHS])

    def old_head(self, seed, model):
        prefix = f"{seed}__{model}__provisional_"
        return {name: self.arrays[prefix + suffix] for name, suffix in (
            ("weights", "weights"), ("scale", "scale"), ("units", "target_scale"), ("prediction", "train_prediction"))}
