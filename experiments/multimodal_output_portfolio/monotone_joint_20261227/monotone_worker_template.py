"""One bounded R4 checkpoint run; retain partial files on every child failure."""

import base64
import concurrent.futures
import fcntl
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import resource
import selectors
import signal
import subprocess
import sys
import time
import traceback
import urllib.request
import zipfile

CONFIG = None
LOG_TRIGGER = 65536
LOG_COLLECTED_BOUND = 163840
PIPE_BOUND = 65536


def artifact_budget():
    terms = {"parameter_and_gradient_raw_bytes": 34 * 18220 * 8,
             "parameter_npy_npz_headers_and_deflate_expansion": 34 * 22 * 3072,
             "final_training_law_raw_bytes": 1078 * 6 * 8,
             "final_training_law_headers_and_deflate_expansion": 6 * 3072,
             "all_json_source_provenance_and_exception_allowance": 2097152,
             "all_child_logs_allowance": 2 * LOG_COLLECTED_BOUND,
             "outer_stored_zip_headers_and_terminal_receipt_reserve": 131072}
    terms["total_bound_bytes"] = sum(terms.values())
    terms["profile_artifact_limit_bytes"] = 32 * 1024 * 1024
    if terms["total_bound_bytes"] >= terms["profile_artifact_limit_bytes"]:
        raise ValueError("Complete-artifact bound exceeds the resource profile")
    return terms


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def safe_name(name):
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name or not path.parts:
        raise ValueError("Unsafe archive member")
    return path


def checked(blob, expected):
    if len(blob) != expected["bytes"] or digest(blob) != expected["sha256"]:
        raise ValueError("Immutable byte contract mismatch")
    return blob


