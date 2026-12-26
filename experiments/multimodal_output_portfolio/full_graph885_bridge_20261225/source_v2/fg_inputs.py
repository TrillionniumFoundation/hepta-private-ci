"""Portable qualification input words; training never regenerates the fixture."""
import hashlib
import io
import json
from pathlib import Path
import numpy as np
from fg_parameters import SHAPES, admit, identity
from fg_retention import encoded, write_complete

EXTRA = {"observed": ((2, 64), "<f8"), "mean": ((64,), "<f8"),
         "signal_weight": ((15, 2), "<f8"), "signal_bias": ((2,), "<f8"),
         "law_weight": ((64, 3), "<f8"), "law_bias": ((3,), "<f8"),
         "law_labels": ((3,), "<i8"), "law_templates": ((3, 32), "<f8")}

def source_sha():
    return hashlib.sha256((Path(__file__).parent / "SOURCE_MANIFEST.json").read_bytes()).hexdigest()

def save_inputs(store, parameters, observed, mean, signal, provider):
    admit(parameters)
    arrays = {"parameter_" + name: parameters[name] for name in SHAPES}
    arrays.update(observed=observed, mean=mean, signal_weight=signal.weight,
        signal_bias=signal.bias, law_weight=provider.weight, law_bias=provider.bias,
        law_labels=provider.labels, law_templates=provider.missing_templates)
    entries = {}
    for name, value in arrays.items():
        buffer = io.BytesIO()
        np.save(buffer, value, allow_pickle=False)
        raw = buffer.getvalue()
        if len(raw) > 65536:
            raise ValueError("Portable input file bound exceeded")
        write_complete(store.root / "COHORT" / (name + ".npy"), raw)
        store.bytes += len(raw)
        entries[name] = {"path": name + ".npy", "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw), "shape": list(value.shape), "dtype": value.dtype.str}
    index = {"schema": "hepta.full885.fixed-development-inputs.v2",
        "source_manifest_sha256": source_sha(), "parameter_id": identity(parameters),
        "signal_id": signal.identity(), "provider_id": provider.identity(),
        "context_count": 2, "scope": "previously exposed public synthetic development fixture",
        "new_contexts": False, "confirmation517_reads": 0, "files": entries}
    raw = encoded(index)
    write_complete(store.root / "COHORT" / "INDEX.json", raw)
    store.bytes += len(raw)
    store.event("portable_inputs_retained", {"files": len(entries),
        "index_sha256": hashlib.sha256(raw).hexdigest()})
    return index

def restore_inputs(root, reference):
    root = Path(root)
    raw = (root / "INDEX.json").read_bytes()
    index = json.loads(raw)
    if (index["schema"] != "hepta.full885.fixed-development-inputs.v2"
            or index["source_manifest_sha256"] != source_sha()
            or index["context_count"] != 2 or index["new_contexts"] is not False
            or index["confirmation517_reads"] != 0):
        raise ValueError("Different fixed development input contract")
    expected = {"parameter_" + name: (shape, "<f8") for name, shape in SHAPES.items()}
    expected.update(EXTRA)
    if set(index["files"]) != set(expected):
        raise ValueError("Exactly seventeen portable arrays are required")
    arrays = {}
    for name, (shape, dtype) in expected.items():
        item = index["files"][name]
        if item["path"] != name + ".npy":
            raise ValueError("Wrong portable member path")
        path = root / item["path"]
        if path.is_symlink() or not path.resolve(strict=True).is_relative_to(root.resolve()):
            raise ValueError("Unsafe portable input")
        data = path.read_bytes()
        if (len(data) > 65536 or len(data) != item["bytes"]
                or hashlib.sha256(data).hexdigest() != item["sha256"]):
            raise ValueError("Portable input words changed before decode")
        array = np.load(io.BytesIO(data), allow_pickle=False)
        if (type(array) is not np.ndarray or array.shape != shape
                or array.dtype.str != dtype or list(shape) != item["shape"]
                or dtype != item["dtype"] or not np.isfinite(array).all()
                or not array.flags.c_contiguous):
            raise ValueError("Portable array type or shape differs")
        arrays[name] = array
    parameters = {name: arrays["parameter_" + name] for name in SHAPES}
    admit(parameters)
    signal = reference.signal.FrozenVisibleKernel(arrays["signal_weight"], arrays["signal_bias"])
    provider = reference.dep.target_law.FrozenAffineLawMap(arrays["law_weight"],
        arrays["law_bias"], arrays["law_labels"], arrays["law_templates"])
    if (identity(parameters) != index["parameter_id"] or signal.identity() != index["signal_id"]
            or provider.identity() != index["provider_id"]):
        raise ValueError("Restored parameter or immutable-law identity differs")
    return parameters, arrays["observed"], arrays["mean"], signal, provider
