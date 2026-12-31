"""Export the pinned numerical stem and full F64 sequences, without adoption.

The released NPZ names the hia-f64 backend.  The oracle here is an explicit new
numpy profile made by the original Stem constructor with identical parameters.
Synthetic probes test arithmetic; they are not phone labels or language data.
"""
from pathlib import Path
import argparse
import hashlib
import io
import json
import struct
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "upstream"))
from tools.hcsn.leased_stem_20261230.model import Stem

NPZ_SHA = "a6033e935f82dbb06b7c54c66f9ec9e7103404314e0f5670a09ebcc216f5614e"
SOURCE_REF = "a344ea8e4c45f4105bd9aa1bc7ac6109be872c24"
MODEL_MAGIC = b"HCSNLSJ1"
FIXTURE_MAGIC = b"HCSNREF1"
ATOL = 3e-12
RTOL = 3e-12


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(path):
    path = Path(path)
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def save(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def text(value):
    raw = value.encode("utf-8")
    assert 0 < len(raw) <= 16384
    return struct.pack("<I", len(raw)) + raw


def arrays_for(model):
    names = ["input_projection.weight", "input_projection.bias"]
    for i in range(2):
        for site in ("drive", "time", "gate", "out"):
            names.extend((f"blocks.{i}.{site}.weight", f"blocks.{i}.{site}.bias"))
    arrays = [(n, model.core[n]) for n in names]
    return arrays + [("readout", model.readout), ("rates", model.rates),
                     ("memory_weights", model.memory_weights)]


def export_model(path, model, released, original):
    """All dense/readout values retain F32 storage; memory rates/weights F64."""
    c = model.config
    assert (c.input_dim, c.width, c.layers, len(model.rates)) == (32, 64, 2, 15)
    assert model.readout.shape == (28, 71) and c.bias and c.scan_mode == "sequential"
    numeric = struct.pack("<8I6d", 32, 64, 2, 28, 15, 71, 316,
                          int(model.exact_receipt), c.dt_min, c.dt_max, c.rms_eps,
                          c.initial_boundary, c.initial_ready, c.effective_residual_scale)
    metadata = [
        sha(original), released.identity, released.core_id, released.runtime,
        released.backend, model.encoder, model.contract, model.config_json,
        model.identity, model.core_id,
    ]
    result = bytearray(MODEL_MAGIC + struct.pack("<I", 1) + numeric)
    result += struct.pack("<I", len(metadata))
    for value in metadata:
        result += text(value)
    arrays = arrays_for(model)
    result += struct.pack("<I", len(arrays))
    core_hash = hashlib.sha256(b"HCSNLSJ1CORE\n" + numeric +
                               text(model.encoder) + text(model.config_json))
    layout, counts = [], {"float32": 0, "float64": 0}
    for name, array in arrays:
        dtype = "<f8" if name in ("rates", "memory_weights") else "<f4"
        a = np.ascontiguousarray(array, dtype=dtype)
        assert np.isfinite(a).all()
        code = 2 if dtype == "<f8" else 1
        record = text(name) + struct.pack("<II", code, a.ndim)
        record += struct.pack("<" + "I" * a.ndim, *a.shape)
        record += struct.pack("<II", a.size, a.nbytes)
        data_offset = len(result) + len(record)
        record += a.tobytes()
        result += record
        if name != "readout":
            core_hash.update(record)
        counts["float64" if code == 2 else "float32"] += a.size
        layout.append({"name": name, "shape": list(a.shape), "dtype": dtype,
                       "byte_offset": data_offset, "bytes": a.nbytes,
                       "sha256": sha(a.tobytes())})
    assert counts == {"float32": 37380, "float64": 30}
    with path.open("xb") as stream:
        stream.write(result)
    return {
        "payload": pin(path), "metadata_order": [
            "origin_npz_sha256", "origin_model_id", "origin_core_id",
            "origin_runtime_id", "origin_backend", "encoder", "contract",
            "config_json", "numpy_reference_model_id", "numpy_reference_core_id"],
        "numeric_header": {"input": 32, "width": 64, "layers": 2, "output": 28,
                           "modes": 15, "features": 71, "continuous_state": 316},
        "parameter_counts": counts, "layout": layout,
        "portable_core_payload_sha256": core_hash.hexdigest(),
        "source_backend": released.backend, "execution_backend": "java-strict-f64-reference-v1",
        "python_reference_backend": model.backend,
        "python_reference_model_id": model.identity,
        "python_reference_core_id": model.core_id,
        "source_identity_reused_for_java_state": False,
        "semantic_labels_or_training": False,
    }


def sequences():
    cases = []
    x = np.zeros((128, 32))
    cases.append(("zero_inputs_zero_elapsed", x, np.zeros(128)))
    x = np.zeros((64, 32))
    for i in range(64):
        x[i, i % 32] = -1. if i % 2 else 1.
    cases.append(("signed_coordinate_impulses", x, np.full(64, .125)))
    rng = np.random.default_rng(812030)
    x = rng.uniform(-1, 1, (256, 32))
    x[:, 0] = rng.choice([-1., 0., 1.], 256)
    cases.append(("dense_bounded_synthetic", x, rng.uniform(0, 7, 256)))
    x = rng.uniform(-1, 1, (64, 32))
    x[:, 0] = np.resize([1., 0., 0., -1., 0., 0., 0., 0.], 64)
    times = np.resize([0., 1e-15, 1e-12, 1e-8, 1e-4, 1., 100., 1e6], 64)
    cases.append(("elapsed_and_receipt_edges", x, times))
    x = np.zeros((64, 32))
    x[:, 0] = np.resize([1., 0., -1., 0.], 64)
    x[:, 7] = np.resize([-1., 1.], 64)
    cases.append(("receipt_frontier_with_zero_elapsed", x, np.zeros(64)))
    x = rng.uniform(-1, 1, (768, 32))
    x[:, 0] = 0
    x[::127, 0] = np.resize([-1., 1.], len(x[::127]))
    cases.append(("long_continuous_trajectory", x, np.full(768, .01)))
    return cases


def write_reference(path, stem, cases):
    counts = {"sequences": len(cases), "events": 0, "numeric_scalars": 0}
    rows = []
    with path.open("xb") as stream:
        stream.write(FIXTURE_MAGIC + struct.pack("<Idd", len(cases), ATOL, RTOL))
        for name, inputs, elapsed in cases:
            state = stem.initial()
            stream.write(text(name) + struct.pack("<I", len(inputs)))
            for x, dt in zip(inputs, elapsed, strict=True):
                output, state, features = stem.step(x, state, elapsed=float(dt))
                packed = np.r_[state.boundary.ravel(), state.ready.ravel(), state.memory.ravel()]
                assert len(packed) == 316 and len(features) == 71
                for a in (x, np.array([dt]), output, packed, features):
                    stream.write(np.ascontiguousarray(a, dtype="<f8").tobytes())
                stream.write(struct.pack("<qdIq", state.cursor, state.physical_time,
                                         state.receipt & 0xffffffff, state.receipt_cursor))
                counts["events"] += 1
                counts["numeric_scalars"] += 316 + 71 + 28
            rows.append({"name": name, "events": len(inputs), "final_cursor": state.cursor,
                         "final_physical_time": state.physical_time,
                         "final_receipt": state.receipt,
                         "final_receipt_cursor": state.receipt_cursor})
    return {"artifact": pin(path), "counts": counts, "sequences": rows,
            "atol": ATOL, "rtol": RTOL, "all_inputs_synthetic": True,
            "oracle_source_modified": False, "oracle_backend": stem.backend,
            "model_id": stem.identity, "core_id": stem.core_id,
            "all_state_and_feature_and_output_coordinates_checked": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir()
    source_path = ROOT / "upstream/tools/hcsn/leased_stem_20261230/hepta_hcsn_leased_stem_v1.npz"
    raw = source_path.read_bytes()
    assert sha(raw) == NPZ_SHA
    released = Stem.loads(raw)
    assert released.backend == "hia-f64" and released.exact_receipt
    oracle = Stem(released.config, released.core, released.readout, released.rates,
                  released.memory_weights, encoder=released.encoder, backend="numpy",
                  parent=released.identity, contract=released.contract,
                  exact_receipt=released.exact_receipt)
    assert oracle.core_id != released.core_id and oracle.identity != released.identity
    model = export_model(args.out / "leased-stem-java-f64.bin", oracle, released, raw)
    reference = write_reference(args.out / "sequences-f64.bin", oracle, sequences())
    # Tiny deterministic changes are identity-test fixtures, not trained candidates.
    readout = oracle.readout.copy()
    readout[0, -1] += np.float32(.125)
    readout_only = oracle.replace_readout(readout)
    core = dict(oracle.core)
    value = core["blocks.0.drive.bias"].copy()
    value[0] += np.float32(1e-4)
    core["blocks.0.drive.bias"] = value
    changed_core = Stem(oracle.config, core, oracle.readout, oracle.rates, oracle.memory_weights,
                        encoder=oracle.encoder, backend="numpy", parent=oracle.identity,
                        contract=oracle.contract, exact_receipt=oracle.exact_receipt)
    assert readout_only.core_id == oracle.core_id and changed_core.core_id != oracle.core_id
    identity_fixtures = {
        "readout_only": export_model(args.out / "fixture-readout-only.bin", readout_only, released, raw),
        "changed_core": export_model(args.out / "fixture-changed-core.bin", changed_core, released, raw),
    }
    identity_fixtures["declared_scope"] = "Synthetic loader/state-identity tests only; not adoption or task improvement."
    manifest = {"schema": "hepta.leased-stem.java-f64.export.v1", "pass": True,
                "source_ref": SOURCE_REF, "source_npz": pin(source_path), "model": model,
                "reference": reference, "identity_fixtures": identity_fixtures,
                "state_layout": {"boundary": [0, 128], "ready": [128, 256], "theta": [256, 316]},
                "phone_calls": 0, "gpu_calls": 0, "native_HIA_calls": 0,
                "original_HIA_backend_executed": False, "weights_trained": False,
                "original_model_source": pin(ROOT / "upstream/tools/hcsn/leased_stem_20261230/model.py"),
                "exporter": pin(Path(__file__))}
    save(args.out / "EXPORT-MANIFEST.json", manifest)
    print(json.dumps({"pass": True, "manifest": pin(args.out / "EXPORT-MANIFEST.json"),
                      "counts": reference["counts"], "parameter_counts": model["parameter_counts"]}))


if __name__ == "__main__":
    main()
