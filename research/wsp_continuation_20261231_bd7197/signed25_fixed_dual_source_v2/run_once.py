"""Single-process bounded metadata/science owner; Root owns actual dispatch."""
import decimal
import fractions
import hashlib
import json
import os
import pathlib
import re
import resource
import signal
import stat
import sys
import time
import types

KEY = "wsp-bd719729-signed25-fixed-dual-reconstruction-v2"
ROOT = pathlib.Path(__file__).resolve().parent
START = time.monotonic()
MIB = 1048576
INPUTS = {
    "problem": (1599149, "cb072d6f7d3ec8b71f45de639617ffae09ee8ff56b0acabcdaa95972e9a66532"),
    "previous": (37806, "b3fde34b9497d2d3861f61064e2f1ad6b284e8059aae581d8b96c65db4b40265"),
    "metadata": (6367, "eacff79e6caa661a604a0447b5d92c0498b6c2dc59f3afbe5983ae2cb26b1a1d"),
}
OUT = None
JOURNAL = None
JOURNAL_BYTES = 0
JOURNAL_ROWS = 0
RESERVED = 0


def need(ok, code):
    if not ok:
        raise ValueError(code)


def abort(signum, _frame):
    os._exit({signal.SIGALRM: 124, signal.SIGXCPU: 152,
              signal.SIGTERM: 143}.get(signum, 125))


def cpu():
    r = resource.getrusage(resource.RUSAGE_SELF)
    return r.ru_utime + r.ru_stime


def guard():
    need(time.monotonic() - START < 25, "OWNER_ALARM_WINDOW")
    need(cpu() <= 5, "OWNER_CPU_SUCCESS_LIMIT")


