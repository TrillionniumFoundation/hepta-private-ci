"""Reviewed once-only local driver for a JSON DAG, never an editor/model call.

The trusted request pins three interpreter sources plus program, capsule and
original support bytes. All are copied into a newly created run directory
before a durable intent and one subprocess launch. An existing run directory
is refused. No retry, candidate repair or search loop is implemented.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import subprocess
import sys
import time


SOURCE_NAMES = ("bounded_dag.py", "candidate_words.py", "run_graph_once.py")
ONE_GIB = 1024 * 1024 * 1024
FOUR_MIB = 4 * 1024 * 1024


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encoded(value):
    return (json.dumps(value, ensure_ascii=True, sort_keys=True,
                       indent=2, allow_nan=False) + "\n").encode("ascii")


def must(condition, message):
    if not condition:
        raise ValueError(message)


def regular(path, byte_limit):
    path = Path(path)
    must(path.is_absolute() and ".." not in path.parts, "absolute normalized path required")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(descriptor)
        must(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and
             0 < before.st_size <= byte_limit, "bounded single-link regular file required")
        chunks, total = [], 0
        while True:
            block = os.read(descriptor, min(65_536, byte_limit + 1 - total))
            if not block:
                break
            chunks.append(block); total += len(block)
            must(total <= byte_limit, "input grew beyond limit")
        after = os.fstat(descriptor)
        must((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
             "input changed during read")
        return b"".join(chunks)
    finally:
        os.close(descriptor)


def json_read(raw):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            must(key not in out, "duplicate JSON key")
            out[key] = value
        return out

    def constant(value):
        raise ValueError("nonfinite JSON constant " + value)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=constant)


def write_new(path, raw):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(descriptor, "wb", closefd=False) as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    finally:
        os.close(descriptor)


def sync_directory(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def pinned(item, limit):
    must(type(item) is dict and set(item) == {"path", "bytes", "sha256"}, "pin schema")
    raw = regular(item["path"], limit)
    must(type(item["bytes"]) is int and len(raw) == item["bytes"] and
         sha(raw) == item["sha256"], "pinned bytes differ")
    return raw


def verify_request(request):
    must(type(request) is dict and set(request) == {
        "schema", "purpose", "execution_key", "program", "capsule_manifest",
        "input_directory", "original_support", "source_sha256", "output_directory"
    }, "request schema")
    must(request["schema"] == "wsp-local-dag-once-request-v1", "request version")
    must(request["purpose"] in ("finite-qualification", "single-editor-candidate"), "purpose")
    key = request["execution_key"]
    must(type(key) is str and 1 <= len(key) <= 120 and
         all(c.isascii() and (c.isalnum() or c in "-_") for c in key), "execution key")
    must(type(request["source_sha256"]) is dict and
         set(request["source_sha256"]) == set(SOURCE_NAMES), "exact source closure")
    for path_key in ("input_directory", "output_directory"):
        value = request[path_key]
        must(type(value) is str and Path(value).is_absolute() and ".." not in Path(value).parts,
             "absolute directory")


def freeze_inputs(request_raw):
    request = json_read(request_raw)
    verify_request(request)
    source_root = Path(__file__).resolve().parent
    sources = {}
    for filename in SOURCE_NAMES:
        raw = regular(source_root / filename, 262_144)
        must(sha(raw) == request["source_sha256"][filename], "source closure changed: " + filename)
        sources[filename] = raw
    program = pinned(request["program"], 16_384)
    capsule = pinned(request["capsule_manifest"], 65_536)
    original = pinned(request["original_support"], 10_752)
    must(len(original) == 10_752, "original support length")
    # Shape/cost semantics are checked by the pinned interpreter in the child.
    # The parent only validates bounded capture names and lengths before IO.
    declaration = json_read(capsule)
    must(type(declaration) is dict and type(declaration.get("arrays")) is list and
         1 <= len(declaration["arrays"]) <= 80, "bounded capsule array list")
    inputs, size = {}, 0
    for spec in declaration["arrays"]:
        must(type(spec) is dict and type(spec.get("name")) is str, "array metadata")
        name = spec["name"]
        must(1 <= len(name) <= 64 and name[0].isascii() and name[0].isalpha() and
             all(c.isascii() and (c.isalnum() or c == "_") for c in name) and name not in inputs,
             "bounded unique array name")
        raw = regular(Path(request["input_directory"]) / (name + ".bin"), 8 * 1024 * 1024)
        must(type(spec.get("bytes")) is int and len(raw) == spec["bytes"] and
             sha(raw) == spec.get("sha256"), "capsule array pin")
        inputs[name] = raw; size += len(raw)
        must(size <= 8 * 1024 * 1024, "capsule total bytes")
    out = Path(request["output_directory"])
    must(out.parent.is_dir(), "output parent must already exist")
    os.mkdir(out, 0o700)  # Existing/uncertain attempts are never relaunched.
    for directory in ("source", "inputs"):
        os.mkdir(out / directory, 0o700)
    write_new(out / "REQUEST.json", request_raw)
    write_new(out / "PROGRAM.json", program)
    write_new(out / "CAPSULE_MANIFEST.json", capsule)
    write_new(out / "ORIGINAL_2688.f32le", original)
    for filename, raw in sources.items():
        write_new(out / "source" / filename, raw)
    for name, raw in inputs.items():
        write_new(out / "inputs" / (name + ".bin"), raw)
    intent = {
        "schema": "wsp-local-dag-once-intent-v1", "execution_key": request["execution_key"],
        "request_sha256": sha(request_raw), "program_sha256": sha(program),
        "capsule_manifest_sha256": sha(capsule), "original_support_sha256": sha(original),
        "source_sha256": request["source_sha256"],
        "wall_seconds_max": 60, "rlimit_cpu_seconds": 30,
        "rlimit_as_bytes": ONE_GIB, "rlimit_fsize_bytes": FOUR_MIB,
        "one_child_max": 1, "target_calls": 0, "editor_calls": 0,
        "network_operations_implemented": 0, "retry_allowed": False,
        "isolation_scope": "trusted reviewed interpreter with a data-only graph; "
                           "no claim of hostile native-library or OS isolation",
    }
    write_new(out / "INTENT.json", encoded(intent))
    for directory in (out / "source", out / "inputs", out):
        sync_directory(directory)
    sync_directory(out.parent)
    return out, intent


def child(out):
    must(sys.platform == "linux", "this qualified resource adapter requires Linux")
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (ONE_GIB, ONE_GIB))
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (FOUR_MIB, FOUR_MIB))
    intent = json_read(regular(out / "INTENT.json", 65_536))
    request_raw = regular(out / "REQUEST.json", 65_536)
    must(sha(request_raw) == intent["request_sha256"], "request identity")
    request = json_read(request_raw); verify_request(request)
    must(str(out) == request["output_directory"], "output identity")
    for filename in SOURCE_NAMES:
        must(sha(regular(out / "source" / filename, 262_144)) == intent["source_sha256"][filename],
             "frozen source identity")
    sys.path.insert(0, str(out / "source"))
    from bounded_dag import admit, evaluate, EvaluationFailure
    from candidate_words import validate_candidate
    program = regular(out / "PROGRAM.json", 16_384)
    capsule = regular(out / "CAPSULE_MANIFEST.json", 65_536)
    original = regular(out / "ORIGINAL_2688.f32le", 10_752)
    must(sha(program) == intent["program_sha256"] and
         sha(capsule) == intent["capsule_manifest_sha256"] and
         sha(original) == intent["original_support_sha256"], "frozen input identities")
    admission = admit(program, capsule)
    inputs = {spec.name: regular(out / "inputs" / (spec.name + ".bin"), 8 * 1024 * 1024)
              for spec in admission.arrays}
    for name in ("W_gate", "W_up", "W_down"):
        spec = next((s for s in admission.arrays if s.name == name), None)
        must(spec is not None and spec.shape == (896,) and spec.dtype == "f32le" and spec.role == "weight",
             "all original weight inputs must be explicit and correctly typed")
    must(b"".join(inputs[name] for name in ("W_gate", "W_up", "W_down")) == original,
         "capsule original support differs")
    write_new(out / "ADMISSION.json", encoded(admission.report()))
    try:
        execution = evaluate(admission, inputs)
    except EvaluationFailure as error:
        write_new(out / "TRACE.json", encoded(list(error.trace)))
        write_new(out / "EVALUATION_FAILURE.json", encoded({
            "code": error.code, "detail": error.detail, "costs": error.costs,
            "candidate_produced": False, "retry_allowed": False}))
        raise
    write_new(out / "TRACE.json", encoded(list(execution.trace)))
    write_new(out / "EXECUTION.json", execution.report_json + b"\n")
    # Retain the single actual word set even if the exact budget rejects it.
    write_new(out / "CANDIDATE_2688.f32le", execution.replacement_f32le)
    try:
        proof = validate_candidate(original, execution.replacement_f32le, sha(original))
    except Exception as error:
        write_new(out / "CANDIDATE_REJECTION.json", encoded({
            "type": type(error).__name__, "message": str(error)[:512],
            "candidate_sha256": sha(execution.replacement_f32le), "repair_allowed": False}))
        raise
    write_new(out / "CANDIDATE_BUDGET.json", encoded(proof))
    write_new(out / "CHILD_RESULT.json", encoded({
        "completed": True, "candidate_admitted": True,
        "program_sha256": sha(program), "candidate_sha256": sha(execution.replacement_f32le),
        "target_calls": 0, "editor_calls": 0, "backwards": 0, "optimizer_steps": 0}))
    sync_directory(out)
    return 0


def parent(request_path):
    request_raw = regular(request_path, 65_536)
    out, intent = freeze_inputs(request_raw)
    command = [sys.executable, "-I", "-B", str(out / "source" / "run_graph_once.py"),
               "--child", str(out)]
    environment = {"PATH": "/usr/bin:/bin", "OPENBLAS_NUM_THREADS": "1",
                   "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                   "NUMEXPR_NUM_THREADS": "1"}
    started = time.monotonic()
    timed_out = False
    with open(out / "STDOUT", "xb") as stdout, open(out / "STDERR", "xb") as stderr:
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=stdout,
                                   stderr=stderr, env=environment, cwd=out, close_fds=True)
        write_new(out / "START.json", encoded({"pid": process.pid, "command": command,
                                               "intent_sha256": sha(encoded(intent))}))
        try:
            return_code = process.wait(timeout=60)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.kill()
            return_code = process.wait()
        stdout.flush(); stderr.flush(); os.fsync(stdout.fileno()); os.fsync(stderr.fileno())
    completed = return_code == 0 and (out / "CHILD_RESULT.json").is_file()
    if completed:
        actual = json_read(regular(out / "CHILD_RESULT.json", 65_536))
        completed = actual.get("completed") is True and actual.get("candidate_admitted") is True
    status = {"schema": "wsp-local-dag-once-status-v1", "exit_code": return_code,
              "parent_wall_seconds": time.monotonic() - started, "wall_timeout": timed_out,
              "completed": completed, "candidate_admitted": completed,
              "execution_key": intent["execution_key"], "retry_allowed": False,
              "target_calls": 0, "editor_calls": 0,
              "resource_scope": "Linux child CPU/address-space/file-size limits and parent wall deadline; "
                                "not a benchmark of model editing or a hostile-code sandbox"}
    write_new(out / "STATUS.json", encoded(status)); sync_directory(out)
    print(json.dumps(status, sort_keys=True))
    return 0 if completed else 2


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--request", type=Path)
    group.add_argument("--child", type=Path)
    options = parser.parse_args()
    try:
        return child(options.child) if options.child else parent(options.request)
    except Exception as error:
        print(json.dumps({"completed": False, "type": type(error).__name__,
                          "message": str(error)[:1024], "retry_allowed": False}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
