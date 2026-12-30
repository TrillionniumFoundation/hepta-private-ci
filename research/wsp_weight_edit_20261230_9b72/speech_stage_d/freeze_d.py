"""Bind completed C/native bridge and prepared private inputs; never dispatch."""
import argparse
import hashlib
import json
from pathlib import Path


def pin(path):
    raw = path.read_bytes()
    return {"file": path.name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--remote-directory", required=True)
    parser.add_argument("--bridge-result", required=True)
    parser.add_argument("--bridge-protocol", required=True)
    args = parser.parse_args()
    here, remote = Path(__file__).resolve().parent, Path(args.remote_directory)
    assert remote.is_absolute() and ".." not in remote.parts
    c_root = remote.parent / "9b72-speech-parameter-stage-c-20261230-v1"
    bridge_root = remote.parent / "9b72-speech-hia-native-bridge-20261230-v1"
    c_local = here.with_name("speech_stage_c")
    a = json.loads((here / "STAGE_A_INPUTS.json").read_text())
    development = json.loads((here / "DEVELOPMENT_INPUT_MANIFEST.private.json").read_text())
    lineage = json.loads((here / "lineage_private/MANIFEST.private.json").read_text())
    bridge_path, bridge_protocol_path = Path(args.bridge_result), Path(args.bridge_protocol)
    bridge = json.loads(bridge_path.read_text())
    assert bridge["execution_completed"] and bridge["status"] == "COMPLETED_ALL_NATIVE_ARTIFACTS"
    assert bridge["protocol_sha256"] == pin(bridge_protocol_path)["sha256"]
    def row(local, path, label):
        return {**pin(local), "path": str(path), "label": label}
    protocol = {"schema": "hepta.speech-stage-d.protocol.v1", "expected_task_directory": str(remote),
        "expected_output_directory": str(remote / "output"), "arm_order": [x["arm"] for x in a["arms"]],
        "stage_A_inputs_copy": pin(here / "STAGE_A_INPUTS.json"),
        "stage_C_result": row(c_local / "RESULT.original.json", c_root / "output/RESULT.public.json", "stage_C_result"),
        "stage_C_protocol": row(c_local / "PROTOCOL.declared.public.json", c_root / "PROTOCOL.declared.public.json", "stage_C_protocol"),
        "bridge_result": row(bridge_path, bridge_root / "output/RESULT.public.json", "bridge_result"),
        "bridge_protocol": row(bridge_protocol_path, bridge_root / "PROTOCOL.declared.public.json", "bridge_protocol"),
        "bridge_private_directory": str(bridge_root / "output/private"),
        "lineage_manifest": row(here / "lineage_private/MANIFEST.private.json", remote / "private_inputs/MANIFEST.private.json", "lineage_manifest"),
        "holdout_rule": row(here / "HOLDOUT_RULE.declared.json", remote / "HOLDOUT_RULE.declared.json", "lineage_rule"),
        "datasets": {}, "read_only_inputs": [],
        "scope": "Frozen C scalar choices; old validation/test exposed development plus lineage-only unseen, project-exposed 64 speech rows. No pristine holdout or semantic intelligibility claim.",
        "matrix": {"splits": ["validation", "test", "lineage_unseen"],
            "methods": ["unchanged", "direct_B", "projected_gradient_512", "zero_endpoint"],
            "complete_predictor_batches": 672, "restore_batches": 288, "edits_and_restores": 12,
            "CURRENT_loads": 4, "backward_calls": 0, "weight_scaling_calls": 0, "k_reselection": False,
            "native_payload_words_per_candidate": 266240},
        "quality": {"criterion": "Q128 enclosure of F difference on actual observed binary64 terminal Y words",
            "input_task_law": "half frozen image marginal and half actual speech rows, 64 atoms each",
            "lineage_only_image_anchor": "original exposed TEST image Y, no semantic pairing",
            "no_op_original_development_Y_MSE_bit_identity": True, "all_restore_output_bit_identity": True,
            "upstream_h_unchanged": True, "production_eligible": False},
        "resources": {"memory_max_bytes": 2147483648, "cpu_quota_percent": 100, "cpu_affinity": [0],
            "nice": 15, "internal_deadline_seconds": 150, "external_timeout_seconds": 180},
        "failure_policy": "Fail and preserve partial results; restore original in-memory parameters. Never replace original checkpoints, retry science, reselect k, or relabel exposed inputs."}
    extra_staging = [protocol["stage_A_inputs_copy"], pin(here / "HOLDOUT_RULE.declared.json")]
    for split in ("validation", "test", "lineage_unseen"):
        is_new = split == "lineage_unseen"
        names = (f"speech.{split}.s16le", f"speech.{split}.valid.u32le")
        root = remote / "private_inputs" if is_new else Path(a["original_root"]) / "private_inputs"
        source = lineage if is_new else development
        dataset = {"exposure": ("unseen_by_current_four_checkpoint_lineage_but_previously_exposed_in_other_project_research"
                               if is_new else "original_previously_exposed_development")}
        for key, name in zip(("pcm", "lengths"), names):
            dataset[key] = {**source["files"][name], "path": str(root / name), "label": split + "/" + key}
            protocol["read_only_inputs"].append(dataset[key])
            if is_new:
                extra_staging.append({**pin(here / "lineage_private" / name), "local_path": str(here / "lineage_private" / name),
                                      "remote_path": str(root / name), "is_private": True})
        protocol["datasets"][split] = dataset
    for key in ("stage_C_result", "stage_C_protocol", "bridge_result", "bridge_protocol", "lineage_manifest", "holdout_rule"):
        protocol["read_only_inputs"].append(protocol[key])
    for arm in bridge["arms"]:
        for method in arm["methods"]:
            p = method["private_weights"]
            assert p["file"] == arm["arm"] + "." + method["method"] + ".f64le"
            protocol["read_only_inputs"].append({**p, "path": str(bridge_root / "output/private" / p["file"]),
                                                "label": "native/" + p["file"]})
    for local_name, remote_name in (("MANIFEST.private.json", "MANIFEST.private.json"),
                                    ("MEMBERS.frozen.private.json", "MEMBERS.frozen.private.json")):
        p = here / "lineage_private" / local_name
        extra_staging.append({**pin(p), "local_path": str(p), "remote_path": str(remote / "private_inputs" / remote_name), "is_private": True})
    protocol["sources"] = [pin(here / name) for name in ("capture_io.py", "capture_models.py", "capture_sources.py",
        "scalar_arithmetic.py", "edit_scalar_math.py", "d_data.py", "d_model.py", "run_stage_d.py", "test_stage_d.py")]
    encode = lambda value: (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()
    path = here / "PROTOCOL.declared.public.json"
    assert not path.exists(), "never overwrite a frozen protocol"
    path.write_bytes(encode(protocol))
    identity = pin(path)
    request = {"schema": "hepta.speech-stage-d.prepared-dispatch.v1", "state": "PREPARED_NOT_EXECUTED",
        "protocol_sha256": identity["sha256"], "planned_single_request": {
            "host": "rog", "executable": "/usr/bin/taskset", "args": ["-c", "0", a["interpreter"]["venv_executable"],
                "-I", "-B", str(remote / "run_stage_d.py"), "--protocol", str(remote / path.name),
                "--protocol-sha256", identity["sha256"], "--output", str(remote / "output")],
            "cwd": str(remote), "env": {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                "NUMEXPR_NUM_THREADS": "1", "CUDA_VISIBLE_DEVICES": ""}, "idempotency_key": remote.name,
            "memory_max_bytes": 2147483648, "cpu_quota_percent": 100, "nice": 15, "timeout_seconds": 180},
        "staging_files": [{"local_path": str(here / r["file"]), "remote_path": str(remote / r["file"]), **r}
                          for r in protocol["sources"] + extra_staging + [identity]],
        "source_and_result_readback_required": True}
    (here / "EXECUTION_REQUEST.declared.private.json").write_bytes(encode(request))
    print(json.dumps({"protocol": identity, "stage_files": len(request["staging_files"]),
                      "staging_bytes": sum(p["bytes"] for p in request["staging_files"])}))


if __name__ == "__main__":
    main()
