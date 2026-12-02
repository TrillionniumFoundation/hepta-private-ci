"""A single public, pinned WSP reconstruction in one fixed Colab task.

The generated kernel replaces CONFIG_JSON with a frozen literal. It never
submits another cloud job and never retries a scientific subprocess.
"""
import base64
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.request
import zipfile

CONFIG_JSON = None  # Filled by build_kernel.py before source sealing.
START = time.monotonic()
CPU_START = time.process_time()
CHILD_START = resource.getrusage(resource.RUSAGE_CHILDREN)
CONFIG = None
RUN_ROOT = None
RECEIPTS = []
CHILD = None
ATTEMPTS = []
DOWNLOAD_BYTES = 0
SCIENTIFIC_LAUNCHES = 0


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pin(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "regular file required")
    h = hashlib.sha256()
    with path.open("rb") as stream:
        while block := stream.read(1048576):
            h.update(block)
    return {"bytes": path.stat().st_size, "sha256": h.hexdigest()}


def create(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def save(path, data):
    create(path, (json.dumps(data, sort_keys=True, ensure_ascii=False,
                            indent=2, allow_nan=False) + "\n").encode())


def cost():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return {"wall_seconds": time.monotonic() - START,
            "self_CPU_seconds": time.process_time() - CPU_START,
            "children_CPU_seconds": usage.ru_utime + usage.ru_stime
                                    - CHILD_START.ru_utime - CHILD_START.ru_stime,
            "download_bytes_received": DOWNLOAD_BYTES,
            "scientific_subprocesses_requested": SCIENTIFIC_LAUNCHES,
            "max_self_RSS_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "cloud_session_elapsed_and_GPU_quota_are_external": True}


def remaining(reserve=0):
    value = 3480 - (time.monotonic() - START) - reserve
    require(value > 0, "whole launch budget exhausted")
    return value


def fetch(item, destination):
    """Exactly one GET for each frozen public asset, never a model execution."""
    global DOWNLOAD_BYTES
    require(item["url"].startswith("https://"), "HTTPS input required")
    require(type(item["bytes"]) is int and item["bytes"] > 0, "positive asset size")
    require(not destination.exists(), "create-only downloaded asset")
    start = time.monotonic()
    receipt = {"url": item["url"], "expected": {k: item[k] for k in ("bytes", "sha256")},
               "path": str(destination.relative_to(RUN_ROOT)),
               "attempts": 1, "received_bytes": 0, "status": "REQUESTED"}
    RECEIPTS.append(receipt)
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".partial")
    h = hashlib.sha256()
    try:
        request = urllib.request.Request(item["url"], headers={"User-Agent": "Hepta-WSP-Reconstruction/1"})
        with urllib.request.urlopen(request, timeout=min(90, remaining(180))) as response:
            require(response.status == 200, "unexpected asset HTTP status")
            length = response.headers.get("Content-Length")
            if length is not None:
                require(int(length) == item["bytes"], "asset Content-Length mismatch")
            receipt["content_length"] = None if length is None else int(length)
            with partial.open("xb") as stream:
                while block := response.read(1048576):
                    DOWNLOAD_BYTES += len(block)
                    receipt["received_bytes"] += len(block)
                    require(receipt["received_bytes"] <= item["bytes"], "asset exceeds fixed size")
                    require(time.monotonic() - START < 600, "setup budget exhausted")
                    stream.write(block)
                    h.update(block)
                stream.flush()
                os.fsync(stream.fileno())
        require(receipt["received_bytes"] == item["bytes"], "truncated asset")
        require(h.hexdigest() == item["sha256"], "asset SHA256 mismatch")
        # Both names are owned by this unique temporary execution directory.
        partial.rename(destination)
        require(pin(destination) == {k: item[k] for k in ("bytes", "sha256")}, "asset disk readback")
        receipt["status"] = "VERIFIED"
    except BaseException as error:
        receipt["status"] = "FAILED"
        receipt["error_type"] = type(error).__name__
        raise
    finally:
        receipt["wall_seconds"] = time.monotonic() - start


def stop_owned_child():
    global CHILD
    cleanup = {"attempted": CHILD is not None, "leader_reaped": False,
               "whole_group_cleanup_authority": "official fixed remote_runner", "error_type": None}
    if CHILD is None:
        return cleanup
    try:
        if CHILD.poll() is None:
            CHILD.kill()
        CHILD.wait(timeout=5)
        cleanup["leader_reaped"] = True
    except BaseException as error:
        cleanup["error_type"] = type(error).__name__
    return cleanup


def run_child(label, command, env, timeout):
    global CHILD
    require(CHILD is None, "one owned subprocess at a time")
    output = RUN_ROOT / "launch_evidence"
    stdout, stderr = output / (label + ".stdout"), output / (label + ".stderr")
    attempt = {"label": label, "command": command, "timeout_seconds": timeout,
               "requested": True, "launched": False, "automatic_retry": False}
    save(output / (label + ".REQUESTED.json"), attempt)
    ATTEMPTS.append(attempt)
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    start = time.monotonic()
    try:
        with stdout.open("xb") as so, stderr.open("xb") as se:
            CHILD = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=so,
                                     stderr=se, cwd=RUN_ROOT, env=env, start_new_session=False)
            attempt["launched"] = True
            attempt["official_owner_process_group"] = os.getpgrp()
            try:
                attempt["child_process_group"] = os.getpgid(CHILD.pid)
                require(attempt["child_process_group"] == os.getpgrp(), "child escaped owner group")
            except ProcessLookupError:
                require(CHILD.poll() is not None, "child identity unavailable before exit")
            try:
                attempt["exit_code"] = CHILD.wait(timeout=timeout)
                attempt["leader_reaped"] = True
                attempt["whole_group_cleanup_authority"] = "official fixed remote_runner"
            except BaseException:
                attempt["cleanup"] = stop_owned_child()
                raise
            finally:
                so.flush()
                os.fsync(so.fileno())
                se.flush()
                os.fsync(se.fileno())
        require(attempt["exit_code"] == 0, label + " failed")
    except BaseException as error:
        attempt["error_type"] = type(error).__name__
        if CHILD is not None and "cleanup" not in attempt:
            attempt["cleanup"] = stop_owned_child()
        raise
    finally:
        if CHILD is not None and CHILD.poll() is None:
            attempt["cleanup"] = stop_owned_child()
        if CHILD is not None and CHILD.poll() is not None:
            CHILD = None
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        attempt.update(wall_seconds=time.monotonic() - start,
                       CPU_seconds=after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime)
        for name, path in (("stdout", stdout), ("stderr", stderr)):
            if path.exists():
                attempt[name] = pin(path)
        save(output / (label + ".RECEIPT.json"), attempt)