def fetch(contract):
    request = urllib.request.Request(contract["url"], headers={"User-Agent": "hepta-ndu-r4-training"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return checked(response.read(contract["bytes"] + 1), contract)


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
            write_member(work, name, checked(archive.read(name), expected))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        futures = {name: executor.submit(fetch, entry) for name, entry in CONFIG["candidate_downloads"].items()}
        for name, future in futures.items():
            write_member(work, name, future.result())
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        restored = b"".join(executor.map(fetch, CONFIG["restored_parts"]))
    if digest(restored) != CONFIG["restored_sha256"]:
        raise ValueError("Pinned original training archive changed")
    with zipfile.ZipFile(io.BytesIO(restored)) as archive:
        write_member(work, "train.npz", checked(archive.read("old_bundle/data/train.npz"), CONFIG["input_manifest"]["train.npz"]))
    for name, expected in CONFIG["input_manifest"].items():
        checked((work / safe_name(name)).read_bytes(), expected)


def checkpoint(work, state, started):
    artifact, pending = Path("r4_artifacts.zip"), Path("r4_artifacts.pending.zip")
    with zipfile.ZipFile(pending, "w", zipfile.ZIP_STORED, allowZip64=True) as archive:
        for folder in ("evidence", "src", "logs", "result"):
            location = work / folder
            if location.exists():
                for path in sorted(location.rglob("*")):
                    if path.is_file():
                        archive.write(path, str(path.relative_to(work)))
    if pending.stat().st_size > state["complete_artifact_budget"]["total_bound_bytes"] - 65536:
        raise AssertionError("Frozen artifact-schema bound violated; do not claim completion")
    pending.replace(artifact)
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    state.update(wall_seconds=time.monotonic() - started,
                 child_cpu_seconds=child.ru_utime + child.ru_stime,
                 child_peak_rss_platform_units=child.ru_maxrss,
                 artifact={"name": artifact.name, "bytes": artifact.stat().st_size,
                           "sha256": digest(artifact.read_bytes())})
    receipt = Path("r4_receipt.pending.json")
    payload = json.dumps(state, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if len(payload.encode()) > 65536:
        raise AssertionError("Terminal receipt reserve exceeded")
    receipt.write_text(payload)
    receipt.replace("r4_receipt.json")


def run_child(command, log_base, remaining):
    """Preserve all emitted logs; stop the owned process before its pipe budget can grow."""
    log_base.parent.mkdir(parents=True, exist_ok=True)
    pipes = {name: os.pipe() for name in ("stdout", "stderr")}
    for read_fd, _ in pipes.values():
        if fcntl.fcntl(read_fd, fcntl.F_GETPIPE_SZ) > PIPE_BOUND:
            fcntl.fcntl(read_fd, fcntl.F_SETPIPE_SZ, PIPE_BOUND)
        if fcntl.fcntl(read_fd, fcntl.F_GETPIPE_SZ) > PIPE_BOUND:
            raise RuntimeError("Cannot establish predeclared log-pipe bound")
        os.set_blocking(read_fd, False)
    started = time.monotonic()
    process = subprocess.Popen(command, stdout=pipes["stdout"][1], stderr=pipes["stderr"][1],
                               close_fds=True, start_new_session=True)
    for _, write_fd in pipes.values():
        os.close(write_fd)
    selector = selectors.DefaultSelector()
    streams, counts = {}, {"stdout": 0, "stderr": 0}
    reason = None
    for name, (read_fd, _) in pipes.items():
        selector.register(read_fd, selectors.EVENT_READ, name)
        streams[name] = log_base.with_suffix("." + name + ".log").open("xb")
    try:
        while selector.get_map():
            if reason is None and time.monotonic() - started >= remaining:
                reason = "wall_timeout"
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
            for key, _ in selector.select(timeout=0.05):
                try:
                    block = os.read(key.fd, 4096)
                except BlockingIOError:
                    continue
                if not block:
                    selector.unregister(key.fd)
                    os.close(key.fd)
                    continue
                name = key.data
                streams[name].write(block)
                counts[name] += len(block)
                if reason is None and counts[name] > LOG_TRIGGER:
                    reason = "log_budget_stop"
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.wait()
        status = process.wait()
    finally:
        if process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
        for key in list(selector.get_map().values()):
            os.close(key.fd)
        selector.close()
        for stream in streams.values():
            stream.close()
    if max(counts.values()) > LOG_COLLECTED_BOUND:
        raise AssertionError("Owned process exceeded proved pipe/log allowance")
    return {"exit_code": 124 if reason == "wall_timeout" else 137 if reason else status,
            "termination_reason": reason, "wall_seconds": time.monotonic() - started,
            "log_bytes": counts, "logs_truncated": False,
            "stdout": str(log_base.with_suffix(".stdout.log")),
            "stderr": str(log_base.with_suffix(".stderr.log"))}



def verify_output(work):
    import numpy as np
    result = work / "result"
    manifest = json.loads((result / "FILE_MANIFEST.json").read_text())
    if set(manifest) != {path.name for path in result.iterdir() if path.is_file() and path.name != "FILE_MANIFEST.json"}:
        raise ValueError("Scientific output manifest does not cover all result files")
    for name, expected in manifest.items():
        checked((result / safe_name(name)).read_bytes(), expected)
    seal = json.loads((result / "CANDIDATE_SEAL.json").read_text())
    expected_sources = {name: CONFIG["input_manifest"]["src/" + name]["sha256"]
                        for name in ("monotone_method.py", "train_monotone.py", "PROTOCOL.json")}
    if (seal["seed"] != CONFIG["seed"] or seal["source_sha256"] != expected_sources
            or seal["training_rows"] != 1078 or seal["complete_leaves_per_input"] != 320
            or seal["new_evaluation_data_read"] is not False
            or seal["frozen_r2_r3_candidates_modified"] is not False
            or seal["frozen_21_comparison_family_modified"] is not False):
        raise ValueError("Scientific result source/population/scope changed")
    if (not 0 <= seal["accepted_steps"] <= 16 or seal["termination"] not in
            ("gradient_tolerance", "no_acceptable_step", "iteration_budget_exhausted")):
        raise ValueError("Invalid bounded optimization status")
    initial, final = seal["selected_initial_moment"], seal["retained_moment"]
    if (not all(math.isfinite(value) and value > 0 for value in (initial, final)) or final > initial
            or initial != min(seal["initial_moments"].values())
            or set(seal["initial_moments"]) != {"joint_moment", "joint_expected_net"}
            or abs(seal["retained_root_ce"] + math.log(final) / 2) > 1e-12):
        raise ValueError("Retained full-training result is not non-worsening")
    if digest((result / "retained_parameters.npz").read_bytes()) != seal["retained_parameters_sha256"]:
        raise ValueError("Retained parameter identity differs from seal")
    if digest((result / "retained_training_law.npz").read_bytes()) != seal["retained_training_law_sha256"]:
        raise ValueError("Retained complete law identity differs from seal")
    with np.load(result / "retained_training_law.npz", allow_pickle=False) as rows:
        if set(rows.files) != {"id", "moment", "quality", "macs", "mass", "net"}:
            raise ValueError("Incomplete final training rows")
        with np.load(work / "train.npz", allow_pickle=False) as train:
            if not np.array_equal(rows["id"], train["id"]):
                raise ValueError("Final training row identities differ")
        if any(rows[name].shape != (1078,) or not np.isfinite(rows[name]).all() for name in rows.files):
            raise ValueError("Final training arrays have invalid shapes or nonfinite entries")
        if (not (rows["moment"] > 0).all() or np.max(np.abs(rows["mass"] - 1.0)) > 2e-12
                or abs(math.fsum(float(value) for value in rows["moment"]) / 1078 - final) > 1e-12):
            raise ValueError("Final row moment or probability mass is inconsistent")
    for name, expected in CONFIG["input_manifest"].items():
        checked((work / safe_name(name)).read_bytes(), expected)
    return seal


def main():
    if CONFIG is None:
        raise ValueError("No authorized immutable R4 inputs are bound")
    started, phase = time.monotonic(), "materialize"
    work = Path("ndu_r4_work")
    work.mkdir(exist_ok=False)
    (work / "evidence").mkdir()
    (work / "evidence/RUN_CONFIG.json").write_text(json.dumps(CONFIG, indent=2, sort_keys=True) + "\n")
    state = {"schema": "hepta.ndu.monotone-worker.v2", "seed": CONFIG["seed"], "status": "running", "exit_code": None,
             "worker_sha256": digest(Path(__file__).read_bytes()), "source_input_gate_passed": False,
             "scientific_execution_started": False, "new_evaluation_data_read": False, "HIA_executed": False,
             "complete_artifact_budget": artifact_budget()}
    checkpoint(work, state, started)
    try:
        materialize(work)
        state["source_input_gate_passed"] = True
        (work / "evidence/VERIFIED_INPUTS.json").write_text(json.dumps(CONFIG["input_manifest"], indent=2, sort_keys=True) + "\n")
        phase = "full_training_armijo"
        (work / "logs").mkdir()
        command = [sys.executable, str(work / "src/train_monotone.py"), "--collections", str(work / "collections"),
                   "--train", str(work / "train.npz"), "--seed", str(CONFIG["seed"]), "--output", str(work / "result")]
        state["scientific_execution_started"] = True
        child = run_child(command, work / "logs/child", max(0.01, 540 - (time.monotonic() - started)))
        state["child_run"] = child
        state["scientific_exit_code"] = child["exit_code"]
        if child["exit_code"] != 0 or (work / "result/FAILED_RUN.json").exists():
            raise RuntimeError("Scientific R4 task did not complete successfully")
        phase = "verify_output"
        seal = verify_output(work)
        state.update(status="complete", exit_code=0, accepted_steps=seal["accepted_steps"],
                     initial_root_ce=seal["initial_root_ce"], retained_root_ce=seal["retained_root_ce"],
                     candidate_seal_sha256=digest((work / "result/CANDIDATE_SEAL.json").read_bytes()))
    except BaseException as error:
        state.update(status="failed", exit_code=1, failed_phase=phase, error_type=type(error).__name__,
                     error=str(error), partial_files_retained=True)
        (work / "evidence/FAILED_RUN.json").write_text(json.dumps({"phase": phase, "type": type(error).__name__,
            "error": str(error), "traceback": traceback.format_exc(), "partial_files_retained": True,
            "new_evaluation_data_read": False}, indent=2) + "\n")
    checkpoint(work, state, started)
    print(json.dumps({"seed": CONFIG["seed"], "status": state["status"], "artifact": state["artifact"]}), flush=True)
    return state["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
