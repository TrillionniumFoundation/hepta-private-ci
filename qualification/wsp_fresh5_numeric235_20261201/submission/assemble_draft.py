"""Byte-only DRAFT assembly; no Dataset open, numerical import or provider call.

Arguments are existing source root, already authenticated small receipt root,
configured account alias, and a new private output directory. The output cannot
execute: both scientific and submission status remain DRAFT_NOT_AUTHORIZED.
"""
import ast
import base64
import hashlib
import io
import json
from pathlib import Path
import sys
import time
import zipfile


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def main():
    started_cpu, started_wall = time.process_time(), time.monotonic()
    source_root, receipt_root, configured_account, output_root = sys.argv[1:]
    source_root, receipt_root, output_root = map(Path, (source_root, receipt_root, output_root))
    output_root.mkdir(mode=0o700, exist_ok=False)
    original_protocol = (source_root / "source/PROTOCOL.json").read_bytes()
    assert pin(original_protocol) == {"bytes": 20425, "sha256": "b5c65b349e9723b75c7a828847782136dd53af062ccbc5658332bba65a714926"}
    p = json.loads(original_protocol)
    assert p["status"] == "DRAFT_NOT_AUTHORIZED"
    state_raw = (receipt_root / "STATE.json").read_bytes()
    get_raw = (receipt_root / "VERIFY_03.response.json").read_bytes()
    assert pin(state_raw)["sha256"] == "73b8a65becf35a8857987d6c25d7cca67f9a6d3164e59064e009726f18584651"
    assert pin(get_raw)["sha256"] == "87c2a2886d98de502ad797a94a5830436c61cb9e70f326a8b277ee27c79f9945"
    state, get = json.loads(state_raw), json.loads(get_raw)
    assert state["status"] == "PRIVATE_VERSION_1_WHOLE_INPUTS_VERIFIED"
    assert state["whole_inputs_verified"] is True and state["version"] == 1
    assert get["isPrivate"] is True and get["currentVersionNumber"] == 1
    assert get["id"] == state["dataset_id"] and get["ref"] == state["ref"]
    ref, slug = state["ref"], state["slug"]
    assert ref.count("/") == 1 and ref.split("/")[1] == slug
    files = {x["name"]: {k: x[k] for k in ("bytes", "sha256")} for x in state["verified_files"]}
    assert len(files) == 6
    assert files == {p["input_member_names"][n]: q for n, q in p["whole_inputs"].items()}
    binding = {
        "schema": "hepta-fresh5-numeric235-original-dataset-binding-v1",
        "authority": "external_authenticated_whole_readback",
        "canonical_ref": ref, "dataset_id": state["dataset_id"], "private": True,
        "observed_version": 1, "provider_version_parameter_locked": False,
        "content_admission": "all six exact whole files before public setup/private decode",
        "state": pin(state_raw), "get": pin(get_raw), "files": files,
        "safe_evidence": {
            "repository": "TrillionniumFoundation/hepta-private-ci",
            "commit": "9d625495bdc9d4480d435c7b280f018f290d97c0",
            "path": "qualification/wsp_dataset_redirect_readback_20261201/evidence/actual_readback_v1/SUMMARY.json",
            "bytes": 3752, "sha256": "feb1b0bb17bcb729ea9d721dbccde30f45bd0b8f42e5fffefb6333890362c6af",
        },
    }
    binding_raw = encoded(binding)
    work = "/tmp/hepta_fresh5_numeric235_4cbd_v1"
    inputs = {n: work + "/input/" + p["input_member_names"][n] for n in p["whole_inputs"]}
    inputs_raw = encoded(inputs)
    request_id = "wsp-fresh5-numeric235-retained32-4cbd-v1"
    p["input_manifest"] = pin(inputs_raw)
    p["provider_resource_identity_private"] = pin(binding_raw)
    p["actual_invocation"] = {
        "kind": "one notebook process directly calls the existing external observer",
        "external_script": "external_wait.py", "request": work + "/OWNER_REQUEST.json",
        "external_output": work + "/external", "whole_clock_includes_bootstrap_and_export": True,
        "provider_dataset_version_parameter_locked": False,
    }
    science_protocol_raw = encoded(p)
    request = {"schema": "hepta-fresh5-numeric235-owner-request-v1",
        "study_identity": p["study_identity"], "source_root": work + "/source",
        "protocol_sha256": pin(science_protocol_raw)["sha256"],
        "inputs": work + "/INPUT_MANIFEST.json", "output": work + "/owner"}
    request_raw = encoded(request)
    members = {"source/PROTOCOL.json": science_protocol_raw,
        "INPUT_MANIFEST.json": inputs_raw, "OWNER_REQUEST.json": request_raw,
        "DATASET_BINDING.private.json": binding_raw}
    for name, expected in p["source_files"].items():
        raw = (source_root / "source" / name).read_bytes()
        assert pin(raw) == expected
        ast.parse(raw)
        members["source/" + name] = raw
    assert len(members) == 25
    bundle = {"schema": "hepta-fresh5-numeric235-inline-source-v1", "status": "DRAFT_NOT_AUTHORIZED",
        "request_id": request_id, "study_identity": p["study_identity"],
        "files": {n: pin(b) for n, b in sorted(members.items())},
        "dataset_binding": pin(binding_raw), "owner_request": pin(request_raw),
        "resources": {"whole_cpu_seconds": 320, "whole_wall_seconds": 390,
            "bootstrap_inherited_cpu": [480, 485], "address_space_bytes": 2147483648,
            "file_size_bytes": 67108864, "export_bytes_max": 75497472}}
    members["BUNDLE.json"] = encoded(bundle)
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, raw in sorted(members.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100600 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    bundle_raw = packed.getvalue()
    assert len(bundle_raw) <= 1 << 20
    with zipfile.ZipFile(io.BytesIO(bundle_raw)) as z:
        assert z.testzip() is None and len(z.namelist()) == 26 and set(z.namelist()) == set(members)
        assert all(z.read(n) == raw for n, raw in members.items())
    loader = (source_root / "submission/notebook_loader.py").read_bytes()
    payload = loader + b'\n\nif __name__ == "__main__":\n    raise SystemExit(main(' + json.dumps(base64.b64encode(bundle_raw).decode()).encode() + b", " + json.dumps(pin(bundle_raw), sort_keys=True).encode() + b"))\n"
    assert len(payload) < 2 << 20
    ast.parse(payload)
    account_dir = output_root / "account_entry"
    account_dir.mkdir(mode=0o700)
    sources = {}
    for name in ("account_run.py", "kaggle_jobs.py", "kaggle_transport.py", "kaggle_create_only.py"):
        raw = (source_root / "submission" / name).read_bytes()
        ast.parse(raw)
        (account_dir / name).write_bytes(raw)
        sources[name] = pin(raw)
    entry = {"schema": "hepta-fresh5-numeric235-kaggle-entry-v1", "status": "DRAFT_NOT_AUTHORIZED",
        "request_id": request_id, "configured_account": configured_account,
        "original_account_sha256": "0b1b3c0650b81f33cc0ddcb0ea7f232e0e2004ee87ce49672b94b0ee138f8c70",
        "source_files": sources, "dataset_binding": pin(binding_raw), "dataset_readback_pin": pin(state_raw),
        "payload": pin(payload), "source_only_bundle": pin(bundle_raw),
        "remote": {"accelerator": "cpu", "internet": False, "kernel_type": "script",
            "timeout_seconds": 600, "dataset_sources": [ref], "kernel_sources": [],
            "model_sources": [], "competition_sources": [], "is_private": True},
        "http_timeout_seconds": 45, "artifact_byte_limit": 75497472,
        "artifact_manifest": "fresh5_numeric235_v1/EXECUTION_MANIFEST.json",
        "provider_timeout_is_requested_not_observed_hard_limit": True,
        "no_automatic_retry_or_replacement": True, "scientific_calls_before_final_GO": 0}
    entry_raw = encoded(entry)
    (account_dir / "PROTOCOL.json").write_bytes(entry_raw)
    (account_dir / "payload.py").write_bytes(payload)
    (account_dir / "DATASET_BINDING.private.json").write_bytes(binding_raw)
    for name, raw in members.items():
        path = output_root / "bundle_members" / name
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        path.write_bytes(raw)
    (output_root / "SOURCE_BUNDLE.DRAFT.zip").write_bytes(bundle_raw)
    record = {"schema": "hepta-fresh5-numeric235-draft-build-record-v1", "status": "DRAFT_NOT_AUTHORIZED",
        "source_commit": "3065315f930814b3c35dd7c711b914cdbf706049",
        "original_scientific_protocol": pin(original_protocol), "scientific_source_count": 21,
        "all_21_scientific_sources_unchanged": True, "inline_bundle_members": 26,
        "uncompressed_source_and_config_bytes": sum(map(len, members.values())),
        "source_only_bundle": pin(bundle_raw), "payload": pin(payload), "loader": pin(loader),
        "entry_protocol_private": pin(entry_raw), "scientific_protocol_private": pin(science_protocol_raw),
        "owner_request_private": pin(request_raw), "input_manifest_private": pin(inputs_raw),
        "dataset_binding_private": pin(binding_raw), "account_source_files": sources,
        "six_input_whole_files": files, "six_input_total_bytes": sum(q["bytes"] for q in files.values()),
        "dataset_ref_sha256": hashlib.sha256(ref.encode()).hexdigest(),
        "two_mount_metadata_roots_are_predeclared_not_observed": True,
        "one_canonical_identity_required_before_child": True,
        "provider_version_parameter_locked": False,
        "numeric_invocations": 0, "provider_calls": 0, "entropy": 0,
        "private_array_decodes": 0, "builder_cpu_seconds": time.process_time() - started_cpu,
        "builder_wall_seconds": time.monotonic() - started_wall}
    (output_root / "BUILD_RECORD.safe.json").write_bytes(encoded(record))
    print(json.dumps(record, sort_keys=True))


if __name__ == "__main__":
    main()
