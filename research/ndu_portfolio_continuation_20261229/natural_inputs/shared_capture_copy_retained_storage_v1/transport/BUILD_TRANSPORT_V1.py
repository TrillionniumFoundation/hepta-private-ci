"""Pure-stdlib preparation; never imports Torch or invokes qualification."""
import ast
import hashlib
import json
import os
from pathlib import Path
import sys


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def pin(path):
    raw = path.read_bytes()
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def exact(row):
    got = pin(Path(row["path"]))
    if any(got[k] != row[k] for k in ("bytes", "sha256")):
        raise ValueError("original identity " + row["path"])
    return got


def put(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)
    return pin(path)


def main(config):
    root = Path(config["transport_directory"])
    root.mkdir(exist_ok=False)
    source_root = Path(config["source_root"])
    freeze_path = source_root / "SOURCE_FREEZE_V2.json"
    freeze_pin = exact(config["source_freeze"])
    freeze = json.loads(freeze_path.read_bytes())
    rows = [{"path": str(source_root / row["relative_path"]),
             "bytes": row["bytes"], "sha256": row["sha256"]} for row in freeze["files"]]
    rows += [dict(row) for row in freeze["basis"]]
    rows += list(config["metadata_prerequisites"])
    assert len({row["path"] for row in rows}) == len(rows)
    before = [exact(row) for row in rows]
    actual = Path(config["actual_directory"])
    assert not actual.exists(), "new isolated actual directory required"
    assert Path(config["python"]).is_file()
    originals = []
    for name, text in config["files"].items():
        assert "/" not in name and name not in (".", "..")
        path = root / name
        raw = text.encode()
        if name.endswith(".py"):
            ast.parse(text, filename=name)
        originals.append(put(path, raw))
    supervisor = root / "baseline_setup_supervisor_v1.py"
    exact({"path": str(supervisor), **config["supervisor_identity"]})
    transport_freeze = {
        "schema": "hepta.copy-retained-storage-transport-source-freeze.v1",
        "state": "SOURCE_ONLY", "files": originals,
        "science_freeze": freeze_pin, "scientific_runs": 0, "torch_imports": 0,
        "groups": [
            {"name": "driver_and_child", "files": ["RUN_STORAGE.py", "STORAGE_CHILD.py"]},
            {"name": "unchanged_supervisor", "files": ["baseline_setup_supervisor_v1.py"]},
            {"name": "preparation_and_protocol",
             "files": ["BUILD_TRANSPORT_V1.py", "TRANSPORT_PROTOCOL_V1_ZH.md"]},
            {"name": "route_metadata", "files": ["ROUTE_COMPATIBILITY_V1.json"]},
        ],
    }
    for group in transport_freeze["groups"]:
        group["counted_source_lines"] = sum(len(config["files"][name].splitlines())
            for name in group["files"] if name.endswith((".py", ".md")))
        assert group["counted_source_lines"] < 500
    tf = put(root / "TRANSPORT_SOURCE_FREEZE_V1.json", encoded(transport_freeze))
    namespace = source_root / "science_repo/research/ndu_portfolio_continuation_20261229/natural_inputs"
    run = {
        "schema": "hepta.copy-retained-storage-run-freeze.v1",
        "source_version": "V2", "execution_route": "rog",
        "python": config["python"], "required_python": "3.12.3",
        "required_torch": "2.9.1+cpu", "required_cuda": None,
        "actual_directory": str(actual),
        "namespace_parent": str(namespace),
        "qualification_module": "shared_capture_copy_retained_v1.qualify_storage",
        "qualification_argv": [
            "qualify_storage", "--source-root", str(source_root),
            "--basis-repo", freeze["basis_repo"], "--source-freeze", str(freeze_path),
            "--freeze-sha256", freeze_pin["sha256"], "--output", str(actual / "results")],
        "child": str(root / "STORAGE_CHILD.py"),
        "supervisor": str(supervisor), "source_freeze": freeze_pin,
        "source_inputs": before, "transport_inputs": originals + [tf],
        "formal_input_files": 0, "extra_model_assets": 0,
        "fixed_records": 210, "fixed_rejections": 44,
        "neural_forwards": 0, "native_solver_calls": 0,
        "numeric_roots": 0, "training_updates": 0,
        "limits": {"internal_seconds": 90, "scientific_tree_seconds": 120,
                   "supervisor_wait_seconds": 135, "driver_cleanup_seconds": 5,
                   "h_outer_seconds": 180, "cpu_quota_percent": 100,
                   "cpu_affinity_count": 1, "cgroup_memory_max_bytes": 2147483648,
                   "rlimit_as_bytes": 17179869184, "rlimit_fsize_bytes": 4194304,
                   "retained_json_bytes": 2097152, "retained_inclusive_bytes": 33554432,
                   "reserved_outer_stream_bytes": 131072},
        "external_stream_collection_gate": "H stdout/stderr combined must be observed <=131072 bytes; include actual bytes with the already inclusive retained directory before final acceptance.",
        "public_top_level_names": [
            "RUN_FREEZE_USED.json", "SOURCE_BEFORE.json", "SOURCE_AFTER.json",
            "RESOURCE_BEFORE.json", "RESOURCE_AFTER.json", "PARENT_CLEANUP.json",
            "CHILD_ENVIRONMENT_PRE_IMPORT.json", "CHILD_ENVIRONMENT_BEFORE.json",
            "CHILD_ENVIRONMENT_AFTER.json", "CHILD_FAILURE.json",
            "SUPERVISION_COMMAND.json", "SUPERVISION_RECEIPT.json",
            "logs/science.stdout.log", "logs/science.stderr.log",
            "logs/supervisor.stdout.log", "logs/supervisor.stderr.log"],
        "public_result_names": ["results/QUALIFICATION.json", "results/PARTIAL.json"],
        "private_preservation": "results/private_fixtures/** and every non-whitelisted original",
        "same_originals_no_automatic_retry": True,
    }
    rp = put(root / "RUN_FREEZE_V1.json", encoded(run))
    invocation = {
        "host": "rog", "executable": "/usr/bin/python3",
        "args": ["-I", "-S", "-B", str(root / "RUN_STORAGE.py"),
                 "--run-freeze", rp["path"], "--run-sha256", rp["sha256"]],
        "cwd": config["continuation_root"],
        "env": {"OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                "OPENBLAS_NUM_THREADS": "1", "CUDA_VISIBLE_DEVICES": "",
                "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1"},
        "idempotency_key": "ndu-copy-retained-storage-actual-rog-ca8ebade3ce1-v2",
        "cpu_quota_percent": 100, "memory_max_bytes": 2147483648,
        "timeout_seconds": 180, "nice": 10,
    }
    ip = put(root / "ROG_INVOCATION_V1.json", encoded(invocation))
    after = [exact(row) for row in rows]
    assert before == after
    preflight = {"schema": "hepta.copy-retained-storage-source-preflight.v1",
                 "passed": True, "source_before": before, "source_after": after,
                 "source_file_count": len(freeze["files"]), "basis_count": len(freeze["basis"]),
                 "source_identity_count": len(before), "transport_files": originals,
                 "actual_directory_absent": not actual.exists(),
                 "qualification_imports": 0, "torch_imports": 0,
                 "scientific_runs": 0, "provider_calls": 0}
    pp = put(root / "PREFLIGHT_V1.json", encoded(preflight))
    candidate = {"schema": "hepta.copy-retained-storage-transport-candidate.v1",
                 "status": "SOURCE_ONLY_PENDING_ROOT_FINAL_EXECUTION_GATE",
                 "source_freeze": tf, "run_freeze": rp, "invocation": ip,
                 "preflight": pp, "scientific_runs": 0}
    cp = put(root / "TRANSPORT_CANDIDATE_V1.json", encoded(candidate))
    print(json.dumps({"source_freeze": tf, "run_freeze": rp,
                      "invocation": ip, "preflight": pp, "candidate": cp,
                      "source_files": len(freeze["files"]), "basis_files": len(freeze["basis"])}))


if __name__ == "__main__":
    main(json.load(sys.stdin))