def ident(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def wire(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode()


def dirsync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def read(path, cap=2*MIB, runtime=False):
    guard()
    path = pathlib.Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path,
         "CANONICAL_REGULAR_PATH")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        first = os.fstat(fd)
        need(stat.S_ISREG(first.st_mode) and 0 <= first.st_size <= cap
             and (first.st_nlink >= 1 if runtime else first.st_nlink == 1),
             "REGULAR_BOUNDED_FILE")
        data, total = [], 0
        while True:
            guard()
            b = os.read(fd, min(131072, cap + 1 - total))
            if not b:
                break
            total += len(b)
            need(total <= cap, "READ_CAP")
            data.append(b)
        stamp = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink,
                           s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(stamp(first) == stamp(os.fstat(fd)) == stamp(path.lstat())
             and total == first.st_size, "STABLE_FD_NAME")
        return b"".join(data)
    finally:
        os.close(fd)


def allwrite(fd, raw):
    offset = 0
    while offset < len(raw):
        guard()
        n = os.write(fd, raw[offset:])
        need(n > 0, "COMPLETE_WRITE")
        offset += n


def put(name, raw):
    global RESERVED
    need(OUT is not None and type(raw) is bytes and len(raw) <= 2*MIB,
         "OUTPUT_FILE_CAP")
    need("/" not in name and name not in ("", ".", ".."), "OUTPUT_BASENAME")
    need(RESERVED + len(raw) <= 4*MIB, "RESERVED_TOTAL_CAP")
    RESERVED += len(raw)
    path = OUT / name
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        allwrite(fd, raw)
        os.fsync(fd)
    finally:
        os.close(fd)
    need(read(path) == raw, "OUTPUT_READBACK")
    dirsync(OUT)
    return ident(raw)


def emit(kind, value):
    global JOURNAL_BYTES, JOURNAL_ROWS, RESERVED
    raw = wire({"ordinal": JOURNAL_ROWS, "kind": kind, "value": value})
    need(JOURNAL is not None and JOURNAL_ROWS < 64
         and JOURNAL_BYTES + len(raw) <= 2*MIB
         and RESERVED + len(raw) <= 4*MIB, "JOURNAL_BOUND")
    RESERVED += len(raw)
    allwrite(JOURNAL, raw)
    os.fsync(JOURNAL)
    JOURNAL_BYTES += len(raw)
    JOURNAL_ROWS += 1


def source_snapshot(freeze, strict):
    rows, consumed = {}, {}
    for item in freeze["files"]:
        name = item["path"]
        need(type(name) is str and pathlib.PurePosixPath(name).parts
             and not name.startswith("/") and ".." not in pathlib.PurePosixPath(name).parts,
             "FROZEN_RELATIVE_PATH")
        raw = read(ROOT / name, MIB)
        desc = ident(raw)
        if strict:
            need(desc == {"bytes": item["bytes"], "sha256": item["sha256"]},
                 "SOURCE_IDENTITY")
        need(name not in rows, "DUPLICATE_SOURCE")
        rows[name] = desc
        consumed[name] = raw
    need(len(rows) <= 24, "SOURCE_COUNT_BOUND")
    return rows, consumed


def inputs_snapshot(config, strict):
    rows, consumed = {}, {}
    need(type(config["inputs"]) is dict and set(config["inputs"]) == set(INPUTS),
         "EXACT_INPUT_ROLES")
    for name, (size, digest) in INPUTS.items():
        item = config["inputs"][name]
        need(item["bytes"] == size and item["sha256"] == digest, "INPUT_DESCRIPTOR")
        raw = read(pathlib.Path(item["path"]), 2*MIB)
        desc = ident(raw)
        if strict:
            need(desc == {"bytes": size, "sha256": digest}, "INPUT_BYTES")
        rows[name] = {"path": item["path"], **desc}
        consumed[name] = raw
    return rows, consumed


def runtime():
    files = {}
    exe = pathlib.Path(sys.executable).resolve(strict=True)
    files[str(exe)] = ident(read(exe, 32*MIB, runtime=True))
    for name, module in sorted(sys.modules.items()):
        if name == "__main__" or module is None:
            continue
        path = getattr(module, "__file__", None)
        if path is None:
            continue
        path = pathlib.Path(path).resolve(strict=True)
        if str(path) not in files:
            files[str(path)] = ident(read(path, 32*MIB, runtime=True))
            need(len(files) <= 256
                 and sum(x["bytes"] for x in files.values()) <= 96*MIB,
                 "RUNTIME_HASH_SCOPE_BOUND")
    return {"python": sys.version, "requested_executable": sys.executable,
            "canonical_executable": str(exe), "files": files,
            "__main___bound_separately_by_source_freeze": True,
            "complete_runtime_image_claimed": False}


def inventory():
    rows, total = [], 0
    for path in sorted(OUT.iterdir()):
        need(not path.is_symlink() and path.is_file(), "OUTPUT_FLAT_REGULAR")
        desc = ident(read(path, 2*MIB))
        rows.append({"path": path.name, **desc})
        total += desc["bytes"]
        need(len(rows) <= 16 and total <= 4*MIB, "FINAL_COMPLETE_OUTPUT_BOUND")
    return {"files": rows, "bytes": total, "file_count": len(rows)}


def main():
    global OUT, JOURNAL
    os.umask(0o077)
    for signum in (signal.SIGALRM, signal.SIGXCPU, signal.SIGTERM):
        signal.signal(signum, abort)
    signal.pthread_sigmask(signal.SIG_UNBLOCK,
                           {signal.SIGALRM, signal.SIGXCPU, signal.SIGTERM})
    signal.setitimer(signal.ITIMER_REAL, max(.001, 25-(time.monotonic()-START)))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
    resource.setrlimit(resource.RLIMIT_AS, (256*MIB, 256*MIB))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2*MIB, 2*MIB))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    affinity = os.sched_getaffinity(0)
    need(bool(affinity), "ONE_CPU")
    os.sched_setaffinity(0, {min(affinity)})
    phase = "CONTROL_BINDING"
    owned = False
    try:
        need(len(sys.argv) in (4, 5), "ARGUMENT_COUNT")
        mode, config_path, freeze_sha = sys.argv[1:4]
        need(mode in ("metadata", "science") and len(freeze_sha) == 64,
             "MODE_AND_SOURCE_FREEZE")
        freeze_raw = read(ROOT / "SOURCE_FREEZE.json", MIB)
        need(ident(freeze_raw)["sha256"] == freeze_sha, "ROOT_REVIEWED_FREEZE")
        freeze = json.loads(freeze_raw)
        need(freeze["schema"] == "hepta.train30.fixed-dual.source-freeze.v2"
             and freeze["execution_id"] == KEY
             and freeze["scientific_execution_admitted"] is False,
             "FROZEN_SOURCE_SCOPE")
        before_sources, consumed_sources = source_snapshot(freeze, True)
        need("run_once.py" in consumed_sources
             and "source/fixed_dual_weak_bound.py" in consumed_sources,
             "OWNER_AND_CORE_BOUND")
        need(read(pathlib.Path(__file__).resolve()) == consumed_sources["run_once.py"],
             "ACTUAL_ENTRY_BYTES")
        config_raw = read(pathlib.Path(config_path), MIB)
        need(config_raw == consumed_sources["ROOT_RUN_CONFIG.template.json"],
             "EXACT_FIXED_CONFIG")
        config = json.loads(config_raw)
        need(config["schema"] == "hepta.train30.fixed-dual.run-config.v2"
             and config["execution_id"] == KEY and sys.version.startswith("3.12.3 "),
             "CONFIG_AND_PYTHON_VERSION")
        before_inputs, consumed_inputs = inputs_snapshot(config, True)
        before_runtime = runtime()
        need(before_runtime["files"][before_runtime["canonical_executable"]]
             == config["python_binary"], "PINNED_PYTHON_BINARY")
        if mode == "science":
            need(len(sys.argv) == 5, "SCIENCE_ADMISSION_REQUIRED")
            admission_raw = read(pathlib.Path(sys.argv[4]), MIB)
            admission = json.loads(admission_raw)
            metadata_raw = read(ROOT / "metadata_once" / "RESULT.json", 2*MIB)
            metadata = json.loads(metadata_raw)
            need(admission["schema"] == "hepta.train30.fixed-dual.admission.v2"
                 and admission["execution_id"] == KEY
                 and admission["scientific_execution_admitted"] is True
                 and admission["source_review_pass"] is True
                 and admission["source_freeze_sha256"] == freeze_sha
                 and admission["config_sha256"] == ident(config_raw)["sha256"]
                 and admission["metadata_result_sha256"] == ident(metadata_raw)["sha256"]
                 and admission["metadata_external_exit0_confirmed"] is True
                 and admission["prior_lower_feasibility_verified"] is True,
                 "ROOT_ACTUAL_ADMISSION")
            need(metadata["source_identities"] == before_sources
                 and metadata["input_identities"] == before_inputs
                 and metadata["runtime"] == before_runtime
                 and metadata["metadata_only"] is True
                 and metadata["source_input_runtime_after_equal"] is True,
                 "ACTUAL_METADATA_MATCH")
        else:
            need(len(sys.argv) == 4, "METADATA_ARGUMENT_COUNT")
        OUT = ROOT / ("metadata_once" if mode == "metadata" else "actual_once")
        OUT.mkdir(mode=0o700, exist_ok=False)
        owned = True
        dirsync(ROOT)
        put("INTENT.json", wire({"execution_id": KEY, "mode": mode,
                               "source_freeze_sha256": freeze_sha,
                               "config": ident(config_raw),
                               "new_LP_calls": 0, "automatic_retry": False}))
        put("RUNTIME_BEFORE.json", wire(before_runtime))
        put("SOURCE_INPUT_BEFORE.json", wire({"sources": before_sources,
                                             "inputs": before_inputs}))
        JOURNAL = os.open(OUT / "JOURNAL.private.jsonl",
                          os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        dirsync(OUT)
        result = None
        phase = "METADATA_ONLY" if mode == "metadata" else "FIXED_DUAL_RECONSTRUCTION"
        if mode == "science":
            module = types.ModuleType("fixed_dual_weak_bound_frozen_v2")
            module.__file__ = str(ROOT / "source/fixed_dual_weak_bound.py")
            exec(compile(consumed_sources["source/fixed_dual_weak_bound.py"],
                         module.__file__, "exec"), module.__dict__)
            result = module.run_fixed(consumed_inputs, deadline=START+20,
                                      guard=guard, emit=emit)
            put("RESULT.private.json", wire(result))
        phase = "POSTCHECK"
        after_sources, _ = source_snapshot(freeze, False)
        after_inputs, _ = inputs_snapshot(config, False)
        after_runtime = runtime()
        diff = {"sources_equal": before_sources == after_sources,
                "inputs_equal": before_inputs == after_inputs,
                "runtime_equal": before_runtime == after_runtime,
                "entry_equal": read(pathlib.Path(__file__).resolve())
                               == consumed_sources["run_once.py"],
                "freeze_equal": read(ROOT / "SOURCE_FREEZE.json", MIB) == freeze_raw,
                "config_equal": read(pathlib.Path(config_path), MIB) == config_raw}
        put("RUNTIME_AFTER.json", wire(after_runtime))
        put("SOURCE_INPUT_AFTER.json", wire({"sources": after_sources,
                                            "inputs": after_inputs, "diff": diff}))
        need(all(diff.values()), "POSTCHECK_IDENTITY_CHANGED")
        if mode == "metadata":
            result = {"schema": "hepta.train30.fixed-dual.metadata-result.v2",
                      "execution_id": KEY, "metadata_only": True,
                      "source_identities": before_sources,
                      "input_identities": before_inputs, "runtime": before_runtime,
                      "source_input_runtime_after_equal": True,
                      "target_imports": 0, "target_calls": 0}
            put("RESULT.json", wire(result))
        os.fsync(JOURNAL)
        os.close(JOURNAL)
        JOURNAL = None
        put("TERMINAL.json", wire({"execution_id": KEY, "mode": mode,
                                  "internal_success_before_finalization": True,
                                  "CPU_before_finalization": cpu(),
                                  "elapsed_before_finalization": time.monotonic()-START,
                                  "journal_rows_completed": JOURNAL_ROWS,
                                  "reserved_output_bytes_before_terminal": RESERVED,
                                  "authoritative_exit_requires_external_receipt": True}))
        put("EVIDENCE_MANIFEST.json", wire(inventory()))
        inventory()
        dirsync(OUT)
        dirsync(ROOT)
        guard()
        print(json.dumps({"execution_id": KEY, "mode": mode,
                          "final_gate_passed": True, "CPU_after_final_fsync": cpu(),
                          "elapsed_after_final_fsync": time.monotonic()-START,
                          "journal_rows_completed": JOURNAL_ROWS,
                          "new_LP_calls": 0}, sort_keys=True), flush=True)
        guard()
        return 0
    except Exception as exc:
        if owned:
            try:
                put("FAILURE.json", wire({"execution_id": KEY, "phase": phase,
                                          "error_type": type(exc).__name__,
                                          "message": str(exc)[:512],
                                          "journal_rows_completed": JOURNAL_ROWS,
                                          "reserved_bytes": RESERVED,
                                          "original_incomplete_LP_unchanged": True,
                                          "automatic_retry": False}))
                dirsync(OUT)
            except Exception:
                pass
        print(json.dumps({"execution_id": KEY, "status": "failed", "phase": phase,
                          "error_type": type(exc).__name__, "message": str(exc)[:512],
                          "new_LP_calls": 0}, sort_keys=True), file=sys.stderr, flush=True)
        return 1
    finally:
        if JOURNAL is not None:
            os.close(JOURNAL)
            JOURNAL = None


if __name__ == "__main__":
    raise SystemExit(main())
