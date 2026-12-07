"""Bounded actual CPU experiment; normal return always preserves failure evidence."""

import importlib.metadata
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import tarfile
import time
import traceback


PINS = {"torch": "2.11.0+cpu", "numpy": "2.1.3", "transformers": "4.57.3",
        "tokenizers": "0.22.2", "safetensors": "0.8.0", "huggingface-hub": "0.36.0"}


def inner(root):
    root = Path(root)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    result = dict(schema="hepta.exact-checker-inner-result.v1", status="STARTED")
    try:
        if importlib.metadata.version("torch") != PINS["torch"]:
            raise ValueError("original CPU Torch required; no replacement backend")
        begin, setup_cpu = time.perf_counter_ns(), time.process_time_ns()
        process = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet"]+
            [name+"=="+version for name, version in PINS.items() if name != "torch"],
            capture_output=True, text=True, timeout=180)
        installation = dict(returncode=process.returncode, stdout=process.stdout, stderr=process.stderr,
            wall_ns=time.perf_counter_ns()-begin, cpu_ns=time.process_time_ns()-setup_cpu)
        (root/"dependency_install.json").write_text(json.dumps(installation, sort_keys=True)+"\n")
        if process.returncode:
            raise RuntimeError("pinned numerical dependency installation failed")
        import numpy
        import torch
        observed = {name: importlib.metadata.version(name) for name in PINS}
        if observed != PINS or numpy.__version__ != PINS["numpy"] or torch.__version__ != PINS["torch"]:
            raise ValueError("loaded dependency versions differ from original source basis")
        from .prepare_models import prepare
        begin, setup_cpu = time.perf_counter_ns(), time.process_time_ns()
        manifest, manifest_sha = prepare(root/"assets")
        preparation = dict(wall_ns=time.perf_counter_ns()-begin, cpu_ns=time.process_time_ns()-setup_cpu,
            actual_asset_manifest_sha256=manifest_sha)
        result.update(dependencies=observed, model_required_setup=dict(
            dependency_install=installation, asset_preparation=preparation,
            scope="new model-required setup, excluded from exact-only worker measurements; no historical training time substituted"))
        (root/"MODEL_SETUP.json").write_text(json.dumps(result["model_required_setup"], sort_keys=True)+"\n")
        print(json.dumps(dict(phase="checker_assets_ready", dependencies=observed, manifest_sha256=manifest_sha)), flush=True)
        from .software_checker_compare import run as compare
        measured = compare(root, manifest, manifest_sha)
        result.update(status=measured["status"], measurements=measured)
    except BaseException as error:
        result.update(status="FAILED", error=dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
    finally:
        result["inner_interval_cost"] = dict(wall_ns=time.perf_counter_ns()-started, cpu_ns=time.process_time_ns()-cpu)
        (root/"INNER_RESULT.json").write_text(json.dumps(result, sort_keys=True, indent=2)+"\n")
    return result


def run(root, output, package_sha):
    root, output = Path(root), Path(output)
    started = time.perf_counter_ns()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    result = dict(schema="hepta.exact-checker-cloud-result.v1", status="STARTED", package_sha256=package_sha,
        python=platform.python_version(), device="cpu", provider_completion_is_not_scientific_acceptance=True)
    process = None
    try:
        process = subprocess.Popen([sys.executable, "-m", "experiments.verification_cell_verify1.software_checker_cloud",
            "inner", str(root)], cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            start_new_session=True)
        try:
            stdout, stderr = process.communicate(timeout=550)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                stdout, stderr = process.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                stdout, stderr = process.communicate(timeout=10)
            result["bounded_process_group_timeout"] = True
        (root/"inner_stdout.txt").write_text(stdout)
        (root/"inner_stderr.txt").write_text(stderr)
        result["inner_returncode"] = process.returncode
        if (root/"INNER_RESULT.json").exists():
            measured = json.loads((root/"INNER_RESULT.json").read_text())
            result.update(status=measured["status"], result=measured)
        else:
            result.update(status="FAILED", error=dict(type="IncompleteBoundedWorker", message="No complete inner result; retain partial operations and charged resource interval"))
        if process.returncode or result.get("bounded_process_group_timeout"):
            result["status"] = "FAILED"
    except BaseException as error:
        result.update(status="FAILED", error=dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
    finally:
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        result.update(wall_seconds=(time.perf_counter_ns()-started)/1e9,
            measured_child_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
            transport_status="RESULT_WRITTEN", artifact_packaging_time_excluded_from_reported_interval=True)
        (output/"checker_result.json").write_text(json.dumps(result, sort_keys=True, indent=2)+"\n")
        with tarfile.open(output/"checker_evidence.tar.gz", "w:gz") as archive:
            for path in sorted(root.rglob("*")):
                relative = path.relative_to(root)
                if path.is_file() and "__pycache__" not in relative.parts and (
                    "assets" not in relative.parts or path.name == "manifest.json"):
                    archive.add(path, arcname=relative.as_posix())
        print(json.dumps(dict(phase="checker_artifacts_finished", status=result["status"],
            error=result.get("error"), wall_seconds=result["wall_seconds"])), flush=True)
    return result


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "inner":
        raise SystemExit("bounded cloud parent must supply inner and an owned root")
    inner(sys.argv[2])
