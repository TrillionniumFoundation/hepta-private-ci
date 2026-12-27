"""Bound, read-only shadow worker with two collectible artifacts on failure."""

import base64
import concurrent.futures
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import subprocess
import sys
import time
import traceback
import urllib.request
import zipfile

CONFIG = None


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def safe_name(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name or not path.parts:
        raise ValueError("Unsafe input/output member path")
    return path


def checked_bytes(blob, expected):
    if len(blob) != expected["bytes"] or digest(blob) != expected["sha256"]:
        raise ValueError("Immutable byte contract mismatch")
    return blob


def fetch(contract):
    request = urllib.request.Request(contract["url"], headers={"User-Agent": "hepta-ndu-shadow-diagnostic"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return checked_bytes(response.read(contract["bytes"] + 1), contract)


def write_member(work, name, blob):
    path = work / safe_name(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(blob)


def materialize(work):
    core = base64.b85decode(CONFIG["core_b85"])
    if digest(core) != CONFIG["core_sha256"]:
        raise ValueError("Embedded source archive changed")
    with zipfile.ZipFile(io.BytesIO(core)) as archive:
        if set(archive.namelist()) != set(CONFIG["core_members"]):
            raise ValueError("Embedded source member set changed")
        for name, expected in CONFIG["core_members"].items():
            write_member(work, name, checked_bytes(archive.read(name), expected))
    for seed in (1103, 2207, 3301):
        for name in CONFIG["joint_source_names"]:
            write_member(work, "collections/r3_seed" + str(seed) + "/r3/" + name,
                         (work / "common_r3" / name).read_bytes())
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = {name: executor.submit(fetch, contract) for name, contract in CONFIG["candidate_downloads"].items()}
        for name, future in futures.items():
            write_member(work, name, future.result())
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        pieces = list(executor.map(fetch, CONFIG["restored_parts"]))
    restored = b"".join(pieces)
    if digest(restored) != CONFIG["restored_sha256"]:
        raise ValueError("Pinned original input archive changed")
    with zipfile.ZipFile(io.BytesIO(restored)) as archive:
        for target, member in (("train.npz", "old_bundle/data/train.npz"),
                               ("numpy_model.py", "source/numpy_model.py")):
            write_member(work, target, checked_bytes(archive.read(member), CONFIG["input_manifest"][target]))
    for name, expected in CONFIG["input_manifest"].items():
        checked_bytes((work / safe_name(name)).read_bytes(), expected)


def checkpoint(work, state, started):
    artifact = Path("shadow_artifacts.zip")
    temporary = Path("shadow_artifacts.pending.zip")
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name in ("evidence", "result", "logs", "src"):
            folder = work / name
            if folder.exists():
                for path in sorted(folder.rglob("*")):
                    if path.is_file():
                        archive.write(path, str(path.relative_to(work)))
    if temporary.stat().st_size > 32 * 1024 * 1024 - 128 * 1024:
        temporary.replace(work / "UNCOLLECTED_SHADOW_ARTIFACT.zip")
        state.update(status="failed", exit_code=1, artifact_quota_reached=True,
                     uncollected_work_retained=True, recover_work_before_releasing_runtime=True)
    else:
        temporary.replace(artifact)
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    state.update(wall_seconds=time.monotonic() - started,
                 child_cpu_seconds=child.ru_utime + child.ru_stime,
                 child_peak_rss_platform_units=child.ru_maxrss,
                 artifact={"name": artifact.name, "bytes": artifact.stat().st_size,
                           "sha256": digest(artifact.read_bytes())})
    temporary_receipt = Path("shadow_receipt.pending.json")
    temporary_receipt.write_text(json.dumps(state, indent=2, sort_keys=True, allow_nan=False) + "\n")
    temporary_receipt.replace("shadow_receipt.json")


def main():
    if CONFIG is None:
        raise ValueError("This template has no authorized immutable input bindings")
    started, phase = time.monotonic(), "materialize"
    work = Path("ndu_shadow_work")
    work.mkdir(exist_ok=False)
    (work / "evidence").mkdir()
    (work / "evidence/RUN_CONFIG.json").write_text(json.dumps(CONFIG, indent=2, sort_keys=True) + "\n")
    state = {"schema": "hepta.ndu.shadow-worker.v1", "status": "running", "exit_code": None,
             "worker_sha256": digest(Path(__file__).read_bytes()), "source_input_gate_passed": False,
             "scientific_execution_started": False, "new_evaluation_data_read": False, "HIA_executed": False}
    checkpoint(work, state, started)
    try:
        materialize(work)
        state["source_input_gate_passed"] = True
        (work / "evidence/VERIFIED_INPUTS.json").write_text(json.dumps(CONFIG["input_manifest"], indent=2, sort_keys=True) + "\n")
        phase = "shadow_diagnostic"
        command = [sys.executable, str(work / "src/diagnose_shadow_profile.py"),
                   "--collections", str(work / "collections"), "--train", str(work / "train.npz"),
                   "--numpy-model", str(work / "numpy_model.py"), "--phase", "all", "--output", str(work / "result")]
        (work / "logs").mkdir()
        state["scientific_execution_started"] = True
        with (work / "logs/stdout.log").open("xb") as stdout, (work / "logs/stderr.log").open("xb") as stderr:
            result = subprocess.run(command, stdout=stdout, stderr=stderr, check=False,
                                    timeout=max(0.01, 540 - (time.monotonic() - started)))
        state["scientific_exit_code"] = result.returncode
        if result.returncode != 0 or (work / "result/FAILED_RUN.json").exists():
            raise RuntimeError("Scientific shadow diagnostic did not complete successfully")
        phase = "verify_output"
        manifest = json.loads((work / "result/FILE_MANIFEST.json").read_text())
        for name, expected in manifest.items():
            checked_bytes((work / "result" / safe_name(name)).read_bytes(), expected)
        report = json.loads((work / "result/SHADOW_TRANSFER_SUMMARY.json").read_text())
        expected_sources = {name: CONFIG["input_manifest"]["src/" + name]["sha256"]
                            for name in ("diagnose_shadow_profile.py", "shadow_profile.py", "numeric_transfer_bound.py")}
        if (report["completed_models"] != 9 or report["training_rows_per_model"] != 1078
                or report["source_sha256"] != expected_sources or report["new_evaluation_data_read"] is not False
                or report["no_candidate_updates"] is not True or report["HIA_executed"] is not False):
            raise ValueError("Scientific output source/population/scope changed")
        import numpy as np
        with np.load(work / "result/SHADOW_TRANSFER_ROWS.npz", allow_pickle=False) as rows:
            if (rows["conditional_tv"].shape != (9, 1078, 6)
                    or not np.array_equal(rows["seeds"], np.repeat((1103, 2207, 3301), 3))
                    or not np.array_equal(rows["models"], np.tile(("initial_soft", "joint_moment", "joint_expected_net"), 3))):
                raise ValueError("Scientific per-row output layout changed")
            with np.load(work / "train.npz", allow_pickle=False) as train:
                if not np.array_equal(rows["ids"], train["id"]):
                    raise ValueError("Scientific training-row identities changed")
        state.update(status="complete", exit_code=0, completed_models=9, training_rows_per_model=1078,
                     summary_sha256=digest((work / "result/SHADOW_TRANSFER_SUMMARY.json").read_bytes()))
    except BaseException as error:
        state.update(status="failed", exit_code=1, failed_phase=phase,
                     error_type=type(error).__name__, error=str(error), partial_files_retained=True)
        (work / "evidence/FAILED_RUN.json").write_text(json.dumps({"phase": phase, "error": str(error),
            "type": type(error).__name__, "traceback": traceback.format_exc(),
            "new_evaluation_data_read": False, "partial_files_retained": True}, indent=2) + "\n")
    checkpoint(work, state, started)
    print(json.dumps({"status": state["status"], "exit_code": state["exit_code"], "artifact": state["artifact"]}), flush=True)
    return state["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
