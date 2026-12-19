#!/usr/bin/env python3
"""Prospective single-attempt priority transport wrapper; no provider API calls."""
import time
STARTED = time.monotonic()
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import traceback
import types

BUNDLE = None
TRANSPORT_ID = None
PREPARE_LIMIT, SCIENCE_LIMIT, PREARCHIVE_LIMIT, PACK_LIMIT, TOTAL_LIMIT = 65, 480, 555, 590, 600
LOG_CAP = 262144


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def load_bundle():
    expected = ("priority_common", "priority_writer", "provider_export_mirror",
                "priority_phase", "frozen_legacy_wrapper")
    require(type(BUNDLE) is dict and set(BUNDLE) == set(expected) | {"inventory", "base_manifest"},
            "source bundle must be frozen before execution")
    decoded = {}
    for name, row in BUNDLE.items():
        raw = base64.b64decode(row["data"], validate=True)
        require(len(raw) == row["bytes"] and sha(raw) == row["sha256"], "embedded source identity: "+name)
        decoded[name] = raw
    modules = {}
    for name in expected:
        module = types.ModuleType(name)
        module.__file__ = "<source-bundle>/" + name + ".py"
        sys.modules[name] = module
        exec(compile(decoded[name], module.__file__, "exec"), module.__dict__)
        modules[name] = module
    return decoded, modules


def write_record(path, value, c):
    temporary = path.with_suffix(path.suffix+".tmp")
    with temporary.open("xb") as stream:
        stream.write(c.encode(value))
    os.replace(temporary, path)


def task_storage(root):
    total, files = 0, 0
    for directory, dirs, names in os.walk(root, followlinks=False):
        for name in dirs + names:
            path = Path(directory)/name
            require(not path.is_symlink(), "task storage contains a symlink")
        for name in names:
            observed = (Path(directory)/name).stat()
            require(stat.S_ISREG(observed.st_mode), "task storage contains a nonregular file")
            total += observed.st_size
            files += 1
    return {"observed_file_bytes": total, "observed_files": files,
            "scope": "phase-boundary task tree observation; not an unobserved source/runtime storage peak"}


def phase_logs(root, label):
    directory = root/"logs"
    directory.mkdir(exist_ok=True)
    return {stream: directory/(label+"."+stream+".txt") for stream in ("stdout", "stderr")}


def summarize_result(root, c):
    path = root/"outputs/step_projection/result.json"
    if not path.exists():
        return {"missing": True, "complete": False}
    pair, raw = c.file_bytes(path, 4*1024*1024, keep=True)
    value = c.parse(raw)
    return {"identity": pair, **{key: value.get(key) for key in (
        "complete", "invariants_passed", "outcome", "failure", "runtime",
        "actual_cost", "scientific_elapsed_seconds", "source_elapsed_seconds")}}


def emit(value, descriptor=1):
    raw = (json.dumps(value, sort_keys=True, allow_nan=False)+"\n").encode()
    require(len(raw) <= LOG_CAP, "outer log budget")
    while raw:
        written = os.write(descriptor, raw)
        require(written > 0, "outer log write failed")
        raw = raw[written:]


