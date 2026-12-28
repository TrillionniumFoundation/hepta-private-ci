"""Execute a source-bound benchmark preparation or one fixed ten-shard group."""

import concurrent.futures
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import subprocess
import sys
import time
import traceback
from types import SimpleNamespace
import urllib.request
import zipfile

CONFIG = None


def sha256(blob):
    return hashlib.sha256(blob).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def safe_name(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or not path.parts or "\\" in name:
        raise ValueError("Unsafe registered member name")
    return path


def fetch(contract):
    request = urllib.request.Request(contract["url"], headers={"User-Agent": "hepta-ndu-frozen-evaluation"})
    with urllib.request.urlopen(request, timeout=30) as response:
        blob = response.read(contract["bytes"] + 1)
    if len(blob) != contract["bytes"] or sha256(blob) != contract["sha256"]:
        raise ValueError("Immutable download contract mismatch: " + contract["url"])
    return blob


def materialize(work):
    contracts = CONFIG["files"]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = {name: executor.submit(fetch, contract) for name, contract in contracts.items()}
        for name, future in futures.items():
            target = work / safe_name(name)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(future.result())
    downloads = CONFIG["old_downloads"]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        pieces = list(executor.map(fetch, downloads["restored_parts"]))
    restored = b"".join(pieces)
    if sha256(restored) != downloads["restored_sha256"]:
        raise ValueError("Original restored archive identity mismatch")
    legacy = fetch(downloads["legacy_source"])
    for blob, prefix in ((restored, "inputs/"), (legacy, "legacy/")):
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            for name, expected in CONFIG["old_members"].items():
                if not name.startswith(prefix):
                    continue
                value = archive.read(name[len(prefix):])
                if len(value) != expected["bytes"] or sha256(value) != expected["sha256"]:
                    raise ValueError("Original archive member mismatch: " + name)
                path = work / safe_name(name)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(value)


def frozen_context(work):
    sys.path.insert(0, str(work / "joint_eval"))
    spec = importlib.util.spec_from_file_location("frozen_joint_evaluation", work / "joint_eval/evaluate_joint.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    args = SimpleNamespace(r2_source=work / "r2", r2_method=work / "r2/method.py",
                           joint_source=work / "r3", input_root=work / "inputs",
                           legacy_source=work / "legacy", seed=CONFIG["seed"],
                           candidate_dir=work / "r3_candidates", publication_record=work / "PUBLICATION.json",
                           qualification_file=work / "CANDIDATE_PATH_QUALIFICATION.json")
    context = module.load_context(args)
    _, seal, _ = module.load_candidates(args, context)
    module.publication_gate(args, context, seal)
    r2_args = SimpleNamespace(publication_record=args.publication_record,
                              protocol=work / "r2/PROTOCOL.json", method=work / "r2/method.py",
                              candidate_file=work / "R2_CANDIDATES.json", seed=CONFIG["seed"])
    context.r2.verify_publication(r2_args, context.protocol)
    return context


def scientific_command(work, output, first=None):
    common = ["--input-root", str(work / "inputs"), "--legacy-source", str(work / "legacy"),
              "--publication-record", str(work / "PUBLICATION.json"), "--seed", str(CONFIG["seed"]),
              "--mnist-dir", str(work / "mnist"), "--output", str(output)]
    if CONFIG["phase"] == "prepare":
        return [sys.executable, str(work / "r2/run_experiment.py"), "--phase", "prepare-mnist",
                "--method", str(work / "r2/method.py")] + common
    tail = ["--dataset", "mnist_test", "--row-start", str(first), "--row-stop", str(first + 1000)]
    if CONFIG["study"] == "r2":
        return [sys.executable, str(work / "r2/run_experiment.py"), "--phase", "evaluate",
                "--method", str(work / "r2/method.py"), "--candidate-file", str(work / "R2_CANDIDATES.json")] + common + tail
    return [sys.executable, str(work / "joint_eval/evaluate_joint.py"), "--phase", "evaluate",
            "--r2-source", str(work / "r2"), "--r2-method", str(work / "r2/method.py"),
            "--joint-source", str(work / "r3"), "--candidate-dir", str(work / "r3_candidates"),
            "--qualification-file", str(work / "CANDIDATE_PATH_QUALIFICATION.json"),
            "--expected-data-identity", str(work / "EXPECTED_DATA_IDENTITY.json")] + common + tail


def checked_result(directory, rows=None, first=None):
    manifest = json.loads((directory / "FILE_MANIFEST.json").read_text())
    for name, expected in manifest["files"].items():
        path = directory / safe_name(name)
        if path.stat().st_size != expected["bytes"] or sha256(path.read_bytes()) != expected["sha256"]:
            raise ValueError("Scientific output manifest mismatch")
    if rows is not None:
        import numpy as np
        summary_name = "EVALUATION_SUMMARY.json" if CONFIG["study"] == "r2" else "JOINT_SUMMARY.json"
        law_name = "EVALUATION_LAW.npz" if CONFIG["study"] == "r2" else "JOINT_LAW.npz"
        summary = json.loads((directory / summary_name).read_text())
        if (summary["rows"] != rows or summary["seed"] != CONFIG["seed"]
                or summary["dataset"] != "mnist_test"):
            raise ValueError("Scientific shard population mismatch")
        for name in (law_name, "ACTUAL_OUTPUTS.npz"):
            with np.load(directory / name, allow_pickle=False) as archive:
                if not np.array_equal(archive["id"], np.arange(first, first + rows)):
                    raise ValueError("Scientific law/actual shard row IDs changed")
    return {"manifest_sha256": sha256((directory / "FILE_MANIFEST.json").read_bytes()),
            "files": len(manifest["files"])}


def checkpoint(work, state, started):
    artifact = Path(CONFIG["artifact_name"])
    temporary = artifact.with_suffix(".partial.zip")
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for prefix in ("evidence", "outputs", "logs"):
            directory = work / prefix
            if directory.exists():
                for path in sorted(directory.rglob("*")):
                    if path.is_file():
                        archive.write(path, str(path.relative_to(work)))
    oversized = temporary.stat().st_size > CONFIG["max_artifact_bytes"] - 128 * 1024
    if oversized:
        temporary.replace(work / "UNCOLLECTED_ARTIFACT.zip")
        state["artifact_quota_reached"] = True
        state["uncollected_artifact_bytes"] = (work / "UNCOLLECTED_ARTIFACT.zip").stat().st_size
        state["uncollected_work_retained"] = True
        previous = json.loads(Path(CONFIG["receipt_name"]).read_text())
        state["uncollected_completed_shards"] = [first for first in state["completed_shards"]
                                                  if first not in previous["completed_shards"]]
        state["completed_shards"] = previous["completed_shards"]
    else:
        temporary.replace(artifact)
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    state.update({"wall_seconds": time.monotonic() - started,
                  "worker_process_cpu_seconds": time.process_time(),
                  "worker_peak_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  "child_cpu_seconds": child.ru_utime + child.ru_stime,
                  "child_peak_rss_platform_units": child.ru_maxrss,
                  "artifact": {"name": artifact.name, "bytes": artifact.stat().st_size,
                               "sha256": sha256(artifact.read_bytes())}})
    receipt = Path(CONFIG["receipt_name"])
    temporary_receipt = receipt.with_suffix(".pending.json")
    temporary_receipt.write_text(json.dumps(state, indent=2, sort_keys=True, allow_nan=False) + "\n")
    temporary_receipt.replace(receipt)
    print(json.dumps({"phase": state["phase"], "status": state["status"],
                      "completed_shards": state["completed_shards"], "artifact_bytes": artifact.stat().st_size}), flush=True)
    if oversized:
        raise RuntimeError("Artifact quota reached; previous complete ZIP preserved and remaining work retained")


def run_child(command, log_base, remaining):
    log_base.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with log_base.with_suffix(".stdout.log").open("xb") as stdout, log_base.with_suffix(".stderr.log").open("xb") as stderr:
        try:
            result = subprocess.run(command, stdout=stdout, stderr=stderr, check=False, timeout=max(0.01, remaining))
            status = result.returncode
        except subprocess.TimeoutExpired:
            status = 124
    return {"exit_code": status, "wall_seconds": time.monotonic() - started,
            "stdout": str(log_base.with_suffix(".stdout.log")), "stderr": str(log_base.with_suffix(".stderr.log"))}


def main():
    if CONFIG is None:
        raise ValueError("Use the release builder; this unbound template cannot execute")
    if (CONFIG["seed"] not in (1103, 2207, 3301) or CONFIG["phase"] not in ("prepare", "evaluate")
            or CONFIG["study"] not in ("r2", "r3") or CONFIG["registered_shard_starts"] != list(range(0, 10000, 1000))
            or not set(CONFIG["shard_starts"]).issubset(CONFIG["registered_shard_starts"])):
        raise ValueError("Unregistered task")
    started = time.monotonic()
    work = Path(CONFIG["work_name"])
    work.mkdir(exist_ok=False)
    state = {"schema": "hepta.ndu.frozen-evaluation-worker.v1", "phase": "materializing",
             "study": CONFIG["study"], "seed": CONFIG["seed"], "mode": CONFIG["phase"],
             "registered_shard_starts": CONFIG["registered_shard_starts"],
             "task_shard_starts": CONFIG["shard_starts"], "completed_shards": [], "shard_receipts": [],
             "previously_completed_shards": CONFIG.get("previously_completed_shards", []),
             "status": "running", "exit_code": None, "worker_sha256": sha256(Path(__file__).read_bytes()),
             "configuration_sha256": sha256(json.dumps(CONFIG, sort_keys=True).encode()),
             "publication_record_sha256": CONFIG["files"]["PUBLICATION.json"]["sha256"],
             "expected_data_identity_sha256": CONFIG["files"].get("EXPECTED_DATA_IDENTITY.json", {}).get("sha256"),
             "mnist_download_attempted": False, "mnist_parse_success": False,
             "scientific_sources_modified": False, "raw_mnist_redistributed": False,
             "resume_receipt_sha256": CONFIG.get("resume_receipt_sha256")}
    write_json(work / "evidence/RUN_CONFIG.json", CONFIG)
    checkpoint(work, state, started)
    try:
        materialize(work)
        context = frozen_context(work)
        state["environment"] = context.r2.environment()
        state["input_preparation_wall_seconds"] = time.monotonic() - started
        write_json(work / "evidence/PRE_DATA_GATE.json", {
            "passed": True, "publication_record_sha256": sha256((work / "PUBLICATION.json").read_bytes()),
            "both_scientific_gates_passed": True, "mnist_accessed": False,
            "materialized_files": CONFIG["files"], "original_members": CONFIG["old_members"]})
        state["phase"] = "published_gate_passed"
        checkpoint(work, state, started)
        state["mnist_download_attempted"] = True
        if CONFIG["phase"] == "prepare":
            output = work / "outputs/prepare"
            result = run_child(scientific_command(work, output), work / "logs/prepare",
                               CONFIG["internal_wall_seconds"] - (time.monotonic() - started))
            state["preparation_science"] = result
            if result["exit_code"]:
                raise RuntimeError("Frozen MNIST preparation exited " + str(result["exit_code"]))
            state["preparation_manifest"] = checked_result(output)
            state["mnist_parse_success"] = True
        else:
            downloads = context.adapter.fetch_mnist_files(work / "mnist", context.protocol)
            _, identity = context.adapter.mnist_test_from_verified_files(work / "mnist", context.protocol)
            expected = json.loads((work / "EXPECTED_DATA_IDENTITY.json").read_text())
            expected = expected.get("identity", expected)
            if identity["arrays"] != expected["arrays"]:
                raise ValueError("Shared five-array identity differs before evaluation")
            state["mnist_parse_success"] = True
            write_json(work / "evidence/DATA_ACQUISITION.json", {"downloads": downloads, "identity": identity,
                       "expected_identity_file_sha256": sha256((work / "EXPECTED_DATA_IDENTITY.json").read_bytes())})
            state["phase"] = "evaluating"
            checkpoint(work, state, started)
            for first in CONFIG["shard_starts"]:
                remaining = CONFIG["internal_wall_seconds"] - (time.monotonic() - started)
                if remaining < 5:
                    raise TimeoutError("Internal wall budget before next registered shard")
                name = "shard_" + str(first).zfill(5) + "_" + str(first + 1000).zfill(5)
                output = work / "outputs" / name
                result = run_child(scientific_command(work, output, first), work / "logs" / name, remaining)
                state["shard_receipts"].append({"row_start": first, "row_stop": first + 1000, **result})
                if result["exit_code"]:
                    raise RuntimeError("Frozen shard " + name + " exited " + str(result["exit_code"]))
                state["shard_receipts"][-1]["result"] = checked_result(output, 1000, first)
                state["completed_shards"].append(first)
                checkpoint(work, state, started)
        state.update({"phase": "finished", "status": "complete", "exit_code": 0})
    except BaseException as error:
        state.update({"phase": "failed", "status": "partial" if state["completed_shards"] else "failed",
                      "exit_code": 1, "failure_type": type(error).__name__, "failure_message": str(error)})
        write_json(work / "evidence/FAILED_RUN.json", {"type": type(error).__name__, "message": str(error),
                   "traceback": traceback.format_exc(), "completed_shards": state["completed_shards"],
                   "mnist_download_attempted": state["mnist_download_attempted"],
                   "mnist_parse_success": state["mnist_parse_success"], "partial_files_retained": True})
    checkpoint(work, state, started)
    return state["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
