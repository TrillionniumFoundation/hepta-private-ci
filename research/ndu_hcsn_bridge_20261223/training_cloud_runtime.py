"""Frozen nine-run training wrapper; CONFIG and PAYLOAD are prepended."""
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
started, outer_stdout = time.perf_counter(), sys.stdout
cwd = Path.cwd()
work, status_path = cwd/"hcsn_training_work", cwd/"execution_status.json"
artifact_path = cwd/"hcsn_three_arm_results.zip"
status = dict(schema="hepta.ndu.hcsn-bridge.three-arm-cloud-status.v1", completed=False,
    phase="initializing", started_utc=datetime.now(timezone.utc).isoformat(),
    scientific_source_ref=CONFIG["scientific_source_ref"],
    cloud_protocol_sha256=CONFIG["cloud_protocol_sha256"],
    training_protocol_sha256=CONFIG["training_protocol_sha256"],
    source_bundle_sha256=CONFIG["source_bundle_sha256"], embedded_source_sha256=CONFIG["source_sha256"],
    phase_reference_ref=CONFIG["phase_reference_ref"], downloads={}, trainer_entered=False,
    completed_arm_count=0, quality_hidden_until_complete=True)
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
    temporary = cwd/"training_status.tmp"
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


class ProgressLog:
    """Retain exact raw stdout; expose only completion identity while training."""
    def __init__(self, handle, training):
        self.handle, self.pending, self.completed = handle, "", set()
        self.allowed = {(seed, arm) for seed in training["generator_seeds"] for arm in training["arms"]}

    def write(self, value):
        self.handle.write(value)
        self.pending += value
        while "\n" in self.pending:
            line, self.pending = self.pending.split("\n", 1)
            try:
                event = json.loads(line)
            except (ValueError, TypeError):
                continue
            if not isinstance(event, dict) or event.get("event") != "arm_complete":
                continue
            pair = (event.get("seed"), event.get("arm"))
            if pair not in self.allowed or pair in self.completed:
                raise ValueError("Unexpected or repeated training progress identity")
            self.completed.add(pair)
            status["completed_arm_count"] = len(self.completed)
            save_status("training")
            print(json.dumps(dict(event="arm_complete", seed=pair[0], arm=pair[1],
                completed_arm_count=len(self.completed), elapsed_seconds=time.perf_counter()-started)),
                file=outer_stdout, flush=True)
        return len(value)

    def flush(self):
        self.handle.flush()


def scientific_manifest(output):
    # The unmodified trainer emits a bare path-to-identity dictionary.
    manifest = json.loads((output/"FILE_MANIFEST.json").read_text())
    actual = {str(path.relative_to(output)): path for path in output.rglob("*")
              if path.is_file() and path != output/"FILE_MANIFEST.json"}
    if not isinstance(manifest, dict) or set(manifest) != set(actual):
        raise ValueError("Bare scientific manifest member set differs")
    for name, identity in manifest.items():
        path = actual[name]
        if path.is_symlink() or path.stat().st_size != identity["bytes"] or digest(path) != identity["sha256"]:
            raise ValueError("Scientific artifact identity differs: "+name)
    return manifest


