"""Mechanical export from retained originals; no NumPy, model, RNG or HIA call."""
import argparse
import io
import json
from pathlib import Path
import struct
import zipfile
from floor400_io import (ARRAY_SHA, CLOSURE_SHA, ELF_SHA, INTEGRATION_SHA, MODEL_ID,
                         NPZ_REFERENCE_SHA, OLD_RESULT_SHA, POLICY_ID, PROFILE, SHAPES,
                         WORKLOAD_SHA, checked, json_bytes, read_bounded, retained_arrays,
                         sha, source_identity, write_new)


def prepare(options):
    source = source_identity(Path(__file__).resolve().parent, options.source_manifest_sha256)
    raw = checked(read_bounded(options.integration_zip, 10 * 1024**2), INTEGRATION_SHA, 9333424)
    prefix = "hia_full400_native_integration_20261225/"
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        nested = checked(archive.read(prefix + "frozen_inputs/weighted_floor_complete_recovery_v2.zip"), CLOSURE_SHA, 9047641)
        native = checked(archive.read(prefix + "frozen_inputs/native/native.so"), ELF_SHA, 13720)
        workload = checked(archive.read(prefix + "full400_integration_v2/WORKLOAD.json"), WORKLOAD_SHA)
        reference = checked(archive.read(prefix + "full400_integration_v2/runs/first_qualification/result/ACTUAL_ARRAYS.npz"), NPZ_REFERENCE_SHA, 666946)
        original_result = checked(archive.read(prefix + "full400_integration_v2/runs/first_qualification/result/QUALIFICATION.json"), OLD_RESULT_SHA, 1030726)
    with zipfile.ZipFile(io.BytesIO(nested)) as archive:
        arrays = checked(archive.read("weighted_root_control_20261225/results/local_public_synthetic_v1/RETAINED_ARRAYS.npz"), ARRAY_SHA, 1063838)
    values = retained_arrays(arrays)
    signal = sha(b"hepta.weighted.visible.kernel.v1" + values["visible_kernel_weight"] + values["visible_kernel_bias"])
    identity = b"hepta.fixed-runtime-model.v1" + b"".join(k.encode() + values[k] for k in SHAPES)
    if sha(identity + values["mean"] + signal.encode()) != MODEL_ID:
        raise ValueError("full original model identity differs")
    if sha(values["observed"]) != "c95994a28ba54bca32bd2272165b91ddb38e309d49abc4c87ff32a12c3925689":
        raise ValueError("the two retained observations differ")
    model = (b"HCSNO002" + struct.pack(">II", 2, 1) + bytes.fromhex(ARRAY_SHA) * 2
             + b"".join(values[k] for k in ("mean", "encoder_w", "encoder_b", "body", "adapter", "head_w", "head_b")))
    floor = (b"HCSNF001" + struct.pack(">II", 1, 40)
             + b"".join(bytes.fromhex(s) for s in (sha(model), ARRAY_SHA, MODEL_ID, POLICY_ID, signal, ELF_SHA))
             + b"".join(values[k] for k in ("driver_raw", "visible_kernel_weight", "visible_kernel_bias", "actor_w", "actor_b", "observed")))
    if len(model) != 7208 or len(floor) != 1952:
        raise ValueError("new exact envelope length differs")
    cases = json.loads(workload)["cases"]
    if len(cases) != 172:
        raise ValueError("retained complete finite workload differs")
    options.output.mkdir(parents=True, exist_ok=False)
    payload = {"model.hcsno": model, "floor.hcsnf": floor, "native.so": native,
               "reference/ACTUAL_ARRAYS.npz": reference, "reference/QUALIFICATION.json": original_result,
               "reference/WORKLOAD.json": workload}
    rows = []
    for number, case in enumerate(cases):
        pixels = values["observed"][512 * case["context"]:512 * (case["context"] + 1)]
        source_id = sha(b"hepta.floor400.retained-context.v1" + pixels)
        request = (b"HCSNFQ01" + struct.pack(">II", 1, 40) + bytes.fromhex(source_id)
                   + bytes.fromhex(sha(model)) + bytes.fromhex(sha(floor)) + pixels
                   + bytes(case["actor_buckets"]) + bytes(6)
                   + struct.pack("<ddd", *case["result_uniforms"], 0.375))
        if len(request) != 656:
            raise ValueError("new request length differs")
        name = f"requests/positive_{number:03d}.hcsnfr"
        payload[name] = request
        rows.append({"name": f"positive_{number:03d}", "request": name, "kind": "positive",
                     "bridge_mode": "actual", "old_case": case})
    first = payload[rows[0]["request"]]
    deep = next(payload[row["request"]] for row in rows if len(row["old_case"]["path"]) == 2)
    negative = [
        ("cap38", "preflight", "actual", first[:12] + struct.pack(">I", 38) + first[16:]),
        ("uniform_nan", "preflight", "actual", first[:632] + struct.pack("<d", float("nan")) + first[640:]),
        ("cross_model", "preflight", "actual", first[:48] + bytes(32) + first[80:]),
        ("unknown_context", "paid", "actual", first[:112] + struct.pack("<d", struct.unpack("<d", first[112:120])[0] + 1e-6) + first[120:]),
        ("invalid_return", "paid", "corrupt_return", first),
        ("stale_reply", "paid", "stale_challenge", deep),
        ("transport_eof", "paid", "close_before_call", first),
        ("wrong_artifact", "paid", "wrong_artifact", first),
    ]
    for name, kind, mode, request in negative:
        path = f"requests/negative_{name}.hcsnfr"
        payload[path] = request
        rows.append({"name": "negative_" + name, "request": path, "kind": kind, "bridge_mode": mode})
    payload["CASES.json"] = json_bytes({"schema": "hepta.rust-floor400.cases.v1", "profile": PROFILE, "cases": rows})
    payload["PREPARATION.json"] = json_bytes({"schema": "hepta.rust-floor400.preparation.v1",
        "source": source, "integration_archive_sha256": INTEGRATION_SHA, "original_model_id": MODEL_ID,
        "original_policy_id": POLICY_ID, "observed_raw_sha256": sha(values["observed"]),
        "selected_model_arrays_sha256": {key: sha(value) for key, value in values.items()},
        "model_envelope_sha256": sha(model), "floor_envelope_sha256": sha(floor),
        "positive_cases": 172, "negative_cases": 8, "model_forward_calls": 0, "hia_calls": 0,
        "known_context_admission": "exact observed bytes plus internally derived immutable Rust carry",
        "old_numpy_state_key_reused": False, "learned_policy": False})
    for name, data in sorted(payload.items()):
        write_new(options.output / name, data)
    manifest = {"schema": "hepta.rust-floor400.payload-manifest.v1", "profile": PROFILE,
                "source_manifest_sha256": options.source_manifest_sha256,
                "files": [{"path": name, "bytes": len(data), "sha256": sha(data)} for name, data in sorted(payload.items())]}
    write_new(options.output / "PAYLOAD_MANIFEST.json", json_bytes(manifest))
    print(json.dumps({"prepared": True, "files": len(payload), "manifest_sha256": sha(json_bytes(manifest)),
                      "model_forward_calls": 0, "hia_calls": 0}))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--integration-zip", type=Path, required=True)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    prepare(parser.parse_args())


if __name__ == "__main__":
    main()
