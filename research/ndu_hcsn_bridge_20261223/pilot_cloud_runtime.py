"""Fixed cloud cost-pilot wrapper; CONFIG and PAYLOAD are prepended."""
import os
for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"
import base64
import contextlib
from datetime import datetime, timezone
import gc
import hashlib
import importlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import platform
import runpy
import sys
import time
import traceback
import urllib.request
import zipfile

sys.dont_write_bytecode = True
started = time.perf_counter()
cwd = Path.cwd()
work, status_path = cwd/"hcsn_pilot_work", cwd/"execution_status.json"
artifact_path = cwd/"hcsn_train_cost_pilot.zip"
status = dict(schema="hepta.ndu.hcsn-bridge.cloud-pilot-status.v1", completed=False,
    phase="initializing", started_utc=datetime.now(timezone.utc).isoformat(),
    pilot_source_ref=CONFIG["pilot_source_ref"], protocol_sha256=CONFIG["protocol_sha256"],
    source_bundle_sha256=CONFIG["source_bundle_sha256"], embedded_source_sha256=CONFIG["source_sha256"],
    phase_reference_ref=CONFIG["phase_reference_ref"], downloads={}, pilot_entered=False,
    parameter_updates=0, scientific_training_started=False)
with status_path.open("x") as handle:
    json.dump(status, handle, indent=2, allow_nan=False)
with zipfile.ZipFile(artifact_path, "x", zipfile.ZIP_DEFLATED) as archive:
    archive.write(status_path, "initial_execution_status.json")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    with path.open("x") as handle:
        json.dump(value, handle, indent=2, allow_nan=False)
        handle.write("\n")


def save_status(phase=None):
    if phase is not None:
        status["phase"] = phase
    status["total_wall_seconds"] = time.perf_counter()-started
    temporary = cwd/"pilot_status.tmp"
    temporary.write_text(json.dumps(status, indent=2, allow_nan=False)+"\n")
    temporary.replace(status_path)


def download(name, url, path, expected_bytes, expected_sha):
    save_status("download_"+name)
    received = 0
    with urllib.request.urlopen(url, timeout=60) as response, path.open("xb") as target:
        final_url = response.url
        while True:
            block = response.read(1048576)
            if not block:
                break
            received += len(block)
            if received > expected_bytes:
                raise ValueError("Fixed download exceeded expected bytes: "+name)
            target.write(block)
    identity = digest(path)
    status["downloads"][name] = dict(requested_url=url, received_url=final_url,
                                     bytes=received, sha256=identity)
    if received != expected_bytes or identity != expected_sha:
        raise ValueError("Fixed download identity differs: "+name)
    save_status()