def verify_completion(output, training, input_archive, source):
    summary = json.loads((output/"summary.json").read_text())
    if not summary.get("completed"):
        raise ValueError("Scientific run explicitly incomplete; retain every partial file")
    expected = {(seed, arm) for seed in training["generator_seeds"] for arm in training["arms"]}
    results = summary.get("results", [])
    identities = [(row["generator_seed"], row["arm"]) for row in results]
    if len(results) != 9 or set(identities) != expected or len(set(identities)) != 9:
        raise ValueError("All nine unique arm/seed results are required")
    if summary["protocol_sha256"] != CONFIG["training_protocol_sha256"]:
        raise ValueError("Scientific result protocol identity differs")
    wall = summary["workload_wall_seconds"]
    if not math.isfinite(wall) or not 0 < wall <= training["workload_wall_cap_seconds"]:
        raise ValueError("Scientific workload exceeded its frozen wall cap")
    manifest = scientific_manifest(output)
    epochs = training["training"]["epochs"]
    train_rows = training["rows"]["train"]
    updates = epochs*math.ceil(train_rows/training["training"]["batch_size"])
    for row in results:
        seed, arm = row["generator_seed"], row["arm"]
        prefix = f"models/seed_{seed}/{arm}"
        checkpoints = row["checkpoints"]
        if (len(checkpoints) != epochs+1 or [item["epoch"] for item in checkpoints] != list(range(epochs+1))
                or row["total_optimizer_updates"] != updates or row["training_rows"] != epochs*train_rows):
            raise ValueError("Scientific epoch/update exposure differs")
        for item in checkpoints:
            checkpoint = prefix+f"/epoch_{item['epoch']}.npz"
            if item["checkpoint"] != checkpoint or item["checkpoint_sha256"] != manifest[checkpoint]["sha256"]:
                raise ValueError("Checkpoint identity differs")
            if prefix+f"/epoch_{item['epoch']}.json" not in manifest:
                raise ValueError("Missing full epoch report")
            expected_updates = math.ceil(train_rows/training["training"]["batch_size"]) if item["epoch"] else 0
            if item["optimizer_updates"] != expected_updates or item["training_rows"] != (train_rows if item["epoch"] else 0):
                raise ValueError("Per-epoch update exposure differs")
            if json.loads((output/(prefix+f"/epoch_{item['epoch']}.json")).read_text()) != item:
                raise ValueError("Saved epoch report differs from scientific summary")
        selected = prefix+f"/epoch_{row['selected_epoch']}.npz"
        if (row["selected_epoch"] not in range(epochs+1) or row["selected_checkpoint"] != selected
                or row["selected_checkpoint_sha256"] != manifest[selected]["sha256"]
                or prefix+"/test_predictions.npz" not in manifest):
            raise ValueError("Selected checkpoint or full predictions missing")
    bridge = json.loads((output/"runtime_bridge_qualification.json").read_text())
    plain = json.loads((output/"plain_qualification.json").read_text())
    if not bridge["passed"] or not plain["passed"] or len(plain["directions"]) != 8:
        raise ValueError("Actual-runtime bridge or plain qualification failed")
    sealed = json.loads((source/"evidence/qualification.json").read_text())
    if (bridge["source_ref"] != CONFIG["phase_reference_ref"]
            or bridge["local_source_sha256"] != sealed["local_source_sha256"]
            or any(identity != CONFIG["source_sha256"][name] for name, identity in bridge["local_source_sha256"].items())):
        raise ValueError("Actual-runtime bridge qualification source binding differs")
    inputs = json.loads((output/"execution_inputs.json").read_text())
    if (inputs["protocol_sha256"] != CONFIG["training_protocol_sha256"]
            or inputs["archive_sha256"] != CONFIG["archive_sha256"] or inputs["protocol"] != training):
        raise ValueError("Scientific execution inputs differ")
    if set(inputs["source_sha256"]) != {"bridge.py", "source_loader.py", "qualify_bridge.py", "train_three_arm.py", "SOURCE_MANIFEST.json", "QUALIFICATION_PROTOCOL.json"}:
        raise ValueError("Scientific execution source set differs")
    for name, identity in inputs["source_sha256"].items():
        if identity != CONFIG["source_sha256"][name]:
            raise ValueError("Scientific execution source differs")
    read_members = json.loads((output/"read_members.json").read_text())
    expected_members = {f"old_bundle/data/{name}.npz" for name in
                        ("train", "validation_inputs", "validation_targets", "test_inputs", "test_targets")}
    expected_members.update(f"old_bundle/run/training/seed_{seed}/joint.npz" for seed in training["generator_seeds"])
    with zipfile.ZipFile(input_archive) as original:
        original_manifest = json.loads(original.read("FILE_MANIFEST.json"))["files"]
    if set(read_members) != expected_members or any(value != original_manifest[name] for name, value in read_members.items()):
        raise ValueError("Scientific split/checkpoint input identities differ")
    return dict(complete_arm_seed_runs=9, epoch_checkpoint_count=9*(epochs+1), test_prediction_files=9,
        bare_scientific_manifest_verified=True, scientific_member_count=len(manifest)+1,
        bridge_qualification_passed=True, plain_eight_block_qualification_passed=True,
        workload_wall_seconds=wall, scientific_summary_sha256=digest(output/"summary.json"))


