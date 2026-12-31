"""Build one deterministic, source-pinned boxed count/NDU CPU task.

This builder does not import scientific packages or execute the qualification.
Existing cloud sources and published results stay unchanged.
"""

import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import zipfile


FILES = ('tools/hcsn/boxed_ndu_weight_program_20261230/program.py', 'tools/hcsn/boxed_ndu_weight_program_20261230/qualify.py', 'tools/hcsn/boxed_ndu_weight_program_20261230/PROTOCOL.json', 'tools/hcsn/boxed_ndu_weight_program_20261230/README.md', 'tools/hcsn/drift_weight_program_20261230/interval.py', 'tools/hcsn/drift_weight_program_20261230/native.py', 'research/hcsn_free_boundary_flow_20261230/cloud/colab_drift_weight/drift_weight.json', 'research/hcsn_free_boundary_flow_20261230/hia_pair_edit_v1/pair_edit.so.base64', 'research/hcsn_free_boundary_flow_20261230/hia_pair_edit_v1/BUILD_EVIDENCE.json', 'research/hcsn_free_boundary_flow_20261230/CONTINUOUS_DRIFT_WEIGHT_PROGRAMMING.zh.md', 'research/hcsn_free_boundary_flow_20261230/NDU_CONTINUOUS_DRIFT_EDIT.zh.md', 'research/hcsn_free_boundary_flow_20261230/BOX_CONSTRAINED_DRIFT_EDIT.zh.md')

DRIVER = r'''import base64, hashlib, importlib.metadata, io, json, os, pathlib, platform, subprocess, sys, time, zipfile
for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
started = time.perf_counter()
output = pathlib.Path.cwd()
source = output / "frozen_sources"
source.mkdir(exist_ok=False)
archive_bytes = base64.b64decode(PAYLOAD, validate=True)
if hashlib.sha256(archive_bytes).hexdigest() != ARCHIVE_SHA:
    raise RuntimeError("source archive identity mismatch")
with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
    names = archive.namelist()
    if len(set(names)) != len(names) or set(names) != set(EXPECTED_FILES) | {"source_manifest.json"}:
        raise RuntimeError("source archive member set mismatch")
    manifest = json.loads(archive.read("source_manifest.json"))
    if set(manifest) != set(EXPECTED_FILES):
        raise RuntimeError("source manifest member set mismatch")
    for name in EXPECTED_FILES:
        path = pathlib.PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts:
            raise RuntimeError("invalid source archive path")
        raw = archive.read(name)
        expected = manifest[name]
        if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
            raise RuntimeError("source identity mismatch: " + name)
        destination = source / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as handle:
            handle.write(raw)
with (output / "source_manifest.json").open("x") as handle:
    json.dump(manifest, handle, indent=2, sort_keys=True)
    handle.write("\n")
versions = {}
for package in ():
    try:
        versions[package] = importlib.metadata.version(package)
    except importlib.metadata.PackageNotFoundError:
        versions[package] = None
environment = {"schema": "hepta.hcsn.boxed-ndu-weight-program.cloud-environment.v1",
    "python": platform.python_version(), "platform": platform.platform(),
    "installed_distribution_versions": versions,
    "scope": "Package metadata only; actual loaded scientific versions are recorded by qualification.",
    "environment_variable_threads": {k: os.environ[k] for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}}
with (output / "environment.json").open("x") as handle:
    json.dump(environment, handle, indent=2)
    handle.write("\n")
command = [sys.executable, "-B", "-m", "tools.hcsn.boxed_ndu_weight_program_20261230.qualify",
    "--output", str(output / "boxed_ndu_weight.json")]
tick = time.perf_counter()
timed_out = False
try:
    process = subprocess.run(command, cwd=source, capture_output=True, text=True, timeout=300)
    returncode, stdout, stderr = process.returncode, process.stdout, process.stderr
except subprocess.TimeoutExpired as error:
    timed_out = True
    returncode = None
    stdout = error.stdout or b""
    stderr = error.stderr or b""
    if isinstance(stdout, bytes):
        stdout = stdout.decode("utf-8", errors="replace")
    if isinstance(stderr, bytes):
        stderr = stderr.decode("utf-8", errors="replace")
    stderr += "\nScientific child exceeded the declared 300-second limit.\n"
elapsed = time.perf_counter() - tick
for name, data in (("qualification.stdout.txt", stdout), ("qualification.stderr.txt", stderr)):
    with (output / name).open("x") as handle:
        handle.write(data)
print(stdout, flush=True)
if stderr:
    print(stderr, file=sys.stderr, flush=True)
summary = {"schema": "hepta.hcsn.boxed-ndu-weight-program.cloud.v1", "returncode": returncode,
    "timed_out": timed_out, "qualification_elapsed_seconds": elapsed,
    "result_exists": (output / "boxed_ndu_weight.json").is_file(),
    "stdout_sha256": hashlib.sha256(stdout.encode()).hexdigest(),
    "stderr_sha256": hashlib.sha256(stderr.encode()).hexdigest(),
    "driver_elapsed_seconds_before_summary_write": time.perf_counter() - started,
    "archive_sha256": ARCHIVE_SHA, "source_files": len(EXPECTED_FILES),
    "scope": "One fixed two-family boxed count and synthetic count-payoff NDU program. Retained strict event enclosures, new interval readout composition, independent Q256 square-root and active-set controls, actual Q32 response/gain bounds, and synthetic native HIA pair writes and rollback are included. Zero base-oracle replay, nonzero-b forward, quadrature, BP/GD or real-checkpoint access; no architecture benchmark."}
summary["all_succeeded"] = returncode == 0 and summary["result_exists"]
with (output / "result_summary.json").open("x") as handle:
    json.dump(summary, handle, indent=2)
    handle.write("\n")
print(json.dumps(summary), flush=True)
raise SystemExit(not summary["all_succeeded"])
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[3]
    manifest, buffer = {}, io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in FILES:
            raw = (root / name).read_bytes()
            if len(raw) > 512000:
                raise ValueError("source member exceeds declared size limit")
            manifest[name] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            archive.writestr(info, raw)
        info = zipfile.ZipInfo("source_manifest.json", date_time=(1980, 1, 1, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o100644 << 16
        archive.writestr(info, json.dumps(manifest, ensure_ascii=False, sort_keys=True))
    archive_bytes = buffer.getvalue()
    prefix = "PAYLOAD = " + repr(base64.b64encode(archive_bytes).decode()) + "\n"
    prefix += "ARCHIVE_SHA = " + repr(hashlib.sha256(archive_bytes).hexdigest()) + "\n"
    prefix += "EXPECTED_FILES = " + repr(FILES) + "\n"
    task = (prefix + DRIVER).encode()
    if len(task) > 262144:
        raise ValueError("task exceeds the declared Colab source budget")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as handle:
        handle.write(task)
    print(json.dumps({"source_files": len(FILES), "task_bytes": len(task),
        "task_sha256": hashlib.sha256(task).hexdigest(),
        "archive_sha256": hashlib.sha256(archive_bytes).hexdigest()}))


if __name__ == "__main__":
    main()
