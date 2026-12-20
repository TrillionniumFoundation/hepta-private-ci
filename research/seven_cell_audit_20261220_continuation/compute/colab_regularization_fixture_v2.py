"""One published fixture in the existing private CPU scientific child process."""

import contextlib
import datetime
import hashlib
import io
import json
import os
import resource
import runpy
import sys
import tarfile
import time
import traceback
import zipfile
from pathlib import Path, PurePosixPath

BUNDLE_SHA = "3442c72b755fa28d14376d585540bb944470a462a3c3704301522d1520a81f9a"
SOURCE_PIN = "5ff6bc1445cecec4b6266d2227d07969570c0996390888c00c748d483a3bc331"
SOURCE_COMMIT = "11ff7131961e1ced5de05c59c79c6e90e90f82e1"
PROTOCOL_SHA = "fefd58050329868c3e3154d1f875317bb2a03e06e3de56f457b6dc316bcbad34"
REL = Path("research/seven_cell_audit_20261220_continuation/learning_regularization")
FILE_CAP = 4194304
work = Path.cwd()
root = work / "regularization-root"
started, cpu_started = time.perf_counter_ns(), time.process_time_ns()
stdout, stderr = io.StringIO(), io.StringIO()
record = {
    "schema": "hepta.colab-regularization-fixture.v2",
    "status": "STARTED",
    "source_manifest_sha256": SOURCE_PIN,
    "source_publication_commit": SOURCE_COMMIT,
    "source_bundle_sha256": BUNDLE_SHA,
    "protocol_sha256": PROTOCOL_SHA,
    "scope": "fixed functional fixture; no formal seed, calibration or confirmation",
    "formal_study_data_generated": False,
    "started_utc": datetime.datetime.now(datetime.UTC).isoformat(),
    "python": sys.version,
    "pid": os.getpid(),
    "wrapper_argv": list(sys.argv),
    "timing_scope": "wrapper interval after stdlib imports; unchanged runtime enforces complete fresh-child limits; not whole-process elapsed time",
}
inventory = manifest = bundle = None
errors, postchecks = [], {}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, raw):
    with Path(path).open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def verify_inputs():
    require(bundle is not None and sha(bundle) == BUNDLE_SHA, "private archive bytes")
    require(inventory is not None, "complete inventory captured")
    for name, identity in inventory["files"].items():
        path = root / name
        require(
            not path.is_symlink() and path.stat().st_size == identity["bytes"]
            and sha(path) == identity["sha256"], "frozen input: " + name,
        )
    actual = set()
    for path in (root / "source").rglob("*"):
        require(not path.is_symlink() and path.name != "__pycache__" and path.suffix != ".pyc", "cache-free regular source tree")
        if path.is_file():
            actual.add(path.relative_to(root / "source").as_posix())
    require(manifest is not None and actual == set(manifest["files"]), "complete 141-source set")


def actual_imports():
    rows = {}
    mapping = manifest["modules"]
    source = (root / "source").resolve()
    for name, module in list(sys.modules.items()):
        if name == "__main__":
            continue  # runpy restored the wrapper; the receipt retains its own main.
        value = getattr(module, "__file__", None)
        path = Path(value).resolve() if value else None
        inside = path is not None and path.is_relative_to(source)
        if not inside and name not in mapping and name.split(".")[0] not in ("hepta_cells", "hepta_pred1"):
            continue
        require(name in mapping and path == source / mapping[name], "actual project origin: " + name)
        spec = getattr(module, "__spec__", None)
        require(spec is None or Path(spec.origin).resolve() == path, "loader origin")
        identity = manifest["files"][mapping[name]]
        require(path.stat().st_size == identity["bytes"] and sha(path) == identity["sha256"], "imported project bytes")
        rows[name] = {"path": mapping[name], "sha256": identity["sha256"]}
    return rows


