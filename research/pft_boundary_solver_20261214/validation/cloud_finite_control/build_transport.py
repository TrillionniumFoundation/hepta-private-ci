from pathlib import Path
import base64
import hashlib
import json


HERE = Path(__file__).resolve().parent
INNER = HERE.parents[1] / "hepta-private-ci/research/pft_boundary_solver_20261214/finite_boundary_control/finite_control_cloud_task.py"
EXPECTED_SHA = "2b484ee60e956f053ffcb3a5209fa4324696f572ba967f2903bcf5db2f2d3cdb"
raw = INNER.read_bytes()
assert len(raw) == 65661 and hashlib.sha256(raw).hexdigest() == EXPECTED_SHA

body = r'''
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback
import zipfile

EXPECTED_ARTIFACTS = [
    "finite_control_frozen_sources.zip", "finite_control_source_manifest.json",
    "finite_control_results.cloud.json", "finite_control_execution.json",
    "finite_control_stdout.txt", "finite_control_stderr.txt",
]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def write_json(path, value):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, sort_keys=True, indent=2)
        handle.write("\n")

def main():
    root = Path.cwd().resolve()
    out = root / "finite_control"
    out.mkdir(mode=0o700, exist_ok=False)
    started_ns = time.time_ns()
    started = time.perf_counter()
    source = Path(__file__).read_bytes()
    (out / "transport_source.py").write_bytes(source)
    observations = {}
    for name in ("rustc", "cargo"):
        command = shutil.which(name)
        row = {"on_path": command is not None, "path": command,
               "command_executed": False, "version_verified": False}
        if command is not None:
            path = Path(command)
            row.update(resolved_path=str(path.resolve()), is_file=path.is_file(),
                       bytes=path.stat().st_size, is_symlink=path.is_symlink())
        observations[name] = row
    write_json(out / "toolchain_path_observation.json", {
        "scope": "Read-only PATH and file metadata; does not prove a usable compiler or invoke rustup.",
        "commands": observations, "installed_or_modified_environment": False,
    })
    failure = None
    returncode = None
    timed_out = False
    stdout = b""
    stderr = b""
    result = None
    child_elapsed = None
    try:
        inner = base64.b64decode(INNER_BASE64, validate=True)
        if len(inner) != INNER_BYTES or sha(inner) != INNER_SHA256:
            raise ValueError("frozen inner source identity mismatch")
        worker = out / "finite_control_cloud_task.py"
        with worker.open("xb") as handle:
            handle.write(inner)
        child_start = time.perf_counter()
        try:
            completed = subprocess.run([sys.executable, "-E", "-B", str(worker)],
                                       cwd=out, capture_output=True, timeout=150,
                                       check=False)
            returncode, stdout, stderr = completed.returncode, completed.stdout, completed.stderr
        except subprocess.TimeoutExpired as error:
            timed_out = True
            returncode, stdout, stderr = 124, error.stdout or b"", error.stderr or b""
        child_elapsed = time.perf_counter() - child_start
        if returncode != 0:
            raise RuntimeError("frozen finite-control worker did not exit successfully")
        missing = [name for name in EXPECTED_ARTIFACTS if not (out / name).is_file()]
        if missing:
            raise RuntimeError("missing frozen inner artifacts: " + ", ".join(missing))
        result = json.loads((out / "finite_control_results.cloud.json").read_bytes())
        if not isinstance(result, dict) or result.get("passed") is not True:
            raise RuntimeError("fixed scientific qualification did not pass")
    except Exception:
        failure = traceback.format_exc()
    (out / "outer_stdout.txt").write_bytes(stdout)
    (out / "outer_stderr.txt").write_bytes(stderr)
    execution = {
        "schema": "hepta.finite-control.transport-execution.v1",
        "inner_sha256": INNER_SHA256, "inner_bytes": INNER_BYTES,
        "outer_sha256": sha(source), "outer_bytes": len(source),
        "started_unix_ns": started_ns, "completed_unix_ns": time.time_ns(),
        "elapsed_seconds_before_packaging": time.perf_counter() - started,
        "child_elapsed_seconds": child_elapsed, "returncode": returncode,
        "timed_out": timed_out, "failure": failure,
        "passed": failure is None and isinstance(result, dict) and result.get("passed") is True,
        "stdout_bytes": len(stdout), "stdout_sha256": sha(stdout),
        "stderr_bytes": len(stderr), "stderr_sha256": sha(stderr),
        "original_artifacts_present": {name: (out / name).is_file() for name in EXPECTED_ARTIFACTS},
        "scientific_source_or_thresholds_changed": False,
        "private_inputs_used": False, "local_results_embedded": False,
    }
    write_json(out / "transport_execution.json", execution)
    members = []
    for path in sorted(out.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            members.append({"path": str(path.relative_to(root)),
                            "bytes": len(data), "sha256": sha(data)})
    package = root / "finite_control_package.zip"
    with zipfile.ZipFile(package, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for entry in members:
            archive.write(root / entry["path"], entry["path"])
    data = package.read_bytes()
    write_json(root / "finite_control_package_manifest.json", {
        "schema": "hepta.finite-control.transport-package.v1",
        "archive": {"name": package.name, "bytes": len(data), "sha256": sha(data)},
        "files": members,
    })
    summary = {
        "schema": "hepta.finite-control.transport-summary.v1",
        "passed": execution["passed"], "failure": failure,
        "returncode": returncode, "timed_out": timed_out,
        "inner_sha256": INNER_SHA256, "outer_sha256": sha(source),
        "result_path": "finite_control/finite_control_results.cloud.json",
        "scope": "Independent frozen finite parameter-control qualification; no private dataset or native binary transport.",
    }
    write_json(root / "finite_control_summary.json", summary)
    print(json.dumps(summary, sort_keys=True))
    if not execution["passed"]:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
'''

source = ("# Frozen finite-control scientific worker with transport-only envelope.\n"
          + f"INNER_SHA256 = {EXPECTED_SHA!r}\nINNER_BYTES = {len(raw)}\n"
          + "INNER_BASE64 = " + repr(base64.b64encode(raw).decode("ascii")) + "\n"
          + body).encode()
target = HERE / "finite_control_package_task.py"
with target.open("xb") as handle:
    handle.write(source)
manifest = {
    "schema": "hepta.finite-control.transport-freeze.v1",
    "inner": {"path": str(INNER), "bytes": len(raw), "sha256": EXPECTED_SHA},
    "outer": {"name": target.name, "bytes": len(source), "sha256": hashlib.sha256(source).hexdigest()},
    "provider_artifacts": ["finite_control_package.zip", "finite_control_package_manifest.json", "finite_control_summary.json"],
    "provider_wall_seconds": 240, "outer_child_timeout_seconds": 150,
    "inner_scientific_timeout_seconds": 120,
    "scientific_source_changed": False,
    "private_inputs_used": False,
    "local_result_embedded": False,
    "toolchain_observation": "PATH and file metadata only; no compiler or rustup invocation",
}
(HERE / "TRANSPORT_SOURCE_MANIFEST.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
print(json.dumps(manifest, indent=2))