def inventory_versions():
    result = {}
    for name in ("torch", "numpy", "pyarrow", "transformers", "tokenizers", "huggingface-hub", "safetensors"):
        try:
            result[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            result[name] = None
    return result


def main():
    global CONFIG, RUN_ROOT, SCIENTIFIC_LAUNCHES
    require(isinstance(CONFIG_JSON, str), "kernel configuration was not rendered")
    CONFIG = json.loads(CONFIG_JSON)
    require(CONFIG["schema"] == "hepta.wsp.icl.colab-launch.v1", "launch schema")
    require(CONFIG["execution_authorized"] is True, "launch authorization")
    require(CONFIG["request_id"] == "wsp3faicl-colabscience1-20261202-v1", "stable execution identity")
    RUN_ROOT = Path(tempfile.mkdtemp(prefix="hepta-wsp-icl-"))
    evidence = RUN_ROOT / "launch_evidence"
    evidence.mkdir()
    status = "INCOMPLETE"
    error = None
    try:
        save(evidence / "LAUNCH_CONFIG.json", CONFIG)
        save(evidence / "INITIAL_ENVIRONMENT.json", {"python": sys.version, "executable": sys.executable,
             "versions": inventory_versions(), "qualification": CONFIG["qualification_binding"],
             "actual_RLIMIT_FSIZE": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
             "official_owner_process_group": os.getpgrp(),
             "request_id": CONFIG["request_id"], "torch_upgrade_permitted": False,
             "requested_GPU_pool": "Colab GPU T4 STANDARD", "science_device": "cuda:0",
             "other_provisioned_GPU_cost_not_zeroed": True})
        require(tuple(resource.getrlimit(resource.RLIMIT_FSIZE)) == (2147483648, 2147483648),
                "new admitted working-file resource contract required; never raise limits here")
        source = RUN_ROOT / "source"
        source.mkdir()
        assets = RUN_ROOT / "assets"
        assets.mkdir()
        for relative, item in CONFIG["embedded"].items():
            require(not Path(relative).is_absolute() and ".." not in Path(relative).parts, "embedded relative path")
            data = base64.b64decode(item["base64"], validate=True)
            require({"bytes": len(data), "sha256": sha(data)} == {k: item[k] for k in ("bytes", "sha256")}, "embedded pin")
            create(RUN_ROOT / relative, data)
        for relative, item in CONFIG["downloads"].items():
            require(not Path(relative).is_absolute() and ".." not in Path(relative).parts, "download relative path")
            fetch(item, RUN_ROOT / relative)
        env = dict(os.environ)
        env.update({k: "1" for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                                    "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")})
        env.update(CUBLAS_WORKSPACE_CONFIG=":4096:8", PYTHONHASHSEED="20261202",
                   TOKENIZERS_PARALLELISM="false", HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                   HF_HUB_DISABLE_TELEMETRY="1", USE_TF="0", USE_FLAX="0", PYTHONDONTWRITEBYTECODE="1")
        overlay = RUN_ROOT / "python_overlay"
        wheels = [str(RUN_ROOT / path) for path in CONFIG["wheel_paths"]]
        require(len(wheels) == 4 and all(Path(x).is_file() for x in wheels), "four pinned compatibility wheels")
        command = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-deps",
                   "--no-index", "--target", str(overlay), *wheels]
        run_child("PINNED_DEPENDENCIES", command, env, min(180, remaining(300)))
        require(inventory_versions().get("torch") == json.loads((evidence / "INITIAL_ENVIRONMENT.json").read_text())["versions"]["torch"], "base Torch version changed")
        env["PYTHONPATH"] = str(overlay)
        env["PYTHONNOUSERSITE"] = "1"
        require(time.monotonic() - START < 600, "setup budget expired")
        asset_pins = {str(path.relative_to(assets)): pin(path)
                      for path in sorted(assets.rglob("*")) if path.is_file()}
        contract = {"schema": "hepta.wsp.icl-minimal.execution.v1", "execution_authorized": True,
                    "source_sha256": CONFIG["embedded"]["source/study.py"]["sha256"],
                    "assets_root": str(assets), "output_root": str(RUN_ROOT / "science"),
                    "assets": asset_pins, "request_id": CONFIG["request_id"],
                    "source_commit": CONFIG["science_commit"], "root_launch_source": CONFIG["launcher_template_sha256"]}
        contract_path = RUN_ROOT / "EXECUTION_CONTRACT.json"
        save(contract_path, contract)
        save(evidence / "PRE_SCIENCE_INPUT_SEAL.json", {"assets": asset_pins,
             "contract": pin(contract_path), "downloads": RECEIPTS, "cost": cost()})
        SCIENTIFIC_LAUNCHES += 1
        require(SCIENTIFIC_LAUNCHES == 1, "single scientific execution")
        run_child("SCIENCE", [sys.executable, str(source / "study.py"), "--contract", str(contract_path),
                  "--contract-sha256", pin(contract_path)["sha256"]], env, min(3000, remaining(120)))
        result = json.loads((RUN_ROOT / "science" / "RESULT.json").read_text())
        require(result["status"] == "COMPLETE", "scientific completion missing")
        status = "COMPLETE"
    except BaseException as failure:
        error = {"type": type(failure).__name__, "message": str(failure)[:2000], "traceback": traceback.format_exc()}
    finally:
        cleanup = stop_owned_child() if CHILD is not None else {"attempted": False}
        if cleanup.get("attempted") and not cleanup.get("leader_reaped"):
            status = "CLEANUP_UNRESOLVED"
        save(evidence / "LAUNCH_RESULT.json", {"status": status, "error": error, "cost": cost(),
             "cleanup": cleanup, "attempts": ATTEMPTS, "downloads": RECEIPTS,
             "no_new_frontier_editor": True, "automatic_scientific_retry": False,
             "historical_editor_cost_not_replaced_by_apply_cost": True})
        output = Path.cwd()
        require(output.is_dir(), "official Colab work directory required")
        archive = output / "Hepta_WSP_ICL_0p5B_Colab_Reconstruction_20261202.zip"
        paths = []
        for subtree in ("source", "launch_evidence", "science"):
            if (RUN_ROOT / subtree).exists():
                paths.extend(path for path in (RUN_ROOT / subtree).rglob("*") if path.is_file())
        for name in ("SPLIT.json", "selected_delta.pt"):
            if (RUN_ROOT / "assets" / name).exists():
                paths.append(RUN_ROOT / "assets" / name)
        if (RUN_ROOT / "EXECUTION_CONTRACT.json").exists():
            paths.append(RUN_ROOT / "EXECUTION_CONTRACT.json")
        members = {str(p.relative_to(RUN_ROOT)): pin(p) for p in sorted(paths)}
        require(sum(item["bytes"] for item in members.values()) <= 128 * 1024**2, "evidence uncompressed bound")
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as package:
            for path in sorted(paths):
                package.write(path, str(path.relative_to(RUN_ROOT)))
            package.writestr("MEMBER_MANIFEST.json", json.dumps(members, sort_keys=True, indent=2) + "\n")
        with zipfile.ZipFile(archive) as package:
            require(package.testzip() is None, "evidence ZIP CRC")
            require(set(package.namelist()) == set(members) | {"MEMBER_MANIFEST.json"}, "complete ZIP members")
            for name, item in members.items():
                data = package.read(name)
                require(len(data) == item["bytes"] and sha(data) == item["sha256"], "ZIP member readback")
        require(archive.stat().st_size <= 128 * 1024**2, "final artifact bound")
        save(output / "RUN_STATUS.json", {"schema": "hepta.wsp.icl-colab-status.v1", "request_id": CONFIG["request_id"],
             "status": status, "error_type": None if error is None else error["type"],
             "artifact": {"path": archive.name, **pin(archive)}, "cost_through_packaging": cost(),
             "original_job_only": True, "original_checkpoint_download_not_in_artifact": True})
        records = [{"path": str(path.relative_to(output)), **pin(path)} for path in sorted(output.rglob("*"))
                   if path.is_file() and path.name != "ARTIFACT_MANIFEST.json"]
        save(output / "ARTIFACT_MANIFEST.json", {"schema": "hepta-artifact-manifest-v1",
             "request_id": CONFIG["request_id"], "files": records})
        print(json.dumps({"status": status, "request_id": CONFIG["request_id"], "cost": cost(),
                          "scientific_success": status == "COMPLETE"}), flush=True)
    # A complete provider artifact is permitted for an incomplete experiment.
    # Scientific success is explicitly read from the hash-bound source data.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
