"""One local finite qualification entry. No model constructor or full-table call."""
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

def need(ok, text):
    if not ok:
        raise ValueError(text)

def read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and 0 <= st.st_size <= cap, "ordinary bounded qualification input")
        parts, remaining = [], st.st_size
        while remaining:
            part = os.read(fd, min(remaining, 65536))
            need(bool(part), "complete qualification read")
            parts.append(part); remaining -= len(part)
        need(not os.read(fd, 1), "qualification input did not grow")
        end = os.fstat(fd)
        need((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns) ==
             (end.st_dev, end.st_ino, end.st_size, end.st_mtime_ns), "stable qualification input")
        return b"".join(parts)
    finally:
        os.close(fd)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def check_file(item, cap):
    raw = read(item["path"], cap)
    need(pin(raw) == {k: item[k] for k in ("bytes", "sha256")}, "frozen source/input mismatch")
    return raw

def write(path, value):
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)+"\n").encode()
    need(len(data) <= 1 << 20, "bounded qualification output")
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        offset = 0
        while offset < len(data):
            n = os.write(fd, data[offset:]); need(n > 0, "complete qualification write"); offset += n
        os.fsync(fd)
    finally:
        os.close(fd)
    return pin(data)

def limit_signal(signum, frame):
    raise TimeoutError("fixed qualification resource boundary")

def main(request_path):
    cpu, wall = time.process_time_ns(), time.monotonic_ns()
    raw = read(request_path, 1 << 16)
    request = json.loads(raw)
    need(request["key"] == "wsp601614-semantic-sidecar-finite-qualification-20261220-v81"
         and request["scope"] == "finite_synthetic_components_and_original_source_AST_only",
         "fixed qualification identity")
    root = Path(__file__).resolve().parent
    out = Path(request["output_directory"])
    need(out == root/"qualification_actual" and not out.exists(), "one create-only qualification")
    out.mkdir(mode=0o700)
    resource.setrlimit(resource.RLIMIT_CPU, (4, 5))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2 << 20, 2 << 20))
    signal.signal(signal.SIGXCPU, limit_signal); signal.signal(signal.SIGALRM, limit_signal); signal.alarm(8)
    identity = {"pid": os.getpid(), "proc_start_ticks": Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()[19]}
    write(out/"INTENT.json", {"request": pin(raw), "identity": identity,
        "actual_parent_forward_calls_authorized": 0, "full_tap_table_calls_authorized": 0,
        "source_key": request["key"], "resources": {"cpu_soft": 4, "cpu_hard": 5,
        "address_space": 256 << 20, "alarm": 8}, "no_retry": True})
    journal = os.open(out/"CASES.jsonl", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    count, result, error = 0, None, None
    def record_case(value):
        nonlocal count
        count += 1; need(count <= 32, "fixed case count cap")
        data = (json.dumps({"case": count, **value}, sort_keys=True)+"\n").encode()
        need(len(data) <= 4096, "bounded case record")
        offset = 0
        while offset < len(data):
            n = os.write(journal, data[offset:]); need(n > 0, "complete case record"); offset += n
        os.fsync(journal)
    try:
        check_file(request["interpreter"], 32 << 20)
        need(str(Path(sys.executable).resolve()) == request["interpreter"]["path"], "actual interpreter")
        for item in request["source_files"]:
            check_file(item, 1 << 16)
        for item in request["parent_input_files"]:
            check_file(item, 1 << 20)
        expected = {str(root/"source"/n) for n in ("exact_words.py", "semantic_taps.py", "artifact_binding.py", "semantic_policy.py", "full_tap_binder.py")}
        expected |= {str(root/"qualification_cases.py"), str(root/"qualify_once.py")}
        need({x["path"] for x in request["source_files"]} == expected
             and len(request["source_files"]) == len(expected), "complete actual source list")
        need("numpy" not in sys.modules, "no imported model backend")
        sys.dont_write_bytecode = True
        sys.path[:0] = [str(root/"source"), str(root)]
        cases = importlib.import_module("qualification_cases")
        result = cases.run(request["parent_spec"], request["reference_program_sha256"], record_case)
        need(count == result["passed"] == 32 and result["failed"] == 0
             and not result["numpy_imported"] and not result["actual_parent_constructed"],
             "complete finite qualification without original model")
        for item in request["source_files"]+request["parent_input_files"]:
            check_file(item, 1 << 20)
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
    finally:
        os.fsync(journal); os.close(journal)
    complete = {"key": request["key"], "request": pin(raw), "identity": identity,
        "qualification_completed": error is None, "cases_recorded": count,
        "result": result, "error": error, "model_quality_or_NDU_qualified": False,
        "native_owner_verified": False, "original_global_budget_evaluated": False,
        "cpu_seconds": (time.process_time_ns()-cpu)/1e9,
        "wall_seconds": (time.monotonic_ns()-wall)/1e9,
        "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    result_pin = write(out/"RESULT.json", complete)
    write(out/"TERMINAL.json", {"exit_code": int(error is not None), "result": result_pin,
          "request": pin(raw), "identity": identity, "qualification_only": True})
    print(json.dumps({"completed": error is None, "cases": count, "result": result_pin,
          "error_type": None if error is None else error["type"]}), flush=True)
    return int(error is not None)

if __name__ == "__main__":
    need(len(sys.argv) == 2, "one frozen request argument")
    raise SystemExit(main(sys.argv[1]))