try:
    require(not sys.flags.optimize, "unoptimized fixture assertions")
    limits = {name: list(resource.getrlimit(kind)) for name, kind in (
        ("CPU", resource.RLIMIT_CPU), ("AS", resource.RLIMIT_AS),
        ("FSIZE", resource.RLIMIT_FSIZE), ("CORE", resource.RLIMIT_CORE),
        ("NOFILE", resource.RLIMIT_NOFILE),
    )}
    affinity, nice = sorted(os.sched_getaffinity(0)), os.getpriority(os.PRIO_PROCESS, 0)
    record.update(actual_rlimits=limits, affinity=affinity, nice=nice)
    expected_limits = {"CPU": [45, 46], "AS": [1073741824, 1073741824],
                       "FSIZE": [FILE_CAP, FILE_CAP], "CORE": [0, 0], "NOFILE": [64, 64]}
    require(limits == expected_limits and len(affinity) == 1 and nice == 15, "unchanged private-cpu-process-60-v1 limits")
    require(not any(name == "numpy" or name.startswith("numpy.") for name in sys.modules), "NumPy not preloaded before fixture setup")
    for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[variable] = "1"
    record["bytecode"] = {
        "startup_flag_dont_write_bytecode": sys.flags.dont_write_bytecode,
        "before_project_imports": sys.dont_write_bytecode,
        "policy": "same cache-write switch as -B before project imports; not a claim that argv contained -B; reject all project caches",
        "freshness": "runtime scientific-child launch plus no preloaded project modules; no subprocess, exec or budget reset",
    }
    sys.dont_write_bytecode = True
    record["bytecode"]["effective_dont_write_bytecode"] = sys.dont_write_bytecode
    bundle = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"]) / "regularization-v2-source.zip"
    require(sha(bundle) == BUNDLE_SHA, "externally bound private archive")
    root.mkdir(exist_ok=False)
    with zipfile.ZipFile(bundle) as archive:
        inventory = json.loads(archive.read("BUNDLE_MANIFEST.json"))
        names = set(inventory["files"]) | {"BUNDLE_MANIFEST.json"}
        require(set(archive.namelist()) == names and len(archive.infolist()) == len(names) == 146, "exact archive inventory")
        for relative, identity in inventory["files"].items():
            name = PurePosixPath(relative)
            require(not name.is_absolute() and ".." not in name.parts and str(name) == relative and "\\" not in relative, "canonical relative input")
            content = archive.read(relative)
            require(len(content) == identity["bytes"] and hashlib.sha256(content).hexdigest() == identity["sha256"], "archive member: " + relative)
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            write(target, content)
            target.chmod(0o444)
    require(sha(root / "SOURCE_MANIFEST.json") == SOURCE_PIN and sha(root / "PROTOCOL.json") == PROTOCOL_SHA, "published source/protocol pins")
    manifest = json.loads((root / "SOURCE_MANIFEST.json").read_bytes())
    freeze = json.loads((root / "ROOT_FREEZE_CAPTURE.json").read_bytes())
    require(manifest["schema"] == "hepta.regularization-source.v2" and manifest["publication_commit"] == SOURCE_COMMIT and len(manifest["files"]) == 141 and manifest["study_data_generated"] is False and manifest["protocol_sha256"] == PROTOCOL_SHA, "published V2 source closure")
    require(freeze["source_pin"] == SOURCE_PIN and freeze["publication"] == SOURCE_COMMIT and freeze["closure_readback"] == {"total": 141, "bad": [], "publication": SOURCE_COMMIT}, "root freeze provenance")
    expected = {"SOURCE_MANIFEST.json", "PROTOCOL.json", "ROOT_FREEZE_CAPTURE.json", "LICENSE"} | {"source/" + name for name in manifest["files"]}
    require(set(inventory["files"]) == expected, "source-only capsule without data")
    for name in sys.modules:
        require(name == "__main__" or (name not in manifest["modules"] and name.split(".")[0] not in ("hepta_cells", "hepta_pred1")), "no preloaded project module")
    verify_inputs()
    for name, identity in manifest["files"].items():
        require(inventory["files"]["source/" + name] == identity, "archive/source linkage")
    require(json.loads((root / "PROTOCOL.json").read_bytes()) == json.loads((root / "source" / REL / "protocol.json").read_bytes()), "same source/run protocol object")
    record["source_verified_before_fixture"] = True
    entry = root / "source" / REL / "run.py"
    sys.argv = [str(entry), "--phase", "fixture", "--root", str(root), "--source-pin", SOURCE_PIN]
    record["scientific_argv"] = list(sys.argv)
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        runpy.run_path(str(entry), run_name="__main__")
    phase_path = root / "PHASE_RUNS/fixture/RESULT.json"
    result_path = root / "fixture/RESULT.json"
    phase, result = json.loads(phase_path.read_bytes()), json.loads(result_path.read_bytes())
    require(phase["status"] == "completed" and phase["phase"] == "fixture" and phase["source_pin"] == SOURCE_PIN and phase["protocol_sha256"] == PROTOCOL_SHA and phase["postchecks"] == {"source": "passed", "origins": "passed", "upstream": "passed"}, "original successful fixture phase")
    require(phase["intent_pin"] == sha(root / "PHASE_RUNS/fixture/INTENT.json") and phase["value"] == {"status": "PASS", "path": str(result_path), "sha256": sha(result_path)} and phase["artifact"] is None, "original phase binds exact fixture result")
    require(result["status"] == "PASS" and result["fixture"] is True and result["study_samples"] == 0 and result["constructed_fixture_labels"] == 12 and result["native_calls"] == 0, "functional fixture scope")
    require(not (root / "PHASE_RUNS/fixture/FAILURE.json").exists() and not (root / "fixture/FAILURE.json").exists(), "no surviving actual phase failure")
    require({path.name for path in (root / "PHASE_RUNS").iterdir()} == {"fixture"}, "exactly the fixture phase")
    forbidden = ("fit", "calibration", "confirmation", "FIT_SEAL.json", "CALIBRATION_SEAL.json", "RESULT.json", "PROPOSED_FIT_SEAL.json", "PROPOSED_CALIBRATION_SEAL.json", "PROPOSED_RESULT.json")
    require(not any((root / name).exists() for name in forbidden), "no later formal study output")
    record.update(status="CHECKED", fixture_result_sha256=sha(result_path), phase_result_sha256=sha(phase_path), fixture=result, phase_receipt=phase, numpy=sys.modules["numpy"].__version__)
