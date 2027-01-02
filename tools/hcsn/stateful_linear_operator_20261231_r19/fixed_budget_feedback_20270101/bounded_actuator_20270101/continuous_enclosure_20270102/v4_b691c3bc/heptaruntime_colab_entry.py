"""Frozen HeptaRuntime Colab entry for the HCSN continuous V4 enclosure."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

INPUT = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
WORK = Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]).parent
BINDING_BLOB = "b691c3bc80652e237875df76afdc7bd973a71c0a"
ARTIFACTS = (
    ["PANEL_CELL_BLOCK_%03d.json.gz" % i for i in range(17)]
    + ["PANEL_INITIAL_CELLS.json.gz", "PANEL_SOURCE.json", "PANEL_PARTIAL.json",
       "PANEL_PROGRESS.json", "PANEL_RESULT.json", "PANEL_CELLS_MANIFEST.json",
       "RECONSTRUCTION.npz", "REUSE_SOURCE.json", "REUSE_CASES.json", "REUSE_RESULT.json"]
)
RECEIPT = WORK / "CLOUD_RUN_RECEIPT.json"
started = time.monotonic()
receipt = {
    "schema": "hcsn.continuous-v4.colab-run.v1",
    "source_binding_git_blob": BINDING_BLOB,
    "complete": False,
    "steps": [],
    "errors": [],
    "input_identity_verified": False,
    "new_pde_solves": 0,
    "new_dual_fits": 0,
    "new_trajectory_samples": 0,
    "parent_rlimits": {
        name: list(resource.getrlimit(kind))
        for name, kind in [("CPU", resource.RLIMIT_CPU), ("AS", resource.RLIMIT_AS),
                           ("FSIZE", resource.RLIMIT_FSIZE), ("NOFILE", resource.RLIMIT_NOFILE)]
    },
    "python": sys.version,
}

def identity(path):
    raw = path.read_bytes()
    return {
        "name": path.name,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
    }

def persist():
    receipt["elapsed_seconds"] = time.monotonic() - started
    receipt["artifacts_present"] = [identity(WORK / name) for name in ARTIFACTS if (WORK / name).is_file()]
    receipt["child_cpu_seconds"] = (
        resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime
        + resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime
    )
    raw = (json.dumps(receipt, indent=2, allow_nan=False) + "\n").encode()
    if len(raw) > 3 * 1024 * 1024:
        raise RuntimeError("receipt exceeds fixed output budget")
    with open(RECEIPT, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

def main():
    os.umask(0o077)
    os.chdir(WORK)
    binding_path = INPUT / "SOURCE_BINDING.json"
    if identity(binding_path)["git_blob"] != BINDING_BLOB:
        raise RuntimeError("frozen binding identity mismatch")
    binding = json.loads(binding_path.read_text())
    for row in binding["files"] + binding["inputs"]:
        actual = identity(INPUT / row["name"])
        if (("bytes" in row and actual["bytes"] != row["bytes"])
                or ("sha256" in row and actual["sha256"] != row["sha256"])):
            raise RuntimeError("private source/input identity mismatch: " + row["name"])
        if "git_blob" in row and actual["git_blob"] != row["git_blob"]:
            raise RuntimeError("private Git identity mismatch: " + row["name"])
    receipt["input_identity_verified"] = True
    for row in binding["files"]:
        destination = WORK / row["name"]
        with open(destination, "xb") as stream:
            stream.write((INPUT / row["name"]).read_bytes())
    persist()
    with open(WORK / "SCIENCE_STDOUT.txt", "xb") as out, open(WORK / "SCIENCE_STDERR.txt", "xb") as err:
        for name, argv, timeout in [
            ("exact_algebra_equivalence", [sys.executable, str(WORK / "qualify_exact_reuse.py")], 60),
            ("continuous_enclosure", [sys.executable, str(WORK / "certify_export.py"), str(INPUT)], 240),
        ]:
            step = {"name": name, "argv": [Path(a).name if a != str(INPUT) else "READ_ONLY_INPUT_ROOT" for a in argv],
                    "stdout_start": out.tell(), "stderr_start": err.tell(), "completed": False}
            receipt["steps"].append(step)
            persist()
            step_start = time.monotonic()
            try:
                child = subprocess.run(argv, cwd=WORK, stdout=out, stderr=err, timeout=timeout, check=False)
                step["returncode"] = child.returncode
                step["completed"] = True
            except subprocess.TimeoutExpired:
                step["timeout"] = True
                step["returncode"] = None
            finally:
                out.flush()
                err.flush()
                step["wall_seconds"] = time.monotonic() - step_start
                step["stdout_end"] = out.tell()
                step["stderr_end"] = err.tell()
                persist()
            if step["returncode"] != 0:
                receipt["errors"].append(name + " failed; later steps not executed")
                persist()
                return 1
            if name == "exact_algebra_equivalence":
                result = json.loads((WORK / "REUSE_RESULT.json").read_text())
                if not (result["passed"] and result["executed_checks"] == 1474
                        and result["successful_checks"] == 1474 and result["exact_scalar_comparisons"] == 8487 and result["errors"] == []):
                    receipt["errors"].append("auxiliary count/gate mismatch")
                    persist()
                    return 1
    result = json.loads((WORK / "PANEL_RESULT.json").read_text())
    receipt["complete"] = bool(result["complete_validated_coverage"] and result["errors"] == [])
    receipt["continuous_risk_verified"] = result.get("continuous_risk_verified")
    receipt["error_bound_inconclusive"] = result.get("error_bound_inconclusive")
    receipt["matched_risk_newton_gain_verified"] = False
    persist()
    print(json.dumps({key: receipt.get(key) for key in
                      ["complete", "continuous_risk_verified", "error_bound_inconclusive",
                       "elapsed_seconds", "child_cpu_seconds", "errors"]}), flush=True)
    return 0 if receipt["complete"] else 1

try:
    code = main()
except Exception as exc:
    receipt["errors"].append(type(exc).__name__ + ": " + str(exc))
    persist()
    code = 1
raise SystemExit(code)
