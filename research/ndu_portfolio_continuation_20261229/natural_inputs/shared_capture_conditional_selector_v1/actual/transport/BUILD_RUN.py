"""Source-only assembler. Never creates an authorization or imports scientific code."""
import argparse
import ast
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from retention_io import (copy_exact, decoded, identity, require, relative, write)
from public_paths import make_paths


def pin(row):
    return {key: row[key] for key in ("bytes", "sha256")}


def checked_json(row):
    require(row["path"], pin(row))
    return decoded(Path(row["path"]).read_bytes())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--config-sha256", required=True)
    parser.add_argument("--transport-freeze", required=True)
    parser.add_argument("--transport-freeze-sha256", required=True)
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--authorized-manifest")
    parser.add_argument("--authorized-manifest-sha256")
    args = parser.parse_args()
    os.umask(0o077)
    began = time.perf_counter()
    config_path = Path(args.config)
    config_pin = identity(config_path, 65536)
    if config_pin["sha256"] != args.config_sha256:
        raise ValueError("external build config identity")
    config = decoded(config_path.read_bytes())
    tf_path = Path(args.transport_freeze)
    tf_pin = identity(tf_path, 131072)
    if tf_pin["sha256"] != args.transport_freeze_sha256:
        raise ValueError("external transport source freeze")
    tf = decoded(tf_path.read_bytes())
    source_root = tf_path.parent
    before = {}
    def remember(path, expected):
        name = str(Path(path))
        actual = require(name, expected)
        if name in before and before[name] != actual:
            raise ValueError("conflicting original identity")
        before[name] = actual
        return actual
    for row in tf["files"]:
        remember(source_root / relative(row["relative_path"]), pin(row))
    remember(config_path, config_pin)
    remember(tf_path, tf_pin)
    freeze = checked_json(config["scientific_source_freeze"])
    locations = checked_json(config["source_locations"])
    inputs = checked_json(config["input_locations"])
    pending = checked_json(config["pending_input_manifest"])
    if pending["science_execution_authorized"] is not False:
        raise ValueError("unchanged pending input authorization must be false")
    source_map = {r["relative_path"]: pin(r) for r in freeze["files"]}
    located = {r["relative_path"]: pin(r) for r in locations["files"]}
    private_map = {r["relative_path"]: pin(r) for r in inputs["files"]}
    if (len(source_map) != 94 or len(freeze["files"]) != 94 or source_map != located
            or len(locations["files"]) != 94 or len(private_map) != 35 or len(inputs["files"]) != 35
            or private_map != pending["files"]
            or sum(r["bytes"] for r in inputs["files"]) != 25458304):
        raise ValueError("94 exact sources and 35 exact original inputs required")
    authorized = args.authorized_manifest is not None
    manifest_path = Path(config["pending_input_manifest"]["path"])
    manifest_pin = pin(config["pending_input_manifest"])
    if authorized:
        if not args.authorized_manifest_sha256:
            raise ValueError("externally approved authorization manifest SHA required")
        manifest_path = Path(args.authorized_manifest)
        manifest_pin = identity(manifest_path, 131072)
        if manifest_pin["sha256"] != args.authorized_manifest_sha256:
            raise ValueError("authorization manifest identity")
        actual_manifest = decoded(manifest_path.read_bytes())
        expected = dict(pending, science_execution_authorized=True)
        if actual_manifest != expected:
            raise ValueError("only the separately root-approved false-to-true field may differ")
    elif args.authorized_manifest_sha256:
        raise ValueError("manifest and SHA supplied together")
    for row in (*locations["files"], *inputs["files"]):
        remember(row["source_path"], pin(row))
    for row in config["metadata_files"]:
        remember(row["path"], pin(row))
    remember(manifest_path, manifest_pin)
    bundle = Path(args.bundle)
    if bundle.exists():
        raise FileExistsError("new source-only bundle; do not overwrite failed preparation")
    bundle.mkdir(parents=True, mode=0o700)
    rows = []
    def add(source, destination, expected, mode=0o600):
        relative(destination)
        copy_exact(source, bundle / destination, expected, mode)
        rows.append({"relative_path": destination, **expected})
    ast_count = 0
    for row in locations["files"]:
        name = row["relative_path"]
        add(row["source_path"], "science_repo/" + name, pin(row))
        if name.endswith(".py"):
            ast.parse((bundle / "science_repo" / name).read_text(), filename=name)
            ast_count += 1
    for row in inputs["files"]:
        name = row["relative_path"]
        mode = 0o500 if name == "native/stochastic_finite_ndu_probe" else 0o600
        add(row["source_path"], "private_inputs/" + name, pin(row), mode)
    input_name = "ACTUAL_INPUTS.json" if authorized else "ACTUAL_INPUTS_PENDING_V1.json"
    add(manifest_path, "private_inputs/" + input_name, manifest_pin)
    transport_names = []
    for row in tf["files"]:
        name = row["relative_path"]
        add(source_root / name, "transport/" + name, pin(row))
        transport_names.append(name)
        if name.endswith(".py"):
            ast.parse((source_root / name).read_text(), filename=name)
            ast_count += 1
    add(tf_path, "transport/TRANSPORT_SOURCE_FREEZE_V1.json", tf_pin)
    transport_names.append("TRANSPORT_SOURCE_FREEZE_V1.json")
    for row in config["metadata_files"]:
        add(row["path"], "transport/" + row["destination"], pin(row))
        transport_names.append(row["destination"])
    if len({r["relative_path"] for r in rows}) != len(rows):
        raise ValueError("duplicate bundle destination")
    run = {"schema": "hepta.conditional-selector-actual-run.v1", "execution_route": "rog",
           "science_execution_authorized": authorized, "source_only_build": True,
           "bundle_directory": str(bundle), "actual_directory": config["actual_directory"],
           "python_executable": config["python_executable"],
           "scientific_entry_relative_path": config["scientific_entry_relative_path"],
           "scientific_source_freeze": pin(config["scientific_source_freeze"]),
           "actual_input_manifest": manifest_pin,
           "pending_manifest_preserved": config["pending_input_manifest"],
           "authorization_revision": "externally supplied true-only revision" if authorized else "PENDING_ROOT_GATE",
           "bundle_files": rows, "public_paths": make_paths(freeze["files"], transport_names),
           "retention_caps": {"files": 8192, "total_bytes": 1073741824, "per_file_bytes": 268435456},
           "scientific_tree_seconds": 600, "internal_full_seconds": 540, "outer_seconds": 900,
           "resource_contract": {"actual_cpu_affinity_count": 1, "per_process_AS_bytes": 17179869184,
                "actual_cgroup_memory_max_bytes": 2147483648, "required_PID_membership": True,
                "RLIMIT_FSIZE_bytes": 268435456, "H_cpu_quota_percent": 100, "H_nice": 10},
           "numerical_environment": {"python": "3.12.3", "torch": "2.9.1+cpu", "cuda": None,
                "torch_threads": 1, "torch_interop_threads": 1},
           "scientific_counts": {"maximum_neural_calls": 162, "maximum_native_attempts": 11,
                "owner_rejections": 20, "interface_rejections": 37, "training_updates": 0},
           "cleanup": "unchanged dedicated 600s subreaper; ECHILD before result/hash/copy",
           "all_native_and_model_execution_only_in_original_full_entry": True,
           "automatic_science_retry": False, "final_H_receipt_separately_retained": True}
    run_name = "RUN_FREEZE_V1.json" if authorized else "RUN_CANDIDATE_PENDING_V1.json"
    run_pin = write(bundle / run_name, run)
    after = {name: require(name, value) for name, value in before.items()}
    receipt = {"schema": "hepta.conditional-selector-source-only-build.v1", "passed": before == after,
               "scientific_imports": 0, "model_calls": 0, "native_calls": 0,
               "source_file_count": 94, "private_input_files": 35, "private_input_bytes": 25458304,
               "ast_parse_count": ast_count, "bundle_file_count": len(rows),
               "all_originals_before": before, "all_originals_after": after,
               "all_copies": rows, "run": {"relative_path": run_name, **run_pin},
               "science_execution_authorized": authorized, "elapsed_seconds": time.perf_counter() - began}
    receipt_pin = write(bundle / "BUILD_RECEIPT.json", receipt)
    print(encoded_summary(run_name, run_pin, receipt_pin, authorized, ast_count))


def encoded_summary(name, run_pin, receipt_pin, authorized, ast_count):
    import json
    return json.dumps({"passed": True, "source_only": True, "science_executed": False,
        "run_name": name, "run": run_pin, "build_receipt": receipt_pin,
        "authorized_manifest_supplied": authorized, "ast_count": ast_count}, sort_keys=True)


if __name__ == "__main__":
    main()