def package(report):
    files = sorted(path for path in report.rglob("*") if path.is_file())
    if any(path.is_symlink() for path in files):
        raise ValueError("Unexpected report symlink")
    manifest = {str(path.relative_to(report)): dict(bytes=path.stat().st_size, sha256=digest(path)) for path in files}
    temporary = cwd/"hcsn_training_archive.tmp"
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, str(path.relative_to(report)))
        archive.writestr("FILE_MANIFEST.json", json.dumps(dict(files=manifest, self_and_archive_excluded=True), indent=2)+"\n")
    if temporary.stat().st_size > CONFIG["artifact_byte_limit"]:
        raise ValueError("Complete training output exceeds profile; no pruning allowed")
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
        raise ValueError("Embedded training source bundle differs")
    with zipfile.ZipFile(io.BytesIO(raw_bundle)) as archive:
        if (set(archive.namelist()) != set(CONFIG["source_sha256"])
                or len(archive.namelist()) != len(CONFIG["source_sha256"])):
            raise ValueError("Embedded training source member set differs")
        for name, expected in CONFIG["source_sha256"].items():
            relative = PurePosixPath(name)
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("Unsafe embedded source path")
            raw = archive.read(name)
            if hashlib.sha256(raw).hexdigest() != expected:
                raise ValueError("Embedded scientific source identity differs: "+name)
            path = source/relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    if (digest(source/"TRAINING_CLOUD_PROTOCOL.json") != CONFIG["cloud_protocol_sha256"]
            or digest(source/"TRAINING_PROTOCOL.json") != CONFIG["training_protocol_sha256"]):
        raise ValueError("Frozen training protocol identity differs")
    training = json.loads((source/"TRAINING_PROTOCOL.json").read_text())
    input_archive = work/"confirmation_results.zip"
    download("confirmation_archive", CONFIG["archive_url"], input_archive,
             CONFIG["archive_bytes"], CONFIG["archive_sha256"])
    references = report/"reference"
    references.mkdir()
    for relative, expected in CONFIG["phase_references"].items():
        path = references/relative
        path.parent.mkdir(parents=True, exist_ok=True)
        download(relative, expected["url"], path, expected["bytes"], expected["sha256"])
    write_json(report/"environment_before.json", environment_probe())
    if any(name in sys.modules for name in ("bridge", "source_loader", "qualify_bridge", "train_three_arm")):
        raise RuntimeError("A scientific training module was unexpectedly preloaded")
    sys.path.insert(0, str(source))
    output = report/"training_outputs"
    arguments_before = sys.argv[:]
    sys.argv = [str(source/"train_three_arm.py"), "--archive", str(input_archive),
        "--reference-root", str(references), "--protocol", str(source/"TRAINING_PROTOCOL.json"),
        "--output", str(output)]
    status["training_started_utc"] = datetime.now(timezone.utc).isoformat()
    status["trainer_entered"] = True
    save_status("training")
    training_started, cpu_started = time.perf_counter(), time.process_time()
    exit_code = None
    with (report/"trainer_stdout.txt").open("x") as raw_stdout, (report/"trainer_stderr.txt").open("x") as raw_stderr:
        progress = ProgressLog(raw_stdout, training)
        try:
            with contextlib.redirect_stdout(progress), contextlib.redirect_stderr(raw_stderr):
                try:
                    runpy.run_path(str(source/"train_three_arm.py"), run_name="__main__")
                except SystemExit as error:
                    exit_code = error.code
        finally:
            sys.argv = arguments_before
            status["training_entry_wall_seconds"] = time.perf_counter()-training_started
            status["training_entry_cpu_seconds"] = time.process_time()-cpu_started
            status["training_ended_utc"] = datetime.now(timezone.utc).isoformat()
            status["completed_arm_count"] = len(progress.completed)
            write_json(report/"environment_after.json", environment_probe())
    if exit_code not in (None, 0):
        raise RuntimeError("Scientific trainer returned nonzero SystemExit; all partial files retained: "+str(exit_code))
    if len(progress.completed) != 9:
        raise ValueError("Nine arm-completion events required before result inspection")
    completion = verify_completion(output, training, input_archive, source)
    if any(digest(source/name) != identity for name, identity in CONFIG["source_sha256"].items()):
        raise ValueError("Scientific source changed during training")
    if any(digest(references/name) != identity["sha256"] for name, identity in CONFIG["phase_references"].items()):
        raise ValueError("Phase reference changed during training")
    if digest(input_archive) != CONFIG["archive_sha256"]:
        raise ValueError("Frozen input archive changed during training")
    write_json(report/"WRAPPER_COMPLETION_GATE.json", completion)
    write_json(report/"TRAINING_RUN_RECEIPT.json", dict(
        scientific_source_ref=CONFIG["scientific_source_ref"], phase_reference_ref=CONFIG["phase_reference_ref"],
        source_sha256=CONFIG["source_sha256"], archive_sha256=CONFIG["archive_sha256"],
        training_started_utc=status["training_started_utc"], training_ended_utc=status["training_ended_utc"],
        training_entry_wall_seconds=status["training_entry_wall_seconds"],
        training_entry_cpu_seconds=status["training_entry_cpu_seconds"],
        source_and_input_identities_unchanged=True, measurement_and_environment_same_process=True,
        quality_hidden_from_progress=True, completion_gate=completion))
    receipt = package(report)
    status.update(completed=True, phase="completed", artifact_kind="complete_nine_run_training",
        completion_gate=completion, source_and_input_identities_unchanged=True, archive_receipt=receipt)
except Exception as error:
    failure = traceback.format_exc()
    status.update(completed=False, exception=type(error).__name__, message=str(error),
                  artifact_kind="incomplete_training_and_diagnostics")
    scientific_failure = report/"training_outputs/summary.json"
    try:
        if scientific_failure.exists():
            value = json.loads(scientific_failure.read_text())
            if value.get("completed") is False:
                status["scientific_failure"] = {name: value.get(name) for name in
                                               ("error_type", "error", "workload_wall_seconds")}
    except (OSError, ValueError):
        status["scientific_failure_receipt_unreadable"] = True
    print(failure, file=sys.stderr, flush=True)
finally:
    status["ended_utc"] = datetime.now(timezone.utc).isoformat()
    save_status()
    if not status["completed"]:
        report.mkdir(parents=True, exist_ok=True)
        (report/"failure_traceback.txt").write_text(failure or "Training did not complete.\n")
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
