"""Runtime template: CONFIG and PAYLOAD are prepended by build_cloud.py."""
import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "2"
import base64
import hashlib
import io
import json
import pathlib
import shutil
import sys
import time
import traceback
import urllib.request
import zipfile

started = time.perf_counter()
cwd = pathlib.Path.cwd()
work = cwd/"benchmark_work"
status_path = cwd/"execution_status.json"
artifact_path = cwd/"benchmark_results.zip"
status = dict(schema="hepta.ndu.inference-benchmark.cloud-status.v1", started=True,
    completed=False, phase="initializing", source_bundle_sha256=CONFIG["source_bundle_sha256"],
    embedded_source_sha256=CONFIG["source_sha256"], parent_source_ref=CONFIG["parent_source_ref"],
    protocol_sha256=CONFIG["protocol_sha256"], confirmation_ref=CONFIG["confirmation_ref"],
    hia_ref=CONFIG["hia_ref"], downloads={})
with status_path.open("x", encoding="utf-8") as handle:
    json.dump(status, handle, indent=2, allow_nan=False)
with zipfile.ZipFile(artifact_path, "x", zipfile.ZIP_DEFLATED) as archive:
    archive.write(status_path, "execution_status.json")


def digest(path):
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(1048576)
            if not block:
                break
            hasher.update(block)
    return hasher.hexdigest()


def save_status(phase=None):
    if phase is not None:
        status["phase"] = phase
    status["total_wall_seconds"] = time.perf_counter()-started
    temporary = cwd/"execution_status.tmp"
    temporary.write_text(json.dumps(status, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    temporary.replace(status_path)


def download(name, url, path, limit, expected_sha256, expected_bytes=None):
    save_status("download_"+name)
    received = 0
    with urllib.request.urlopen(url, timeout=60) as response, path.open("xb") as target:
        received_url = response.url
        while True:
            block = response.read(1048576)
            if not block:
                break
            received += len(block)
            if received > limit:
                raise ValueError("Public download exceeded its byte bound: "+name)
            target.write(block)
    identity = digest(path)
    status["downloads"][name] = dict(requested_url=url, received_url=received_url,
                                    bytes=received, sha256=identity)
    if identity != expected_sha256 or (expected_bytes is not None and received != expected_bytes):
        raise ValueError("Public download identity mismatch: "+name)
    save_status()


failure_text = None
try:
    work.mkdir(exist_ok=False)
    source = work/"source"
    source.mkdir()
    payload = base64.b64decode(PAYLOAD)
    if hashlib.sha256(payload).hexdigest() != CONFIG["source_bundle_sha256"]:
        raise ValueError("Embedded source bundle identity mismatch")
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        if (set(archive.namelist()) != set(CONFIG["source_sha256"])
                or len(archive.namelist()) != len(CONFIG["source_sha256"])):
            raise ValueError("Embedded source member set differs")
        for name, expected in CONFIG["source_sha256"].items():
            relative = pathlib.PurePosixPath(name)
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("Unsafe embedded source path")
            raw = archive.read(name)
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError("Embedded source digest differs: "+name)
            destination = source/relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("xb") as handle:
                handle.write(raw)
    if digest(source/"PROTOCOL.json") != CONFIG["protocol_sha256"]:
        raise ValueError("Benchmark protocol identity mismatch")
    confirmation_zip = work/"confirmation_results.zip"
    download("confirmation_archive", CONFIG["confirmation_url"], confirmation_zip, 16777216,
             CONFIG["confirmation_sha256"], CONFIG["confirmation_bytes"])
    hia_dir = work/"hia_gate"
    hia_dir.mkdir()
    for name, expected in CONFIG["hia_file_sha256"].items():
        download("hia_"+name, CONFIG["hia_root_url"]+name, hia_dir/name, 1048576, expected)
    sys.path.insert(0, str(source))
    import benchmark
    save_status("benchmark_evaluation")
    output = work/"benchmark_outputs"
    result = benchmark.run(confirmation_zip, hia_dir, output)
    produced = output/"benchmark_results.zip"
    receipt = result["archive"]
    if produced.stat().st_size != receipt["bytes"] or digest(produced) != receipt["sha256"]:
        raise ValueError("Benchmark artifact differs from its archive receipt")
    if produced.stat().st_size > CONFIG["artifact_byte_limit"]:
        raise ValueError("Complete scientific artifact exceeds profile; no pruning allowed")
    temporary = cwd/"benchmark_results.tmp"
    with produced.open("rb") as incoming, temporary.open("xb") as target:
        shutil.copyfileobj(incoming, target)
    temporary.replace(artifact_path)
    status.update(completed=True, phase="completed", artifact_kind="complete_scientific_output",
        archive_receipt=receipt, timed_path_count=result["results"]["timed_paths"],
        warmup_path_count=result["results"]["warmup_paths"],
        semantic_gates=result["results"]["semantic_gates"],
        hia_same_policy_speed_comparison_valid=result["results"]["hia_same_policy_speed_comparison_valid"])
except Exception as error:
    failure_text = traceback.format_exc()
    status.update(completed=False, exception=type(error).__name__, message=str(error),
                  artifact_kind="failure_diagnostics_only")
    print(failure_text, file=sys.stderr, flush=True)
finally:
    save_status()
    if not status["completed"]:
        inventory = {}
        if work.exists():
            for path in sorted(work.rglob("*")):
                if path.is_file():
                    inventory[str(path.relative_to(work))] = dict(bytes=path.stat().st_size, sha256=digest(path))
        temporary = cwd/"benchmark_failure.tmp"
        with zipfile.ZipFile(temporary, "x", zipfile.ZIP_DEFLATED) as archive:
            archive.write(status_path, "execution_status.json")
            archive.writestr("failure_traceback.txt", failure_text or "Execution did not complete.\n")
            archive.writestr("partial_file_inventory.json", json.dumps(dict(
                partial_scientific_payload_not_in_this_diagnostic_archive=True,
                interpretation="Failure diagnostics only; no complete benchmark result asserted.",
                files=inventory), indent=2))
            for name in ("FAILURE.json", "GENERATION_SEALED_BEFORE_SCORING.json", "results.json"):
                path = work/"benchmark_outputs"/name
                if path.exists():
                    archive.write(path, "benchmark_outputs/"+name)
        temporary.replace(artifact_path)
    status["collected_archive_sha256"] = digest(artifact_path)
    status["collected_archive_bytes"] = artifact_path.stat().st_size
    save_status()
    print(json.dumps(status, allow_nan=False), flush=True)
if not status["completed"]:
    raise SystemExit(1)
