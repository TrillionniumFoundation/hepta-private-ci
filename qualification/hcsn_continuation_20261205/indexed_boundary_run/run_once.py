"""Execute unchanged sealed indexed-boundary source once on the declared host."""
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
BASE = REPO / "qualification/hcsn_reset_identification_20261204"
SEALED = BASE / "indexed_boundary_oracle"
REFERENCE = BASE / "hx_reset_bridge/native_source/theory/he_xiong_reference.py"
TIMEOUT = 180
THREADS = {name: "1" for name in (
    "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")}


def identity(path):
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob_sha": hashlib.sha1(b"blob " + str(len(data)).encode()
                                         + b"\0" + data).hexdigest()}


def save_new(path, value):
    with path.open("x") as stream:
        stream.write(json.dumps(value, indent=2, allow_nan=False) + "\n")


def main():
    seal = json.loads((SEALED / "FROZEN.json").read_text())
    files = {"oracle.py": SEALED / "oracle.py", "PROTOCOL.md": SEALED / "PROTOCOL.md",
             "reference": REFERENCE,
             "appendix": BASE / "normalized_flux/INDEXED_MOVING_BOUNDARY_EXACT_SUBCASE.md"}
    before = {key: identity(path) for key, path in files.items()}
    for key, actual in before.items():
        expected = seal["appendix"] if key == "appendix" else seal["files"][key]
        if any(actual[field] != expected[field] for field in ("bytes", "sha256", "git_blob_sha")):
            raise RuntimeError("Frozen source identity mismatch: " + key)
    for name in ("execution_started.json", "execution_receipt.json", "stdout.log",
                 "stderr.log", "result.json"):
        if (HERE / name).exists() or (HERE / name).is_symlink():
            raise RuntimeError("Refusing repeat/overwrite: " + name)
    argv = [sys.executable, str(SEALED / "oracle.py"), "--reference", str(REFERENCE),
            "--seal", str(SEALED / "FROZEN.json"), "--output", str(HERE / "result.json")]
    started = {"schema": "indexed-boundary-continuation-launch-v1",
               "started_utc": datetime.now(timezone.utc).isoformat(),
               "facility": "current execution-host CPU, not ROG/Colab/Kaggle",
               "host_platform": platform.platform(), "python": sys.version,
               "thread_environment": THREADS, "timeout_seconds": TIMEOUT,
               "scientific_source_execution_number_in_this_continuation": 1,
               "argv": argv, "working_directory": str(REPO),
               "frozen_input_identity": before,
               "seal": identity(SEALED / "FROZEN.json"),
               "host_amendment": identity(HERE / "HOST_AMENDMENT.md"),
               "launcher": identity(Path(__file__).resolve())}
    save_new(HERE / "execution_started.json", started)
    environment = dict(os.environ)
    environment.update(THREADS)
    tic = time.perf_counter()
    timeout = False
    with (HERE / "stdout.log").open("xb") as out, (HERE / "stderr.log").open("xb") as err:
        try:
            process = subprocess.run(argv, cwd=REPO, env=environment,
                                     stdout=out, stderr=err, timeout=TIMEOUT, check=False)
            returncode = process.returncode
        except subprocess.TimeoutExpired:
            timeout = True
            returncode = 124
    receipt = {"schema": "indexed-boundary-continuation-receipt-v1",
               "finished_utc": datetime.now(timezone.utc).isoformat(),
               "process_returncode": returncode, "timeout_exceeded": timeout,
               "elapsed_wall_seconds": time.perf_counter() - tic,
               "frozen_inputs_unchanged": all(identity(path) == before[key]
                                               for key, path in files.items()),
               "artifacts": {name: identity(HERE / name) for name in (
                   "execution_started.json", "stdout.log", "stderr.log")}}
    if (HERE / "result.json").is_file():
        receipt["artifacts"]["result.json"] = identity(HERE / "result.json")
        result = json.loads((HERE / "result.json").read_text())
        receipt["scientific_status"] = result.get("status")
        receipt["check_count"] = result.get("check_count")
        receipt["failure_count"] = result.get("failure_count")
    save_new(HERE / "execution_receipt.json", receipt)
    print(json.dumps(receipt, indent=2))
    return returncode if receipt["frozen_inputs_unchanged"] else 3


if __name__ == "__main__":
    raise SystemExit(main())
