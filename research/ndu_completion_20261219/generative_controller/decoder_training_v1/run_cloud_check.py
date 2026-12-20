"""Retain an independent artificial CPU head test in a fixed Colab task."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time
import traceback

root = Path("ndu_head_tensor_v2")
root.mkdir(exist_ok=False)
work = root / "work"
work.mkdir()
started, clock = datetime.datetime.now(datetime.timezone.utc).isoformat(), time.perf_counter()
manifest = {"schema": "hepta.ndu.head-tensor-cloud-execution.v1", "passed": False,
    "started_utc": started, "foundation_models_loaded": 0, "real_labels_read": False,
    "all_tensors_artificial": True, "requested_accelerator": "cpu", "gpu_tensor_calls": 0,
    "python": sys.version, "platform": platform.platform(), "source_identities": MODULE_HASHES}
result = {"passed": False, "state": "not_completed", "foundation_models_loaded": 0, "real_labels_read": False}
stdout, stderr = b"", b""


def write(name, value):
    (root / name).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


try:
    for name, source in SOURCE_ORIGINALS.items():
        raw = source.encode()
        assert hashlib.sha256(raw).hexdigest() == MODULE_HASHES[name]["sha256"]
        assert len(raw) == MODULE_HASHES[name]["bytes"]
        (work / name).write_bytes(raw)
    write("SOURCE_ORIGINALS.json", SOURCE_ORIGINALS)
    write("SOURCE_MANIFEST.json", {"files": MODULE_HASHES, "foundation_model_required": False})
    command = [sys.executable, "verify_head.py", "--out", "RESULTS.json"]
    environment = dict(os.environ)
    environment.update(CUDA_VISIBLE_DEVICES="", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1")
    completed = subprocess.run(command, cwd=work, env=environment, capture_output=True, timeout=90)
    stdout, stderr = completed.stdout, completed.stderr
    manifest["command"] = command
    manifest["exit_code"] = completed.returncode
    if (work / "RESULTS.json").is_file():
        raw = (work / "RESULTS.json").read_bytes()
        manifest["verification_result_sha256"] = hashlib.sha256(raw).hexdigest()
        result = json.loads(raw)
    manifest["passed"] = completed.returncode == 0 and result.get("passed") is True
except Exception as error:
    manifest["error"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
    if isinstance(error, subprocess.TimeoutExpired):
        stdout, stderr = error.stdout or b"", error.stderr or b""
finally:
    manifest.update(finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), wall_seconds=time.perf_counter()-clock)
    (root / "stdout.log").write_bytes(stdout)
    (root / "stderr.log").write_bytes(stderr)
    write("HEAD_CHECK_RESULT.json", result)
    write("RUN_MANIFEST.json", manifest)
    print(json.dumps({"passed": manifest["passed"], "wall_seconds": manifest["wall_seconds"]}), flush=True)
if not manifest["passed"]:
    raise SystemExit(1)