def main():
    decoded, modules = load_bundle()
    c, w = modules["priority_common"], modules["priority_writer"]
    require(type(TRANSPORT_ID) is str, "transport identity must be frozen before execution")
    identity = c.Identity(TRANSPORT_ID, sha(Path(__file__).read_bytes())).validate()
    if sys.argv[1:2] == ["_prepare"]:
        require(len(sys.argv) == 3, "prepare child argument count")
        root = c.root_path(sys.argv[2])
        modules["frozen_legacy_wrapper"].prepare(root)
        return 0
    require(len(sys.argv) in (1, 2), "unsupported provider arguments")
    if len(sys.argv) == 2:
        require(Path(sys.argv[1]).resolve() == Path(__file__).resolve(), "provider source argument identity")
    work = c.root_path(Path.cwd())
    self_raw = Path(__file__).read_bytes()
    prepared = w.PreparedExports(work/".priority-exports", identity)
    mirror = modules["provider_export_mirror"].CopyMirror(prepared, work, deadline=STARTED+TOTAL_LIMIT)
    mirror.install()
    # All30 real work-root files now exist before input preparation or science.
    root = work/"hepta_step_projection_task"
    root.mkdir(mode=0o700, exist_ok=False)
    (root/"cloud_step_projection_bundle.py").write_bytes(self_raw)
    science = c.Science(decoded["inventory"], decoded["base_manifest"])
    execution = {"schema": "hepta-priority-cloud-execution-v1", **identity.fields(),
                 "provider_timeout_seconds": TOTAL_LIMIT, "scientific_max_seconds": SCIENCE_LIMIT,
                 "preparation_deadline_seconds": PREPARE_LIMIT, "prearchive_deadline_seconds": PREARCHIVE_LIMIT,
                 "pack_deadline_seconds": PACK_LIMIT, "stages": [], "complete": False,
                 "scientific_launch_attempts_this_wrapper": 0, "scientific_launches_this_wrapper": 0, "automatic_retries": 0,
                 "input_contract": "original17 input identities; original8 source roles; original18 cells/167 science files",
                 "credentials_in_inputs": False}
    phase = modules["priority_phase"].run_phase
    environment = os.environ.copy()
    preparation_logs = {stream: work/(".priority-prepare."+stream+".txt") for stream in ("stdout", "stderr")}
    source_quiescent = True
    try:
        source_quiescent = False
        p = phase([sys.executable, str(Path(__file__).resolve()), "_prepare", str(root)],
                  environment=environment, logs=preparation_logs,
                  deadline=STARTED+PREPARE_LIMIT, cap=LOG_CAP)
        execution["preparation_process"] = p
        source_quiescent = "pid" not in p or p.get("group_absent") is True
        require(source_quiescent, "preparation group did not become quiescent")
        execution["preparation_logs"] = {
            stream: {"bytes_base64": base64.b64encode(path.read_bytes()).decode(),
                     "identity": c.file_bytes(path, LOG_CAP)}
            for stream, path in preparation_logs.items() if path.is_file()}
        require(p["complete"], "original pinned input preparation did not complete")
        provenance_raw = c.file_bytes(root/"input_provenance.json", 1024*1024, keep=True)[1]
        provenance = c.parse(provenance_raw)
        require(provenance["commit"] == c.COMMIT and len(provenance["files"]) == 17, "original preparation contract")
        require({v["path"]: {k: v[k] for k in ("bytes", "sha256")} for v in provenance["files"]}
                == science.inputs, "all17 original input identities")
        for name, expected in science.inputs.items():
            require(c.file_bytes(root/name, c.Budget().total) == expected, "prepared input changed: "+name)
        execution["task_storage_after_prepare"] = task_storage(root)
        require(STARTED+PREARCHIVE_LIMIT-time.monotonic() >= 490, "preparation left insufficient original execution window")
        environment["PYTHONPATH"] = str(root/"sources")
        argv = [sys.executable, str(root/"sources/run_generator_step_projection.py"),
                "--base-results", str(root/"inputs/original"),
                "--source-manifest", str(root/"sources/source_manifest.json"),
                "--source-manifest-sha256", "12710d79c2158bbd1a8c2fb129adcb83fd87a4f9410e8cfcc0153e48d3d66ea7",
                "--output", str(root/"outputs/step_projection"), "--request-id", c.SCIENCE,
                "--max-seconds", str(SCIENCE_LIMIT)]
        execution["scientific_launch_attempts_this_wrapper"] = 1
        source_quiescent = False
        stage = phase(argv, environment=environment, logs=phase_logs(root, "step_projection"),
                      deadline=min(STARTED+PREARCHIVE_LIMIT, time.monotonic()+SCIENCE_LIMIT+7), cap=LOG_CAP)
        execution["scientific_launches_this_wrapper"] = int("pid" in stage)
        stage["stage"], stage["request_id"], stage["work_seconds"] = "step_projection", c.SCIENCE, SCIENCE_LIMIT
        execution["stages"].append(stage)
        source_quiescent = "pid" not in stage or stage.get("group_absent") is True
        require(source_quiescent, "science group did not become quiescent")
        stage["result"] = summarize_result(root, c)
        stage["complete"] = stage["complete"] and stage["result"].get("complete") is True
        execution["complete"] = stage["complete"] and time.monotonic() <= STARTED+PREARCHIVE_LIMIT
    except Exception as error:
        execution["failure"] = {"type": type(error).__name__, "message": str(error)[:1000]}
    if not source_quiescent:
        emit({"complete": False, "source_group_quiescence_verified": False,
              "archive_skipped": True, "preparation_process": execution.get("preparation_process"),
              "stages": execution["stages"], "failure": execution.get("failure")})
        return 1
    execution["source_group_quiescence_verified"] = True
    execution["scientific_complete_reported"] = execution["complete"]
    execution["complete_scope"] = "scientific process/report only; separate work-root byte verification determines delivery"
    execution["elapsed_before_archive_seconds"] = time.monotonic()-STARTED
    execution["task_storage_before_pack"] = task_storage(root)
    execution["transport_logical_payload_envelope_bytes"] = mirror.logical_payload_envelope
    execution["logical_payload_formula"] = "S_peak(task tree incl inputs/science/logs) + 2B + 2K + bootstrap/preparation-log bytes; excludes filesystem block rounding/metadata and provider runtime; B512MiB is collection, not total disk allocation"
    write_record(root/"execution.json", execution, c)
    delivery, mirrored, failure = None, None, None
    try:
        delivery = w.pack(root, prepared, science, deadline=STARTED+PACK_LIMIT)
        mirrored = mirror.finish()
        require(not mirror.failures, "a mirror operation failed")
        require(delivery["required_exit_code"] == 0 and execution["complete"], "science or transport incomplete")
        require(time.monotonic() <= STARTED+TOTAL_LIMIT, "whole wrapper deadline exceeded")
    except Exception as error:
        failure = {"type": type(error).__name__, "message": str(error)[:1000]}
    complete = failure is None and mirrored is not None and mirrored["all_declared_files_verified"]
    summary = {"schema": "hepta-priority-wrapper-observation-v1", **identity.fields(),
               "complete": complete, "scientific_complete_reported": execution["complete"],
               "scientific_launch_attempts_this_wrapper": execution["scientific_launch_attempts_this_wrapper"],
               "scientific_launches_this_wrapper": execution["scientific_launches_this_wrapper"],
               "delivery_reported_complete": None if delivery is None else delivery.get("complete"),
               "work_mirror": mirrored, "mirror_failures": mirror.failures, "failure": failure,
               "elapsed_before_outer_log_write_seconds": time.monotonic()-STARTED,
               "old_result_recovered": False, "independent_science_audit_performed": False,
               "provider_calls": 0, "runtime_release_action_taken": False}
    emit(summary)
    return 0 if complete and time.monotonic() <= STARTED+TOTAL_LIMIT else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        emit({"complete": False, "failure": {"type": type(error).__name__, "message": str(error)[:1000]},
              "traceback": traceback.format_exc()[-16000:]}, descriptor=2)
        raise SystemExit(1)