except BaseException:  # noqa: BLE001 -- retain the original failure and completed prefix.
    errors.append({"stage": "fixture_or_preflight", "traceback": traceback.format_exc()})
finally:
    for label, action in (("frozen_inputs", verify_inputs), ("actual_origins", actual_imports)):
        try:
            value = action()
            postchecks[label] = "passed"
            if label == "actual_origins":
                record["actual_project_origins_after"] = value
                if record["status"] == "CHECKED":
                    expected_origins = dict(record["phase_receipt"]["imported_sources"])
                    expected_origins.pop("__main__")
                    require(value == expected_origins, "phase and post-run origins agree")
        except BaseException:  # noqa: BLE001 -- retain every finalization failure.
            postchecks[label] = "failed"
            errors.append({"stage": label, "traceback": traceback.format_exc()})
    record.update(
        status="PASS" if record["status"] == "CHECKED" and not errors else "FAILED",
        errors=errors, postchecks=postchecks,
        ended_utc_before_packaging=datetime.datetime.now(datetime.UTC).isoformat(),
        wrapper_wall_ns_before_packaging=time.perf_counter_ns() - started,
        wrapper_cpu_ns_before_packaging=time.process_time_ns() - cpu_started,
    )
    report_path = work / "regularization-v2-report.json"
    out_path = work / "regularization-v2.stdout"
    err_path = work / "regularization-v2.stderr"
    collection = {"schema": "hepta.colab-regularization-fixture-collection.v1", "status": "STARTED", "formal_study_data_generated": False}
    try:
        write(report_path, json_bytes(record))
        write(out_path, stdout.getvalue().encode())
        write(err_path, stderr.getvalue().encode())
        files = [report_path, out_path, err_path]
        if root.exists():
            files += sorted(path for path in root.rglob("*") if path.is_file())
        payloads = {}
        for path in files:
            require(not path.is_symlink(), "regular collected artifact")
            payloads[path.relative_to(work).as_posix()] = path.read_bytes()
        if record["status"] == "PASS":
            require(sha(bundle) == BUNDLE_SHA, "private archive unchanged at collection")
            for name, identity in inventory["files"].items():
                raw = payloads["regularization-root/" + name]
                require(len(raw) == identity["bytes"] and hashlib.sha256(raw).hexdigest() == identity["sha256"], "collected frozen input: " + name)
            for name, pin in (("fixture/RESULT.json", record["fixture_result_sha256"]), ("PHASE_RUNS/fixture/RESULT.json", record["phase_result_sha256"])):
                require(hashlib.sha256(payloads["regularization-root/" + name]).hexdigest() == pin, "collected original successful receipt")
        index = {name: {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()} for name, raw in payloads.items()}
        payloads["ARTIFACT_INDEX.json"] = json_bytes({"files": index})
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
            for name, raw in sorted(payloads.items()):
                item = tarfile.TarInfo(name)
                item.size, item.mode = len(raw), 0o600
                archive.addfile(item, io.BytesIO(raw))
        archive_bytes = buffer.getvalue()
        require(len(archive_bytes) <= FILE_CAP, "complete evidence within unchanged file cap")
        with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as archive:
            require(len(archive.getmembers()) == len(payloads), "complete archive count")
            for item in archive.getmembers():
                require(archive.extractfile(item).read() == payloads[item.name], "archive readback")
        write(work / "regularization-v2-evidence.tar.gz", archive_bytes)
        collection.update(status=record["status"], archive_bytes=len(archive_bytes), archive_sha256=hashlib.sha256(archive_bytes).hexdigest(), archive_entries=len(payloads), payload_index=index, complete_archive_readback=True)
    except BaseException:  # noqa: BLE001 -- packing never upgrades a failed/partial run.
        collection.update(status="FAILED", packaging_error=traceback.format_exc(), fixture_status=record["status"])
    collection.update(
        ended_utc=datetime.datetime.now(datetime.UTC).isoformat(),
        wrapper_wall_ns_before_collection_receipt=time.perf_counter_ns() - started,
        wrapper_cpu_ns_before_collection_receipt=time.process_time_ns() - cpu_started,
        cumulative_process_cpu_ns_before_collection_receipt=time.process_time_ns(),
        max_rss_kib_before_collection_receipt=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        timing_scope=record["timing_scope"],
    )
    write(work / "regularization-v2-collection.json", json_bytes(collection))
    print(json.dumps({"status": collection["status"], "formal_study_data_generated": False}))
if collection["status"] != "PASS":
    raise SystemExit(1)
