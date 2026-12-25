"""Read retained first-attempt artifacts. Import no model or qualification code."""

import collections
import hashlib
import io
import json
import os
from pathlib import Path
import zipfile

import numpy as np
from PIL import Image


ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "publication_results/experiments/multimodal_output_portfolio/native_prepared400_20261225/results/first_v1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify_bytes(data, expected):
    assert len(data) == expected["bytes"]
    assert digest(data) == expected["sha256"]


def archive(name, manifest):
    path = ROOT / name
    raw = path.read_bytes()
    with zipfile.ZipFile(path) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        assert z.testzip() is None
        files = json.loads(z.read(manifest))["files"]
        assert set(z.namelist()) == set(files) | {manifest}
        for member, expected in files.items():
            verify_bytes(z.read(member), expected)
    attrs = {key: os.getxattr(path, key).decode() for key in os.listxattr(path)}
    return {"file": name, "bytes": len(raw), "sha256": digest(raw),
            "payloads_rehashed": len(files), "library_xattrs": attrs}


def flat_state(state):
    return np.concatenate([np.asarray(state[name], dtype=np.float64).reshape(-1)
                           for name in ("boundary", "active", "age", "escape")])


def main():
    originals = [
        archive("hepta_prepared400_prepare_first_20261225.zip", "OUTER_FILE_MANIFEST.json"),
        archive("native_gate_v1/prepared400_native_first.original.zip", "MANIFEST.json"),
        archive("hepta_prepared400_numpy_first_20261225.zip", "OUTER_FILE_MANIFEST.json"),
        archive("native_gate_v1/prepared400_final_source.original.zip", "MANIFEST.json"),
    ]
    handoff = json.loads((ROOT / "PUBLIC_RESULTS_HANDOFF.json").read_text())
    for member, expected in handoff["files"].items():
        verify_bytes((Path(handoff["public_overlay"]) / member).read_bytes(), expected)
    for member, expected in handoff["final_changed_files"].items():
        verify_bytes((Path(handoff["final_source_root"]) / member).read_bytes(), expected)
        assert digest((ROOT / "source" / member).read_bytes()) == expected["tested_sha256"]
    q_bytes = (PUBLIC / "NUMPY_QUALIFICATION.json").read_bytes()
    q = json.loads(q_bytes)
    maxima = collections.defaultdict(float)
    coordinates = 0
    cases = 0
    routes = collections.Counter()
    cap39 = 0
    with zipfile.ZipFile(ROOT / "hepta_prepared400_numpy_first_20261225.zip") as z:
        assert z.read("science/qualification.json") == q_bytes
        science = json.loads(z.read("science/FILE_MANIFEST.json"))["files"]
        for member, expected in science.items():
            verify_bytes(z.read("science/" + member), expected)
        for record in q["cases"]:
            stem = f"science/{record['panel']}/case{record['observation']:02d}_route{record['route_index']:02d}/"
            saved = json.loads(z.read(stem + "COMPARISON.json"))
            assert saved == record
            native_bytes = z.read(stem + "native.original.json")
            verify_bytes(native_bytes, record["native_stdout"])
            verify_bytes(z.read(stem + "request.original.hcsnp"), record["request"])
            native = json.loads(native_bytes)
            with np.load(io.BytesIO(z.read(stem + "reference_arrays.npz")), allow_pickle=False) as arrays:
                for field, expected in record["errors"].items():
                    ref = arrays[field]
                    actual = flat_state(native[field]) if field in ("state", "initial_state") else np.asarray(native[field], dtype=np.float64)
                    assert actual.shape == ref.shape and np.isfinite(actual).all() and np.isfinite(ref).all()
                    difference = np.abs(actual - ref)
                    scaled = difference / np.maximum(1.0, np.maximum(np.abs(ref), np.abs(actual)))
                    error = {"coordinates": actual.size, "max_absolute": float(difference.max()), "max_scaled": float(scaled.max())}
                    assert error == expected, (stem, field, error, expected)
                    assert error["max_scaled"] <= q["fixed_scaled_tolerance"]
                    coordinates += actual.size
                    maxima[field] = max(maxima[field], error["max_scaled"])
                assert np.array_equal(arrays["reference_image_u8"], np.asarray(native["image_u8"], dtype=np.uint8))
                token = min(9, int(np.searchsorted(np.cumsum(arrays["token_probabilities"]), native["token_uniform"], side="right")))
                assert token == native["sampled_token"]
            png = z.read(stem + "native.png")
            verify_bytes(png, record["native_png"])
            with Image.open(io.BytesIO(png)) as image:
                assert image.mode == "L" and image.size == (8, 8)
                assert np.array_equal(np.asarray(image).reshape(-1), native["image_u8"])
            assert z.read(stem + "native.token.txt").decode() == str(native["sampled_token"])
            assert native["route"] == record["route"]
            depth = len(native["route"])
            tests = native["caller_declared_root_tests"]
            work = 3 + 16 * depth + tests
            assert native["charged_units"] == record["charged_units"] == work <= 39
            assert native["remaining_units"] == 39 - work
            assert native["executed_ticks"] == 16 * depth
            assert [native[k] for k in ("initialization_calls", "paired_head_calls", "legacy_actor_calls", "linear_critic_calls")] == [1, 1, 0, 0]
            assert record["reference_spy"] == dict(actor_calls=0, head_calls=1, initial_calls=1, tick_calls=16 * depth)
            assert record["passed"] and not record["failures"]
            cases += 1
            routes[record["route_index"]] += 1
            cap39 += work == 39
    assert cases == q["completed_cases"] == 56
    assert coordinates == q["compared_continuous_coordinates"] == 53368
    assert max(maxima.values()) == q["maximum_scaled_error"]
    result = {
        "schema": "hepta.prepared400.root-retained-readback.v1",
        "tested_source_commit": handoff["source_commit"],
        "qualification_sha256": digest(q_bytes), "originals": originals,
        "public_members_rehashed": len(handoff["files"]),
        "changed_final_members_rehashed": len(handoff["final_changed_files"]),
        "science_members_rehashed": len(science), "saved_cases": cases,
        "continuous_coordinates_recomputed": coordinates,
        "field_maximum_scaled_errors": dict(maxima), "route_case_counts": dict(routes),
        "cap39_cases": cap39, "saved_png_u8_token_checks": cases,
        "model_imports": 0, "model_calls": 0, "qualification_rerun": False,
        "final_source_retested": False,
        "reader_definition_correction": "ROOT_READBACK_DEFINITION_CORRECTION.json",
        "scope": "Independent archive/hash checks and saved numeric/discrete output comparison only; no physical dynamics recomputed."
    }
    output = ROOT / "ROOT_RETAINED_READBACK.json"
    with output.open("x") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"saved_cases": cases, "coordinates": coordinates,
                      "max_scaled_error": max(maxima.values()), "model_calls": 0}))


if __name__ == "__main__":
    main()