def environment_probe():
    result = dict(python=platform.python_version(), platform=platform.platform(),
        logical_cpu_count=os.cpu_count(), gc_enabled=gc.isenabled(),
        requested_threads={name: os.environ.get(name) for name in
                           ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")})
    result["dependency_versions"] = {name: importlib.import_module(name).__version__
                                     for name in ("numpy", "scipy", "mpmath")}
    try:
        result["available_cpu_affinity"] = sorted(os.sched_getaffinity(0))
        result["available_cpu_count"] = len(result["available_cpu_affinity"])
    except (AttributeError, OSError) as error:
        result["cpu_affinity_unavailable"] = type(error).__name__
    try:
        result["cpu_models"] = sorted({line.split(":", 1)[1].strip()
            for line in Path("/proc/cpuinfo").read_text().splitlines()
            if line.lower().startswith("model name")})
    except OSError as error:
        result["cpu_model_unavailable"] = type(error).__name__
    try:
        import threadpoolctl
        keys = ("user_api", "internal_api", "prefix", "version", "num_threads", "threading_layer", "architecture")
        result["threadpoolctl_version"] = threadpoolctl.__version__
        result["observed_threadpools"] = [{**{key: item.get(key) for key in keys},
            "library_filename": Path(item["filepath"]).name} for item in threadpoolctl.threadpool_info()]
    except Exception as error:
        result["threadpool_observation_unavailable"] = type(error).__name__
    return result


def verify_report(path, archive_path, protocol):
    value = json.loads(path.read_text())
    if (value["schema"] != "hepta.ndu.hcsn-bridge.train-cost-pilot.v1"
            or value["rows"] != 16 or value["generator_seed"] != 1103 or value["fixed_k"] != 4
            or value["repetitions"] != 3 or value["warmup_rows"] != 2
            or not value["no_parameter_update"] or not value["no_validation_test_or_outcome_selection"]):
        raise ValueError("Pilot report violates the frozen train-only contract")
    if value["archive_sha256"] != CONFIG["archive_sha256"]:
        raise ValueError("Pilot report input identity differs")
    if set(value["read_members"]) != set(protocol["decoded_members"]):
        raise ValueError("Pilot report decoded unexpected archive members")
    # Read the manifest only; no validation/test array is decoded by this wrapper.
    with zipfile.ZipFile(archive_path) as archive:
        manifest = json.loads(archive.read("FILE_MANIFEST.json"))["files"]
    for name, identity in value["read_members"].items():
        if identity != manifest[name]:
            raise ValueError("Pilot report member identity differs: "+name)
    if set(value["source_sha256"]) != {"bridge.py", "source_loader.py", "pilot_train_cost.py", "SOURCE_MANIFEST.json"}:
        raise ValueError("Pilot report source set differs")
    for name, identity in value["source_sha256"].items():
        if identity != CONFIG["source_sha256"][name]:
            raise ValueError("Pilot report source identity differs: "+name)
    if set(value["measurements"]) != {"forward", "forward_and_backward"}:
        raise ValueError("Pilot modes differ")
    if len(value["row_ids"]) != 16 or len(set(value["row_ids"])) != 16:
        raise ValueError("Pilot must retain all sixteen distinct original train row IDs")
    for mode, records in value["measurements"].items():
        if len(records) != 3 or [record["repetition"] for record in records] != [0, 1, 2]:
            raise ValueError("Pilot repetition count differs")
        for record in records:
            if record["rows"] != 16 or any(not math.isfinite(record[key]) or record[key] <= 0
                                           for key in ("wall_seconds", "cpu_seconds")):
                raise ValueError("Invalid raw pilot timing")
        if value["median_seconds_per_row"][mode] != sorted(record["wall_seconds"] for record in records)[1]/16:
            raise ValueError("Pilot median does not reproduce raw measurements")
    return value


def package(report):
    files = sorted(path for path in report.rglob("*") if path.is_file())
    manifest = {str(path.relative_to(report)): dict(bytes=path.stat().st_size, sha256=digest(path)) for path in files}
    temporary = cwd/"hcsn_pilot_archive.tmp"
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, str(path.relative_to(report)))
        archive.writestr("FILE_MANIFEST.json", json.dumps(dict(files=manifest, self_and_archive_excluded=True), indent=2)+"\n")
    if temporary.stat().st_size > CONFIG["artifact_byte_limit"]:
        raise ValueError("Complete pilot output exceeds profile; no pruning allowed")
    temporary.replace(artifact_path)
    return dict(name=artifact_path.name, bytes=artifact_path.stat().st_size, sha256=digest(artifact_path))


failure = None
report = work/"report"
try:
    work.mkdir(exist_ok=False)
    report.mkdir()
    source = report/"source"
    source.mkdir()
    raw_bundle = base64.b64decode(PAYLOAD)
    if hashlib.sha256(raw_bundle).hexdigest() != CONFIG["source_bundle_sha256"]:
        raise ValueError("Embedded source bundle identity differs")
    with zipfile.ZipFile(io.BytesIO(raw_bundle)) as archive:
        if (set(archive.namelist()) != set(CONFIG["source_sha256"])
                or len(archive.namelist()) != len(CONFIG["source_sha256"])):
            raise ValueError("Embedded pilot source member set differs")
        for name, expected in CONFIG["source_sha256"].items():
            relative = PurePosixPath(name)
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("Unsafe embedded source path")
            raw = archive.read(name)
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError("Embedded source identity differs: "+name)
            (source/relative).write_bytes(raw)
    if digest(source/"PILOT_CLOUD_PROTOCOL.json") != CONFIG["protocol_sha256"]:
        raise ValueError("Pilot cloud protocol differs")
    protocol = json.loads((source/"PILOT_CLOUD_PROTOCOL.json").read_text())
    input_archive = work/"confirmation_results.zip"
    download("confirmation_archive", CONFIG["archive_url"], input_archive,
             CONFIG["archive_bytes"], CONFIG["archive_sha256"])
    references = report/"reference"
    references.mkdir()
    for relative, expected in CONFIG["phase_references"].items():
        path = references/relative
        path.parent.mkdir(parents=True, exist_ok=True)
        download(relative, expected["url"], path, expected["bytes"], expected["sha256"])
    environment_before = environment_probe()
    write_json(report/"environment_before.json", environment_before)
    if any(name in sys.modules for name in ("bridge", "source_loader")):
        raise RuntimeError("A pilot module was unexpectedly preloaded")
    sys.path.insert(0, str(source))
    output = report/"train_cost_pilot.json"
    arguments_before = sys.argv[:]
    sys.argv = [str(source/"pilot_train_cost.py"), "--archive", str(input_archive),
                "--reference-root", str(references), "--output", str(output)]
    stdout, stderr = io.StringIO(), io.StringIO()
    status["pilot_started_utc"] = datetime.now(timezone.utc).isoformat()
    status["pilot_entered"] = True
    save_status("pilot_measurement")
    pilot_started, cpu_started = time.perf_counter(), time.process_time()
    try:
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            runpy.run_path(str(source/"pilot_train_cost.py"), run_name="__main__")
    finally:
        sys.argv = arguments_before
        status["pilot_wall_seconds"] = time.perf_counter()-pilot_started
        status["pilot_cpu_seconds"] = time.process_time()-cpu_started
        status["pilot_ended_utc"] = datetime.now(timezone.utc).isoformat()
        (report/"pilot_stdout.txt").write_text(stdout.getvalue())
        (report/"pilot_stderr.txt").write_text(stderr.getvalue())
        write_json(report/"environment_after.json", environment_probe())
    if output.stat().st_size > 1048576:
        raise ValueError("Pilot report unexpectedly exceeds one MiB")
    value = verify_report(output, input_archive, protocol)
    if any(digest(source/name) != identity for name, identity in CONFIG["source_sha256"].items()):
        raise ValueError("Embedded source changed during pilot")
    if any(digest(references/name) != identity["sha256"] for name, identity in CONFIG["phase_references"].items()):
        raise ValueError("Phase reference source changed during pilot")
    if digest(input_archive) != CONFIG["archive_sha256"]:
        raise ValueError("Input archive changed during pilot")
    status.update(pilot_report_verified=True, source_and_input_identities_unchanged=True,
        pilot_report_sha256=digest(output), median_seconds_per_row=value["median_seconds_per_row"],
        fixed_candidate_budget_estimate=value["fixed_candidate_budget_estimate"])
    write_json(report/"PILOT_RUN_RECEIPT.json", dict(
        pilot_source_ref=CONFIG["pilot_source_ref"], phase_reference_ref=CONFIG["phase_reference_ref"],
        source_sha256=CONFIG["source_sha256"], archive_sha256=CONFIG["archive_sha256"],
        pilot_started_utc=status["pilot_started_utc"], pilot_ended_utc=status["pilot_ended_utc"],
        pilot_wall_seconds=status["pilot_wall_seconds"], pilot_cpu_seconds=status["pilot_cpu_seconds"],
        report_sha256=digest(output), source_and_input_identities_unchanged=True,
        measurement_process_matches_environment_observations=True, scientific_training_started=False))
    receipt = package(report)
    status.update(completed=True, phase="completed", artifact_kind="complete_train_cost_pilot",
                  archive_receipt=receipt)
except Exception as error:
    failure = traceback.format_exc()
    status.update(completed=False, exception=type(error).__name__, message=str(error),
                  artifact_kind="incomplete_pilot_diagnostics")
    print(failure, file=sys.stderr, flush=True)
finally:
    status["ended_utc"] = datetime.now(timezone.utc).isoformat()
    save_status()
    if not status["completed"]:
        report.mkdir(parents=True, exist_ok=True)
        (report/"failure_traceback.txt").write_text(failure or "Pilot did not complete.\n")
        (report/"failure_execution_status.json").write_bytes(status_path.read_bytes())
        try:
            status["archive_receipt"] = package(report)
        except Exception as archive_error:
            status["failure_archive_error"] = type(archive_error).__name__+": "+str(archive_error)
            status["artifact_kind"] = "initial_status_only_after_archive_failure"
    status["collected_archive_sha256"] = digest(artifact_path)
    status["collected_archive_bytes"] = artifact_path.stat().st_size
    save_status()
    print(json.dumps(status, allow_nan=False), flush=True)
if not status["completed"]:
    raise SystemExit(1)
