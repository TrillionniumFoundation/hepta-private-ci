"""Pure-stdlib source assembly. Never import the scientific candidate."""
import argparse
import ast
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
import zlib


def identity(path):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError("regular original file")
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def exact(item):
    got = identity(item["path"])
    if (got["bytes"], got["sha256"]) != (item["bytes"], item["sha256"]):
        raise ValueError("pinned original changed: " + item["path"])
    return Path(item["path"]).read_bytes()


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2,
                       allow_nan=False) + "\n").encode()


def put(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    if path.read_bytes() != data:
        raise ValueError("materialization readback")
    return identity(path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--config-sha256", required=True)
    parser.add_argument("--transport-freeze", required=True)
    parser.add_argument("--transport-freeze-sha256", required=True)
    args = parser.parse_args()
    config_raw = Path(args.config).read_bytes()
    freeze_raw = Path(args.transport_freeze).read_bytes()
    if hashlib.sha256(config_raw).hexdigest() != args.config_sha256:
        raise ValueError("builder config identity")
    if hashlib.sha256(freeze_raw).hexdigest() != args.transport_freeze_sha256:
        raise ValueError("transport freeze identity")
    config, transport_freeze = json.loads(config_raw), json.loads(freeze_raw)
    transport = Path(args.transport_freeze).parent
    original_pins = [identity(args.config), identity(args.transport_freeze)]
    for row in transport_freeze["files"]:
        item = {"path": str(transport / row["name"]), "bytes": row["bytes"], "sha256": row["sha256"]}
        data = exact(item)
        if row["name"].endswith(".py"):
            ast.parse(data)
        original_pins.append(item)
    for item in config["installed_contract_sources"]:
        exact(item)
        original_pins.append(item)
    freeze_bytes = exact(config["science_freeze"])
    execution_bytes = exact(config["execution_freeze"])
    scientific = json.loads(freeze_bytes)
    execution = json.loads(execution_bytes)
    if scientific["schema"] != "hepta.copy-compute-choice-source-freeze.v1":
        raise ValueError("scientific freeze schema")
    if len(scientific["files"]) != 10 or len(scientific["basis"]) != 141:
        raise ValueError("all 151 original source identities required")
    if {k: v for k, v in scientific.items() if k != "basis"} != {
            k: v for k, v in execution.items() if k != "basis"}:
        raise ValueError("execution freeze changed more than basis paths")
    science_root = Path(config["science_freeze"]["path"]).parent
    entries = []
    for row in scientific["files"]:
        item = {"path": str(science_root / row["relative_path"]),
                "bytes": row["bytes"], "sha256": row["sha256"]}
        data = exact(item)
        if row["relative_path"].endswith(".py"):
            ast.parse(data)
        entries.append(("source_root/" + row["relative_path"], data, item))
        original_pins.append(item)
    for row, changed in zip(scientific["basis"], execution["basis"]):
        if {k: v for k, v in row.items() if k != "path"} != {
                k: v for k, v in changed.items() if k != "path"}:
            raise ValueError("basis bytes or metadata changed")
        rel = Path(changed["path"])
        if rel.is_absolute() or ".." in rel.parts or rel.parts[0] not in {"basis_repo", "basis_originals"}:
            raise ValueError("bounded execution relative basis path")
        item = {k: row[k] for k in ("path", "bytes", "sha256")}
        data = exact(item)
        entries.append((rel.as_posix(), data, item))
        original_pins.append(item)
    entries.append(("source_root/SOURCE_FREEZE_EXECUTION_V1.json", execution_bytes, config["execution_freeze"]))
    entries.append(("metadata/SOURCE_FREEZE_ORIGINAL_V1.json", freeze_bytes, config["science_freeze"]))
    original_pins += [config["science_freeze"], config["execution_freeze"]]
    for item in config["metadata_originals"]:
        entries.append(("metadata/" + item["name"], exact(item), item))
        original_pins.append({k: item[k] for k in ("path", "bytes", "sha256")})
    for name in ("BUILD_BUNDLE.py", "PUBLIC_ENTRY_TEMPLATE.py", "TRANSPORT_PROTOCOL_V1_ZH.md",
                 "BUILD_CONFIG_V1.json", "PROFILE_COMPATIBILITY_V1.json",
                 "SOURCE_PREPARATION_RECEIPT_V1.json", "PREPARE_SOURCE_IDENTITIES_V1.py",
                 "IMPORT_AND_IDENTITY_READBACK_V1.json", "PATH_RELOCATION_V1.json",
                 "CAPACITY_PROOF_V1.json", "INSTALLED_CONTRACT_READBACK_V1.json",
                 "SOURCE_BASIS_V1.json", "TRANSPORT_DERIVATION_V1.patch",
                 "REVISION_V2.patch", "REVISION_V2.json", "REVISION_V3.patch", "REVISION_V3.json"):
        item = identity(transport / name)
        entries.append(("metadata/transport/" + name, exact(item), item))
    entries.append(("metadata/transport/TRANSPORT_SOURCE_FREEZE_V1.json", freeze_raw,
                    identity(args.transport_freeze)))
    if len(execution["basis"]) != len(scientific["basis"]):
        raise ValueError("complete basis mapping")
    if len({name for name, _, _ in entries}) != len(entries):
        raise ValueError("unique packet members")
    packet_rows = [{"relative_path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                   for name, data, _ in entries]
    if sum(row["bytes"] for row in packet_rows) > 3 * 1024 * 1024:
        raise ValueError("bounded source metadata")
    executed = []
    for name in ("TRANSPORT_DRIVER.py", "transport_io.py", "baseline_setup_supervisor_v1.py", "SCIENCE_CHILD.py"):
        item = identity(transport / name)
        executed.append({"name": name, "bytes": item["bytes"], "sha256": item["sha256"]})
    run = {"schema": "hepta.compute-prefix-public-run.v1",
        "status": "FROZEN_SOURCE_ONLY_PENDING_ROOT_FINAL_EXECUTION_GATE",
        "science_freeze": config["science_freeze"], "execution_freeze": config["execution_freeze"],
        "science_active_files": scientific["files"], "basis_files": execution["basis"],
        "path_revision_only": True, "packet_files": packet_rows,
        "executed_transport_files": executed, "scientific_deadline_seconds": 20,
        "scientific_internal_deadline_seconds": 10, "driver_deadline_seconds": 90,
        "provider_task_wall_seconds": 120, "provider_profile_max_wall_seconds": 600,
        "scientific_address_space_bytes": 134217728, "cpu_affinity_count": 1,
        "scientific_file_limit_bytes": 2097152, "evidence_file_limit_bytes": 2097152,
        "evidence_total_limit_bytes": 6291456, "driver_work_file_limit_bytes": 33554432,
        "aggregate_memory_claim": False, "model_calls": 0, "native_calls": 0,
        "training_updates": 0, "private_inputs": 0, "fixed_counts": {"records": 20, "positive": 8, "rejections": 12, "numeric_roots": 0},
        "exact_fraction_qualification": True, "actual_owner_route_qualified": False,
        "authority": "DENY_ALL", "artifacts": config["artifacts"],
        "formal_resource_profile": "public-ml-600s-work1g-art32m-v1",
        "provider_per_artifact_limit_bytes": 33554432,
        "provider_stdout_stderr_limit_each_bytes": 8388608,
        "returned_user_artifacts_limit_including_manifest_bytes": 25165824,
        "worker_tree_limit_including_originals_archives_manifest_bytes": 50331648,
        "scientific_originals_limit_bytes": 6291456,
        "transport_originals_limit_bytes": 16777216,
        "formal_collect_total_limit_including_platform_bytes": 41943040,
        "provider_profile_not_modified": True,
        "installed_contract_sources": config["installed_contract_sources"],
        "all_artifact_io_requires_kernel_ECHILD": True,
        "failed_science_retained_without_retry": True,
        "historical_metric_request": "UNKNOWN_submit1_unchanged",
        "source_origins": [{"relative_path": name, **item} for name, _, item in entries]}
    run_raw = encoded(run)
    packet = {"schema": "hepta.compute-prefix-public-packet.v1",
        "run_b64": base64.b64encode(run_raw).decode(),
        "run_sha256": hashlib.sha256(run_raw).hexdigest(),
        "files": [{"relative_path": name, "data_b64": base64.b64encode(data).decode()}
                  for name, data, _ in entries]}
    packet_raw = encoded(packet)
    if len(packet_raw) > 4 * 1024 * 1024:
        raise ValueError("public packet cap")
    payloads = {}
    for name, data in [("PACKET.json", packet_raw)] + [(row["name"], (transport / row["name"]).read_bytes()) for row in executed]:
        payloads[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                         "zlib_b64": base64.b64encode(zlib.compress(data, 9)).decode()}
    template = (transport / "PUBLIC_ENTRY_TEMPLATE.py").read_text()
    if template.count("__PAYLOADS__") != 1:
        raise ValueError("single public entry replacement")
    source = template.replace("__PAYLOADS__", repr(payloads)).encode()
    ast.parse(source)
    if len(source) > 2 * 1024 * 1024:
        raise ValueError("public source cap")
    target = Path(config["bundle_directory"])
    target.mkdir(mode=0o700, exist_ok=False)
    pins = [put(target / "source.py", source), put(target / "PACKET.json", packet_raw),
            put(target / "RUN_FREEZE_V1.json", run_raw)]
    for name, data, _ in entries:
        pins.append(put(target / name, data))
    for row in executed:
        pins.append(put(target / "transport" / row["name"], (transport / row["name"]).read_bytes()))
    after = [identity(row["path"]) for row in original_pins]
    if after != original_pins:
        raise ValueError("source assembly original changed")
    receipt = {"schema": "hepta.compute-prefix-public-build.v1", "passed": True,
        "source_only": True, "science_imports": 0, "numerical_calls": 0, "provider_calls": 0,
        "scientific_source_files": len(scientific["files"]), "basis_source_files": len(scientific["basis"]), "packet_members": len(entries),
        "files": pins, "originals_before": original_pins, "originals_after": after,
        "rendered_entry_matches_template": True}
    rp = put(target / "BUILD_RECEIPT_V1.json", encoded(receipt))
    print(json.dumps({"passed": True, "source": pins[0], "packet": pins[1],
                      "run": pins[2], "receipt": rp, "packet_members": len(entries)}))


if __name__ == "__main__":
    main()
