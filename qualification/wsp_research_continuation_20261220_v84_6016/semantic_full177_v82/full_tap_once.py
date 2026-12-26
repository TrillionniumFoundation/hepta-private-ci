"""One fixed full177 tap diagnostic. No policy/model/LP/rank/coefficient search."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent
REFERENCE_ROOT = ROOT.parent/"neuron_semantic_sidecar_reference_v81"/"source"
KEY = "wsp601614-full177-semantic-taps-20261220-v82"
PROGRAM_SHA = "9504b90af0e78a8972dc3d5948e1ade93d733e38467fa2e1d40e3f9248559e29"
RESOURCES = {"cooperative_cpu_seconds": 20, "cpu_soft_seconds": 22,
             "cpu_hard_seconds": 23, "address_space_bytes": 256 << 20,
             "file_size_bytes": 4 << 20, "alarm_seconds": 30,
             "outer_timeout_seconds": 35, "outer_kill_after_seconds": 2}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "bounded entry file")
        parts, remaining = [], before.st_size
        while remaining:
            raw = os.read(fd, min(65536, remaining))
            need(bool(raw), "complete entry read")
            parts.append(raw); remaining -= len(raw)
        need(not os.read(fd, 1), "entry file did not grow")
        after = os.fstat(fd)
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns) ==
             (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "stable entry file")
        return b"".join(parts)
    finally:
        os.close(fd)


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def check(item, cap):
    raw = read(item["path"], cap)
    need(pin(raw) == {k: item[k] for k in ("bytes", "sha256")}, "entry source/control pin")
    return raw


def source_paths():
    return {str(REFERENCE_ROOT/name) for name in ("artifact_binding.py", "exact_words.py",
            "full_tap_binder.py", "semantic_policy.py", "semantic_taps.py")} | {
            str(ROOT/name) for name in ("full_tap_once.py", "output_sink.py",
            "runtime_inventory.py", "freeze_source.py")}


def preload():
    """Definition imports only; preparation and execution use this same closure."""
    cache = ROOT/"absent_bytecode_cache_v82"
    need(not cache.exists() and sys.dont_write_bytecode, "source-only private cache identity")
    sys.pycache_prefix = str(cache)
    for path in (str(ROOT), str(REFERENCE_ROOT)):
        if path not in sys.path:
            sys.path.insert(0, path)
    # ZIP default filenames use this codec even when all names are ASCII.
    importlib.import_module("encodings.cp437")
    importlib.import_module("codecs").lookup("cp437")
    output = importlib.import_module("output_sink")
    runtime = importlib.import_module("runtime_inventory")
    policy = importlib.import_module("semantic_policy")
    binder = importlib.import_module("full_tap_binder")
    need("numpy" not in sys.modules, "no model backend imported")
    return output, runtime, policy, binder


def process_identity():
    fd = os.open("/proc/self/stat", os.O_RDONLY)
    try:
        raw = os.read(fd, 8192)
        need(len(raw) < 8192 and not os.read(fd, 1), "bounded process identity")
    finally:
        os.close(fd)
    return {"pid": os.getpid(), "proc_start_ticks": raw.decode().rsplit(")", 1)[1].split()[19]}


def audit(read_paths, write_paths):
    reads, writes = frozenset(read_paths), frozenset(write_paths)
    blocked = {"import", "compile", "exec", "os.fork", "os.forkpty", "os.exec",
               "os.posix_spawn", "os.system", "os.remove", "os.rmdir", "os.rename",
               "os.link", "os.symlink", "os.chmod", "os.chown", "os.truncate",
               "os.chdir", "os.mkdir", "os.listdir", "os.scandir", "os.putenv", "os.unsetenv",
               "os.kill", "os.killpg", "resource.setrlimit", "sys.settrace", "sys.setprofile",
               "sys.addaudithook"}
    def hook(event, args):
        if event == "open":
            path, mode, flags = args
            need(type(path) is str and os.path.isabs(path), "only exact absolute file paths")
            path = os.path.normpath(path)
            writing = flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
            need(path in (writes if writing else reads), "closed full-table file access")
        elif event in blocked or event.startswith(("socket.", "subprocess.", "ctypes.")):
            raise PermissionError("full-table audit denied " + event)
    sys.addaudithook(hook)


def boundary(signum, frame):
    raise TimeoutError("fixed full-table process resource boundary")


def main(request_path):
    started_cpu, started_wall = time.process_time_ns(), time.monotonic_ns()
    request_path = str(Path(request_path).resolve(strict=True))
    raw = read(request_path, 1 << 17); request = json.loads(raw)
    need(request_path == str(ROOT/"REQUEST_FROZEN.json") and request["key"] == KEY
         and request["scope"] == "fixed177_original_public_taps_and_group_constancy_only"
         and request["resources"] == RESOURCES
         and request["reference_program_sha256"] == PROGRAM_SHA,
         "one fixed full-table request")
    need(len(request["source_files"]) == 9 and
         {item["path"] for item in request["source_files"]} == source_paths(), "complete frozen source set")
    need(str(Path(sys.executable).resolve(strict=True)) == request["interpreter"]["path"]
         and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
         "actual isolated no-site no-bytecode interpreter")
    resource.setrlimit(resource.RLIMIT_CPU, (22, 23))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
    signal.signal(signal.SIGXCPU, boundary); signal.signal(signal.SIGALRM, boundary); signal.alarm(30)
    out = Path(request["output_directory"])
    need(out == ROOT/"actual" and not out.exists(), "one create-only full-table output")
    out.mkdir(mode=0o700)
    # Source reads precede importing any of this execution package or binder.
    for item in request["source_files"]:
        check(item, 1 << 16)
    output, runtime, policy, binder = preload()
    sink, identity = output.Sink(out), process_identity()
    sink.control("INTENT.json", {"key": KEY, "request": pin(raw), "identity": identity,
        "resources": RESOURCES, "no_retry": True, "model_calls_authorized": 0,
        "coefficient_selection_authorized": 0, "input_spec": request["input_spec"]})
    journal, events, journal_bytes = None, 0, 0
    last_checkpoint, summary, error = None, None, None
    program_receipt, runtime_start, runtime_end = None, None, None
    def checkpoint(phase, ordinal):
        nonlocal last_checkpoint, events, journal_bytes
        cpu_ns = time.process_time_ns()-started_cpu
        last_checkpoint = {"phase": phase, "ordinal": ordinal, "cpu_ns": cpu_ns}
        need(cpu_ns <= 20_000_000_000, "fixed cooperative CPU boundary")
        record = phase == "world" or (phase == "original_input_bytes" and ordinal % 64 == 0)
        record = record or (phase not in ("world", "original_input_bytes") and ordinal % 4096 == 0)
        if journal is not None and record:
            data = output.encoded({"event": events+1, **last_checkpoint})
            need(events < 512 and len(data) <= 4096 and journal_bytes+len(data) <= 2 << 20,
                 "finite progress journal")
            offset = 0
            while offset < len(data):
                n = os.write(journal, data[offset:]); need(n > 0, "complete progress write"); offset += n
            events += 1; journal_bytes += len(data)
            if phase == "world":
                os.fsync(journal)
    try:
        check(request["interpreter"], 32 << 20)
        profile = json.loads(check(request["runtime_profile"], 1 << 20))
        spec = json.loads(check(request["input_spec"], 1 << 16))
        need(spec["expected"] == binder.EXPECTED and spec["execution_performed"] is False,
             "unchanged original full input contract")
        check(request["protocol"], 1 << 16)
        qualification = json.loads(check(request["qualification_result"], 1 << 16))
        check(request["qualification_cases"], 1 << 16)
        check(request["qualification_root_review"], 1 << 16)
        need(qualification["qualification_completed"] is True
             and qualification["cases_recorded"] == qualification["result"]["passed"] == 32
             and qualification["result"]["failed"] == 0
             and qualification["result"]["actual_parent_forward_calls"] == 0
             and qualification["result"]["full_binder_or_tap_table_calls"] == 0,
             "actual completed finite reference qualification")
        program_receipt = policy.verify_loaded_program(PROGRAM_SHA)
        runtime_start = runtime.verify(profile, (ROOT, REFERENCE_ROOT))
        sink.control("RUNTIME_START.json", {"runtime": runtime_start,
                                            "reference_program": program_receipt, "identity": identity})
        read_paths = {request_path, "/proc/self/maps", "/proc/self/stat"}
        read_paths |= {item["path"] for item in request["source_files"]}
        read_paths |= {item["path"] for item in spec["inputs"].values()}
        read_paths |= {item["path"] for item in profile["files"]}
        read_paths |= {request[name]["path"] for name in ("input_spec", "runtime_profile", "protocol",
                       "qualification_result", "qualification_cases", "qualification_root_review", "interpreter")}
        write_paths = {str(out/name) for name in output.DATA_NAMES+output.CONTROL_NAMES}
        # Complete readbacks are explicitly in the closed read set.
        read_paths |= write_paths
        audit(read_paths, write_paths)
        journal = os.open(out/"EVENTS.jsonl", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        checkpoint("before_binder", 0)
        summary = binder.run_full_taps(spec, sink.emit, checkpoint)
        need(len(sink.entries) == 178 and "numpy" not in sys.modules, "complete isolated table without model")
        for item in request["source_files"]:
            check(item, 1 << 16)
        runtime_end = runtime.verify(profile, (ROOT, REFERENCE_ROOT))
        need(process_identity() == identity, "same actual owned process at completion")
        checkpoint("after_runtime_recheck", 0)
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)[:1024],
                 "traceback": traceback.format_exc(limit=12)[-16384:]}
    finally:
        if journal is not None:
            os.fsync(journal); os.close(journal)
    index = sink.index(); index_pin = sink.control("INDEX.json", index)
    result = {"key": KEY, "request": pin(raw), "identity": identity,
              "completed": error is None and index["complete"], "error": error,
              "summary": summary, "index": index_pin, "last_checkpoint": last_checkpoint,
              "events_recorded": events, "program_receipt": program_receipt,
              "runtime_start_verified": runtime_start is not None,
              "runtime_end_verified": runtime_end is not None,
              "cpu_seconds": (time.process_time_ns()-started_cpu)/1e9,
              "wall_seconds": (time.monotonic_ns()-started_wall)/1e9,
              "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              "original_world_forward_calls": 0, "coefficient_candidates_created": 0,
              "LP_or_rank_or_training_calls": 0, "native_owner_verified": False,
              "original_global_budget_evaluated": False, "model_quality_or_NDU_qualified": False}
    result_pin = sink.control("RESULT.json", result)
    exit_code = int(not result["completed"])
    sink.control("TERMINAL.json", {"exit_code": exit_code, "request": pin(raw), "identity": identity,
                 "result": result_pin, "index": index_pin, "single_full_table_call": True})
    print(json.dumps({"completed": result["completed"], "complete_files": len(sink.entries),
                      "result": result_pin, "error_type": None if error is None else error["type"]}), flush=True)
    return exit_code


if __name__ == "__main__":
    need(len(sys.argv) == 2, "one frozen request argument")
    raise SystemExit(main(sys.argv[1]))
