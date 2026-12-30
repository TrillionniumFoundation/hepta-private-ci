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
    original_locations = checked_json(config["source_locations"])
    locations = dict(original_locations, files=[dict(row, source_path=row["absolute_path"])
        for row in original_locations["files"]])
    inputs = checked_json(config["input_locations"])
    original = checked_json(config["original_input_manifest"])
    if original["science_execution_authorized"] is not True:
        raise ValueError("original selector authorization history must remain unchanged")
    source_map = {r["relative_path"]: pin(r) for r in freeze["files"]}
    located = {r["relative_path"]: pin(r) for r in locations["files"]}
    private_map = {r["relative_path"]: pin(r) for r in inputs["files"]}
    if (len(source_map) != 223 or len(freeze["files"]) != 223 or source_map != located
            or len(locations["files"]) != 223 or len(private_map) != 35 or len(inputs["files"]) != 35
            or private_map != original["files"]
            or sum(r["bytes"] for r in inputs["files"]) != 25458304):
        raise ValueError("223 exact sources and 35 exact original inputs required")
    policy = checked_json(config["public_output_policy"])
    remember(config["public_output_policy"]["path"], pin(config["public_output_policy"]))
    manifest_path = Path(config["original_input_manifest"]["path"])
    manifest_pin = pin(config["original_input_manifest"])
    # The original selector manifest is copied byte-for-byte. Its historical
    # authorization flag is not the authority for this new three-member execution.
    remember(manifest_path, manifest_pin)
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
    input_name = "ACTUAL_INPUTS.json"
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
    run = {"schema": "hepta.copy-three-actual-run.v1", "execution_route": "rog",
           "external_root_final_run_gate_required": True, "source_only_build": True,
           "bundle_directory": str(bundle), "actual_directory": config["actual_directory"],
           "python_executable": config["python_executable"],
           "scientific_entry_relative_path": config["scientific_entry_relative_path"],
           "scientific_source_freeze": pin(config["scientific_source_freeze"]),
           "actual_input_manifest": manifest_pin,
           "original_input_manifest": config["original_input_manifest"],
           "input_authorization_scope": "unchanged selector history; not current execution authority",
           "authorized_execution_count_after_root_final_gate": 1,
           "bundle_files": rows, "public_paths": make_paths(freeze["files"], transport_names, policy),
           "retention_caps": {"files": 4096, "total_bytes": 536870912, "per_file_bytes": 33554432},
           "scientific_tree_seconds": 300, "internal_full_seconds": 240, "outer_seconds": 360,
           "resource_contract": {"actual_cpu_affinity_count": 1, "per_process_AS_bytes": 17179869184,
                "actual_cgroup_memory_max_bytes": 2147483648, "required_PID_membership": True,
                "parent_RLIMIT_FSIZE_bytes": 33554432, "scientific_RLIMIT_FSIZE_bytes": 4194304,
                "H_cpu_quota_percent": 100, "H_nice": 10},
           "numerical_environment": {"python": "3.12.3", "torch": "2.9.1+cpu", "cuda": None,
                "torch_threads": 1, "torch_interop_threads": 1},
           "scientific_counts": {"maximum_neural_calls": 25, "maximum_native_attempts": 4,
                "maximum_macs": 7309312, "maximum_events": 1600,
                "maximum_logical_bytes": 156864, "maximum_owner_operations": 66,
                "maximum_decimal_roots": 243, "model_loads": 3,
                "structural_records": 68, "structural_positives": 20, "structural_rejections": 48,
                "actual_value_query_rejections": 25, "postseal_native_result_rejections": 9,
                "total_record_checks_before_numeric": 102, "total_rejections": 82,
                "actual_faults": 4, "expected_crash_codes": [79], "training_updates": 0},
           "scientific_capacity": {"files": 1024, "total_bytes": 134217728,
                "per_file_bytes": 4194304, "own_final_manifest_included": True},
           "fixed_request": "davis:train:bear:w0000",
           "ordinary_policies": ["fixed_direct_copy4", "prefix_bounds_then_one_native"],
           "actual_algorithm_branch_may_be_missing": True,
           "source_output_policy": pin(config["public_output_policy"]),
           "cleanup": "unchanged dedicated subreaper configured to 300s; ECHILD before result/hash/copy",
           "all_native_and_model_execution_only_in_original_full_entry": True,
           "automatic_science_retry": False, "final_H_receipt_separately_retained": True}
    run_name = "RUN_FREEZE_V1.json"
    run_pin = write(bundle / run_name, run)
    after = {name: require(name, value) for name, value in before.items()}
    receipt = {"schema": "hepta.copy-three-source-only-build.v1", "passed": before == after,
               "scientific_imports": 0, "model_calls": 0, "native_calls": 0,
               "source_file_count": 223, "private_input_files": 35, "private_input_bytes": 25458304,
               "ast_parse_count": ast_count, "bundle_file_count": len(rows),
               "all_originals_before": before, "all_originals_after": after,
               "all_copies": rows, "run": {"relative_path": run_name, **run_pin},
               "external_root_final_run_gate_required": True, "elapsed_seconds": time.perf_counter() - began}
    receipt_pin = write(bundle / "BUILD_RECEIPT.json", receipt)
    print(encoded_summary(run_name, run_pin, receipt_pin, ast_count))


def encoded_summary(name, run_pin, receipt_pin, ast_count):
    import json
    return json.dumps({"passed": True, "source_only": True, "science_executed": False,
        "run_name": name, "run": run_pin, "build_receipt": receipt_pin,
        "original_input_manifest_unchanged": True, "external_root_final_run_gate_required": True,
        "ast_count": ast_count}, sort_keys=True)


if __name__ == "__main__":
    main()
