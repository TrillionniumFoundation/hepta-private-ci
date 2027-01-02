"""One new saved-record arithmetic identity, with create-only bounded evidence."""
import argparse
import fractions
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

KEY = "wsp-bd719729-train30-post-release-sparse-identity-v1"
WORK_SECONDS = 20
ALARM_SECONDS = 25
OUTPUT_BYTES = 2 * 1024 * 1024
OUTPUT_FILES = 16
INPUTS = {
 "COUNTERFACTUAL_RESULT.private.json": (24970, "1d6fc80f1351ea7306fb45d02ae5b2f63c40e2725f6bcf7099cf2228cdc76a55"),
 "SPARSE_DOMAIN_PROJECTION.private.json": (30676, "163290a7001d9e7592f672d64214de7b582eba644bf6f4bceae58dca3c51f108"),
 "UNPROTECTED_TRUTH_ROWS.private.json": (189963, "d1a8c70a8602d5ca262b63b427494da912d712a6489dda40513ee9072948de66"),
}
START = None
OUT = None
USED = 0
EVENTS = 0
JOURNAL_FD = None
PREFIX_POISONED = False

def need(ok, code):
    if not ok:
        raise ValueError(code)

def alarm_exit(signum, frame):
    os._exit(124 if signum == signal.SIGALRM else 152)

def resources():
    global START
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (256*1024*1024, 256*1024*1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2*1024*1024, 2*1024*1024))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    cpus = os.sched_getaffinity(0)
    need(bool(cpus), "AVAILABLE_CPU")
    os.sched_setaffinity(0, {min(cpus)})
    signal.signal(signal.SIGALRM, alarm_exit)
    signal.signal(signal.SIGXCPU, alarm_exit)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU, signal.SIGTERM})
    START = time.monotonic()
    signal.alarm(ALARM_SECONDS)

def due():
    need(START is not None and time.monotonic()-START < WORK_SECONDS, "WORK_DEADLINE")
    ru = resource.getrusage(resource.RUSAGE_SELF)
    need(ru.ru_utime+ru.ru_stime <= 5, "CPU_SUCCESS_GATE")

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def wire(value):
    return (json.dumps(value, sort_keys=True, separators=(",",":"), ensure_ascii=True,
                       allow_nan=False)+"\n").encode("ascii")

def json_value(raw):
    def pairs(items):
        obj = {}
        for k,v in items:
            need(k not in obj, "NO_DUPLICATE_JSON_KEYS")
            obj[k] = v
        return obj
    def reject(x):
        raise ValueError("FINITE_JSON_ONLY")
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)

def read_regular(path, cap):
    path = Path(path)
    need(path.is_absolute() and str(path.resolve(strict=True)) == str(path),
         "CANONICAL_READ_PATH")
    fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW)
    try:
        first = os.fstat(fd)
        need(stat.S_ISREG(first.st_mode) and 0 <= first.st_size <= cap, "BOUNDED_REGULAR_FILE")
        chunks, length = [], 0
        while True:
            block = os.read(fd, min(65536, cap+1-length))
            if not block:
                break
            length += len(block)
            need(length <= cap, "READ_CAP")
            chunks.append(block)
        last = os.fstat(fd)
        need((first.st_dev,first.st_ino,first.st_size,first.st_mtime_ns) ==
             (last.st_dev,last.st_ino,last.st_size,last.st_mtime_ns), "READ_STABLE_IDENTITY")
        raw = b"".join(chunks)
        need(len(raw) == first.st_size, "COMPLETE_FILE_READ")
        return raw
    finally:
        os.close(fd)

