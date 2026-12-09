"""Run one private, finite HCSN cross-environment qualification and retain every outcome."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import platform
import resource
import shutil
import stat
import subprocess
import sys
import time
import traceback
import zipfile

PACKAGE_NAME = "Hepta-Original75-HCSN-Cloud-20261209-v2.zip"
PACKAGE_SHA256 = "302e907e305fb68eaf478aea64e74fb125d3609479564dd2e8385247c70ccc31"
PACKAGE_BYTES = 4504695
PLAN_SHA256 = "29c4ae4df705c38561d92df6677a5151f89046cc86d7768b9e181784faa95c70"

def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())

def main():
    work = Path.cwd().resolve()
    package = work / "hepta-hcsn75-package"
    evidence = work / "hepta-hcsn75-evidence"
    evidence.mkdir(mode=0o700)
    started = time.monotonic_ns()
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    outcome = {"schema": "hepta.hcsn75.cloud-harness.v1", "new_scientific_cases": 0,
               "expected_model_calls": 75, "expected_steps": 600,
               "source_package_sha256": PACKAGE_SHA256, "plan_sha256": PLAN_SHA256,
               "compute_backend": "NumPy CPU", "pid": os.getpid(),
               "python": sys.version, "platform": platform.platform(),
               "experiment_started": False, "experiment_exit_code": None,
               "qualification_passed": False}
    try:
        input_root = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]).resolve(strict=True)
        attestation = Path(os.environ["HEPTA_PRIVATE_INPUT_ATTESTATION"]).resolve(strict=True)
        raw = (input_root / PACKAGE_NAME).read_bytes()
        if len(raw) != PACKAGE_BYTES or hashlib.sha256(raw).hexdigest() != PACKAGE_SHA256:
            raise ValueError("frozen private package differs")
        shutil.copyfile(attestation, evidence / "INPUT-ATTESTATION.json")
        package.mkdir(mode=0o700)
        with zipfile.ZipFile(input_root / PACKAGE_NAME) as archive:
            seen = set()
            for member in archive.infolist():
                name = PurePosixPath(member.filename)
                if name.is_absolute() or ".." in name.parts or member.filename in seen:
                    raise ValueError("invalid archive member")
                if stat.S_ISLNK(member.external_attr >> 16):
                    raise ValueError("symbolic archive member")
                seen.add(member.filename)
            archive.extractall(package)
        if hashlib.sha256((package / "PLAN.json").read_bytes()).hexdigest() != PLAN_SHA256:
            raise ValueError("cross-environment qualification plan differs")
        shutil.copyfile(package / "PLAN.json", evidence / "PLAN.json")
        shutil.copyfile(package / "DERIVATION.json", evidence / "DERIVATION.json")
        env = dict(os.environ)
        for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            env[key] = "1"
        args = [sys.executable, "-B", str(package / "run_cloud.py"),
                "--output", str(evidence / "numeric")]
        outcome["experiment_started"] = True
        with (evidence / "NUMERIC.stdout").open("xb") as stdout, (evidence / "NUMERIC.stderr").open("xb") as stderr:
            child = subprocess.Popen(args, cwd=package, env=env, stdout=stdout, stderr=stderr)
            outcome["numeric_pid"] = child.pid
            try:
                outcome["experiment_exit_code"] = child.wait(timeout=480)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
                outcome["experiment_exit_code"] = child.returncode
                outcome["numeric_timeout_seconds"] = 480
        result_path = evidence / "numeric" / "RESULT.json"
        if result_path.is_file():
            result = json.loads(result_path.read_bytes())
            outcome["reported_calls"] = result["actual_model_calls"]
            outcome["reported_steps"] = result["actual_steps"]
            outcome["qualification_passed"] = (
                outcome["experiment_exit_code"] == 0
                and result["compatible_at_registered_precision"]
                and result["actual_model_calls"] == 75
                and result["actual_steps"] == 600
                and result["new_scientific_samples"] == 0
                and result["external_actions"] == 0
            )
    except BaseException:
        outcome["failure"] = traceback.format_exc()
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    outcome["wall_ns"] = time.monotonic_ns() - started
    outcome["child_cpu_ns"] = round(1e9 * (after.ru_utime + after.ru_stime - before.ru_utime - before.ru_stime))
    outcome["child_peak_rss_kib"] = after.ru_maxrss
    save(evidence / "HARNESS-RESULT.json", outcome)
    originals = {}
    for path in sorted(evidence.rglob("*")):
        if path.is_file():
            raw = path.read_bytes()
            originals[str(path.relative_to(evidence))] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    save(evidence / "MANIFEST.json", originals)
    with zipfile.ZipFile(work / "hepta-hcsn75-results.zip", "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(evidence.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(evidence))
    save(work / "hepta-hcsn75-status.json", outcome)
    print(json.dumps(outcome, sort_keys=True), flush=True)

if __name__ == "__main__":
    main()
