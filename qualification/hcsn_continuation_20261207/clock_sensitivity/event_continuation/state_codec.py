"""Distinct complete-state schema for the new event-history research profile."""
import copy
import io
import json
from pathlib import Path
import zipfile

import numpy as np

from event_stream import EventHistoryV1, canonical, sha


SCHEMA = "hepta.event-coordinate-dynamics-capsule.v1"


def read(path, maximum):
    path = Path(path)
    if path.stat().st_size > maximum:
        raise ValueError("event_capsule_file_extent")
    return path.read_bytes()


def components(codec, contract):
    return {**codec.components(contract),
            "event_profile": sha(canonical(contract["event_profile"])),
            "input_history": sha(canonical(contract["input_history"]))}


def identity(folder, anchor_path):
    folder = Path(folder)
    return {"schema": SCHEMA, "manifest_sha256": sha(read(folder / "MANIFEST.json", 4096)),
            "anchor_sha256": sha(read(anchor_path, 32768))}


def load(folder, anchor_path, expected, codec):
    folder = Path(folder)
    if identity(folder, anchor_path) != expected:
        raise ValueError("event_capsule_identity")
    anchor = json.loads(read(anchor_path, 32768))
    manifest = json.loads(read(folder / "MANIFEST.json", 4096))
    if set(manifest) != {"CONTRACT.json", "arrays.npz"}:
        raise ValueError("event_capsule_manifest")
    payloads = {n: read(folder / n, 512 * 1024 if n == "CONTRACT.json" else 64 * 1024 * 1024) for n in manifest}
    if any(sha(payloads[n]) != h for n, h in manifest.items()):
        raise ValueError("event_capsule_file_integrity")
    contract = json.loads(payloads["CONTRACT.json"])
    if contract.get("schema") != SCHEMA or anchor.get("schema") != SCHEMA:
        raise ValueError("event_capsule_schema")
    with zipfile.ZipFile(io.BytesIO(payloads["arrays.npz"])) as archive:
        members = archive.infolist()
        if (len(members) > 512 or len({m.filename for m in members}) != len(members) or
                sum(m.file_size for m in members) > 64 * 1024 * 1024):
            raise ValueError("event_capsule_expanded_extent")
    with np.load(io.BytesIO(payloads["arrays.npz"]), allow_pickle=False) as data:
        arrays = dict(data)
    roster = set()
    for model in contract["models"]:
        if not codec.required(model).issubset(model["arrays"]):
            raise ValueError("event_capsule_required_arrays")
        for name, record in model["arrays"].items():
            key = model["id"] + "__" + name
            if key in roster or key not in arrays or codec.array_record(arrays[key]) != record:
                raise ValueError("event_capsule_array_identity")
            roster.add(key)
            if arrays[key].dtype.kind == "f" and not np.isfinite(arrays[key]).all():
                raise ValueError("event_capsule_nonfinite_state")
    if set(arrays) != roster or anchor["components"] != components(codec, contract):
        raise ValueError("event_capsule_complete_components")
    if anchor["manifest_sha256"] != expected["manifest_sha256"] or anchor["model_ids"] != [m["id"] for m in contract["models"]]:
        raise ValueError("event_capsule_anchor_binding")
    if codec.environment() != contract["environment"]:
        raise ValueError("runtime_environment_changed")
    history = EventHistoryV1.from_record({**contract["input_history"],
                                         "checkpoint_sha256": expected["manifest_sha256"]})
    if anchor["history"] != history.record():
        raise ValueError("event_capsule_history_binding")
    return contract, arrays, history


def save(output, backend, stream):
    output = Path(output)
    folder = output / "capsule"
    folder.mkdir(parents=True, exist_ok=False)
    contract = copy.deepcopy(backend.contract)
    contract["schema"] = SCHEMA
    models, arrays = [], {}
    for engine in backend.engines:
        meta, values = engine.export()
        meta["arrays"] = {n: backend.codec.array_record(v) for n, v in values.items()}
        models.append(meta)
        arrays.update({meta["id"] + "__" + n: v for n, v in values.items()})
    contract["models"] = models
    contract["checkpoint_seconds"] = models[0]["tick"] * models[0]["dt"]
    contract["resume_checkpoints"] = []
    placeholder = EventHistoryV1.bind("0" * 64, stream, backend.time_ns).record()
    placeholder.pop("checkpoint_sha256")
    contract["input_history"] = placeholder
    (folder / "CONTRACT.json").write_bytes(canonical(contract) + bytes((10,)))
    buffer = io.BytesIO()
    np.savez_compressed(buffer, **arrays)
    (folder / "arrays.npz").write_bytes(buffer.getvalue())
    manifest = {n: sha((folder / n).read_bytes()) for n in ("CONTRACT.json", "arrays.npz")}
    (folder / "MANIFEST.json").write_bytes(canonical(manifest) + bytes((10,)))
    history = EventHistoryV1.bind(sha((folder / "MANIFEST.json").read_bytes()), stream, backend.time_ns)
    anchor = {"schema": SCHEMA, "manifest_sha256": history.checkpoint_sha256,
              "components": components(backend.codec, contract), "history": history.record(),
              "model_ids": [m["id"] for m in models], "adoption_status": "HOLD",
              "restoration_authority": "UNANCHORED_RESEARCH_ONLY"}
    (output / "ANCHOR.json").write_bytes(canonical(anchor) + bytes((10,)))
    return identity(folder, output / "ANCHOR.json")