def directory_fsync():
    fd = os.open(OUT, os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def full_write(fd, raw):
    global PREFIX_POISONED
    try:
        offset = 0
        while offset < len(raw):
            n = os.write(fd, raw[offset:])
            need(n > 0, "FULL_WRITE")
            offset += n
        os.fsync(fd)
    except BaseException:
        PREFIX_POISONED = True
        raise

def reserve(raw):
    global USED
    need(not PREFIX_POISONED and len(raw) <= 1024*1024 and
         USED+len(raw) <= OUTPUT_BYTES, "EVIDENCE_BYTE_CAP")
    USED += len(raw)

def save(name, value):
    need(type(name) is str and "/" not in name and name not in (".",".."), "LEAF_NAME")
    raw = wire(value)
    reserve(raw)
    fd = os.open(OUT/name, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
    try:
        full_write(fd, raw)
    finally:
        os.close(fd)
    directory_fsync()
    need(read_regular(OUT/name, 1024*1024) == raw, "SAVED_BYTES_READBACK")
    return {"path":name, "bytes":len(raw), "sha256":sha(raw)}

def emit(event, payload):
    global EVENTS
    need(EVENTS < 16 and JOURNAL_FD is not None, "FINITE_EVENT_CAP")
    record = {"execution_id":KEY, "ordinal":EVENTS, "event":event, "payload":payload}
    raw = wire(record)
    reserve(raw)
    full_write(JOURNAL_FD, raw)
    EVENTS += 1

def descriptor(path, cap):
    raw = read_regular(Path(path), cap)
    return {"path":str(path), "bytes":len(raw), "sha256":sha(raw)}

def runtime():
    candidates = [Path(sys.executable).resolve(strict=True)]
    for module in (fractions, math, json, hashlib, resource, signal):
        name = getattr(module, "__file__", None)
        if name:
            candidates.append(Path(name).resolve(strict=True))
    unique = sorted(set(candidates), key=str)
    items = [descriptor(p, 32*1024*1024) for p in unique]
    need(sum(x["bytes"] for x in items) <= 64*1024*1024, "LISTED_RUNTIME_BYTE_CAP")
    return {"python_version":sys.version, "executable":str(Path(sys.executable).resolve()),
            "listed_runtime_files":items, "full_runtime_closure_claimed":False,
            "numpy_torch_imported":False}

def bound_sources(root):
    raw = read_regular(root/"SOURCE_FREEZE.json", 32768)
    freeze = json_value(raw)
    need(freeze.get("schema") == "hepta.train30.post-release-sparse.source-freeze.v1",
         "SOURCE_FREEZE_SCHEMA")
    members = freeze.get("files")
    need(type(members) is list and 2 <= len(members) <= 12, "FINITE_SOURCE_MEMBERS")
    seen, current = set(), []
    for item in members:
        rel = item["path"]
        need(type(rel) is str and not rel.startswith("/") and
             all(p not in ("", ".", "..") for p in rel.split("/")) and rel not in seen,
             "RELATIVE_UNIQUE_SOURCE")
        seen.add(rel)
        observed = descriptor(root/rel, 131072)
        need(observed["bytes"] == item["bytes"] and observed["sha256"] == item["sha256"],
             "EXACT_FROZEN_SOURCE")
        current.append({"path":rel,"bytes":observed["bytes"],"sha256":observed["sha256"]})
    need({"run_once.py","source/sparse_identity.py"} <= seen, "TWO_ACTIVE_SOURCE_MEMBERS")
    return {"freeze_bytes":len(raw),"freeze_sha256":sha(raw),"files":current}

def bound_inputs(root):
    records, values = {}, {}
    for name,(size,digest) in INPUTS.items():
        raw = read_regular(root/name, 262144)
        need(len(raw) == size and sha(raw) == digest, "EXACT_SAVED_INPUT")
        records[name] = {"bytes":len(raw),"sha256":sha(raw)}
        values[name] = raw
    return records, values

def inventory():
    rows, total = [], 0
    for p in sorted(OUT.iterdir(), key=lambda p:p.name):
        raw = read_regular(p, 1024*1024)
        rows.append({"path":p.name,"bytes":len(raw),"sha256":sha(raw)})
        total += len(raw)
    need(len(rows) <= OUTPUT_FILES and total <= OUTPUT_BYTES, "WHOLE_OUTPUT_LIMIT")
    return {"files":rows,"bytes":total,"count":len(rows)}

def main():
    global OUT, JOURNAL_FD
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("metadata","run"), required=True)
    parser.add_argument("--input-root", required=True)
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--admission")
    parser.add_argument("--metadata-result")
    args = parser.parse_args()
    resources()
    root = Path(__file__).resolve(strict=True).parent
    inputs = Path(args.input_root)
    OUT = Path(args.output_root)
    need(inputs.is_absolute() and str(inputs.resolve(strict=True)) == str(inputs),
         "CANONICAL_INPUT_ROOT")
    need(OUT.is_absolute() and not OUT.exists() and
         str(OUT.parent.resolve(strict=True)) == str(OUT.parent), "FRESH_OUTPUT_ROOT")
    OUT.mkdir(mode=0o700)
    directory_fsync()
    try:
        source_before = bound_sources(root)
        input_before, raw_inputs = bound_inputs(inputs)
        runtime_before = runtime()
        before = {"schema":"hepta.train30.post-release-sparse.before.v1",
                  "execution_id":KEY,"mode":args.mode,"source":source_before,
                  "inputs":input_before,"runtime":runtime_before}
        save("BEFORE.json", before)
        admission_raw, metadata_raw = None, None
        if args.mode == "run":
            need(args.admission is not None and args.metadata_result is not None,
                 "ROOT_ADMISSION_AND_METADATA_REQUIRED")
            admission_raw = read_regular(Path(args.admission), 65536)
            admission = json_value(admission_raw)
            need(admission.get("schema") == "hepta.train30.post-release-sparse.admission.v1"
                 and admission.get("execution_id") == KEY and
                 admission.get("scientific_execution_admitted") is True and
                 admission.get("source_freeze_sha256") == source_before["freeze_sha256"],
                 "ROOT_EXACT_ADMISSION")
            metadata_raw = read_regular(Path(args.metadata_result), 131072)
            need(admission.get("metadata_result") ==
                 {"bytes":len(metadata_raw),"sha256":sha(metadata_raw)}, "ROOT_METADATA_BYTES")
            metadata = json_value(metadata_raw)
            need(metadata.get("schema") == "hepta.train30.post-release-sparse.metadata.v1"
                 and metadata.get("execution_id") == KEY and metadata.get("pass") is True
                 and metadata.get("source") == source_before
                 and metadata.get("inputs") == input_before
                 and metadata.get("runtime") == runtime_before, "FRESH_BOUND_METADATA")
            save("ROOT_BINDING.json", {"admission_bytes":len(admission_raw),
                 "admission_sha256":sha(admission_raw),"metadata_bytes":len(metadata_raw),
                 "metadata_sha256":sha(metadata_raw),"source_freeze_sha256":
                  source_before["freeze_sha256"]})
            JOURNAL_FD = os.open(OUT/"RECORDS.private.jsonl",
                os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
            directory_fsync()
            emit("INTENT", {"new_LP_calls":0,"primal_KKT_rechecks":0,
                 "new_models_scores_gradients_candidates":0,"fixed_truth_indices":[108,109],
                 "source_freeze_sha256":source_before["freeze_sha256"]})
            due()
            spec = importlib.util.spec_from_file_location(
                "frozen_sparse_identity", root/"source/sparse_identity.py")
            need(spec is not None and spec.loader is not None, "FROZEN_MODULE_SPEC")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            documents = {name:json_value(raw) for name,raw in raw_inputs.items()}
            result = module.verify(documents, emit, due)
            result["execution_id"] = KEY
            result["input_identities"] = input_before
            result["source_freeze_sha256"] = source_before["freeze_sha256"]
            result["owner_counts"] = {"complete_private_JSON_parses":3,
                 "private_JSON_bytes":sum(len(x) for x in raw_inputs.values()),
                 "target_module_imports":1,"target_verify_calls":1,
                 "journal_returned_events_before_final_control":EVENTS}
        else:
            need(args.admission is None and args.metadata_result is None,
                 "METADATA_NO_RUN_ARGUMENTS")
            result = {"schema":"hepta.train30.post-release-sparse.metadata.v1",
                      "execution_id":KEY,"pass":True,"source":source_before,
                      "inputs":input_before,"runtime":runtime_before,
                      "target_module_imports":0,"target_verify_calls":0,
                      "private_JSON_parses":0,"rational_constructions":0}
        due()
        source_after = bound_sources(root)
        input_after, unused = bound_inputs(inputs)
        del unused
        runtime_after = runtime()
        after = {"source":source_after,"inputs":input_after,"runtime":runtime_after}
        save("AFTER.json", after)
        diff = {"source_same":source_after == source_before,
                "inputs_same":input_after == input_before,
                "runtime_same":runtime_after == runtime_before}
        if args.mode == "run":
            diff["admission_same"] = read_regular(Path(args.admission),65536) == admission_raw
            diff["metadata_same"] = read_regular(Path(args.metadata_result),131072) == metadata_raw
        save("POSTCHECK.json", diff)
        need(all(diff.values()), "POSTCHECK_IDENTITY")
        due()
        result_id = save("RESULT.private.json" if args.mode == "run" else "METADATA.json", result)
        save("TERMINAL.json", {"schema":"hepta.train30.post-release-sparse.terminal.v1",
             "execution_id":KEY,"mode":args.mode,"intended_exit":0,"result":result_id,
             "phase":"PRE_FINALIZATION_SNAPSHOT","elapsed_before_finalization":time.monotonic()-START,
             "root_actual_exit_and_outer_gate_still_required":True,"no_subprocesses":True,
             "returned_journal_events":EVENTS})
        save("EVIDENCE_MANIFEST.json", inventory())
        inventory()
        directory_fsync()
        due()
        sys.stdout.write(json.dumps({"execution_id":KEY,"mode":args.mode,
            "result":result_id,"final_local_gate":True},sort_keys=True)+"\n")
        sys.stdout.flush()
        due()
        return 0
    except Exception as error:
        try:
            if not PREFIX_POISONED:
                save("FAILURE.json", {"schema":"hepta.train30.post-release-sparse.failure.v1",
                    "execution_id":KEY,"mode":args.mode,"error_type":type(error).__name__,
                    "message":str(error)[:512],"returned_journal_events":EVENTS,
                    "claimed_complete":False,"new_LP_calls":0})
                save("FAILED_PREFIX_MANIFEST.json", inventory())
                directory_fsync()
        except Exception:
            pass
        sys.stderr.write(json.dumps({"execution_id":KEY,"mode":args.mode,
            "failure_type":type(error).__name__,"returned_journal_events":EVENTS})+"\n")
        sys.stderr.flush()
        return 1
    finally:
        if JOURNAL_FD is not None:
            os.close(JOURNAL_FD)

if __name__ == "__main__":
    raise SystemExit(main())
