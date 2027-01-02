"""Normal public Colab90 envelope: one fixed ALTER component and raw-prefix custody."""
import os, sys, time, signal, resource, threading
START = time.monotonic()
if threading.active_count() != 1 or len(os.listdir("/proc/self/task")) != 1:
    raise RuntimeError("FRESH_SINGLE_THREAD_WRAPPER_REQUIRED")
def stop(_signum, _frame):
    os._exit(124)
signal.signal(signal.SIGALRM, stop)
signal.signal(signal.SIGXCPU, stop)
signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
resource.setrlimit(resource.RLIMIT_CPU, (60, 61))
resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
signal.setitimer(signal.ITIMER_REAL, 85)
sys.dont_write_bytecode = True

import base64, hashlib, json, stat, subprocess, zipfile, zlib
from pathlib import Path
RUN = "wsp-bd719729-alter-public-ridge-gd256-v1"
PAYLOAD = "__ALTER_PAYLOAD_B64__"
PAYLOAD_SHA = "__ALTER_PAYLOAD_SHA256__"
CASE = Path.cwd() / "ALTER_PUBLIC_CASE"
ARCHIVE = Path.cwd() / "ALTER_FULL_CUSTODY.zip"
SUMMARY = Path.cwd() / "ALTER_SUMMARY.json"


def need(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def wire(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def create(path, raw):
    need(type(raw) is bytes and len(raw) <= 4 << 20, "BOUNDED_FILE")
    with path.open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())


def stable(path, maximum):
    path = Path(path)
    need(not path.is_symlink() and path.is_file(), "REGULAR_OWNED_FILE")
    before = path.stat()
    need(stat.S_ISREG(before.st_mode) and before.st_size <= maximum, "BOUNDED_OWNED_FILE")
    raw = path.read_bytes()
    after = path.stat()
    need((before.st_size, before.st_mtime_ns, before.st_ctime_ns, before.st_ino) ==
         (after.st_size, after.st_mtime_ns, after.st_ctime_ns, after.st_ino) and len(raw) == before.st_size,
         "UNCHANGED_FULL_READ")
    return raw


def unpack():
    packed = base64.b64decode(PAYLOAD, validate=True)
    need(len(packed) <= 196608, "COMPRESSED_PAYLOAD_LIMIT")
    decoder = zlib.decompressobj()
    raw = decoder.decompress(packed, (1 << 20) + 1)
    need(len(raw) <= 1 << 20 and decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
         "COMPLETE_BOUNDED_PAYLOAD")
    need(hashlib.sha256(raw).hexdigest() == PAYLOAD_SHA, "PAYLOAD_IDENTITY")
    value = json.loads(raw)
    need(value["execution_id"] == RUN and len(value["files"]) == 11, "FIXED_TASK_PAYLOAD")
    paths = set()
    for row in value["files"]:
        path = Path(row["path"])
        need(not path.is_absolute() and ".." not in path.parts and str(path) == row["path"]
             and str(path) not in paths, "UNIQUE_SAFE_PAYLOAD_PATH")
        paths.add(str(path))
        data = row["text"].encode()
        need(digest(data) == {k: row[k] for k in ("bytes", "sha256")}, "FROZEN_PAYLOAD_FILE")
        target = CASE / path
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        create(target, data)
    return value


def main():
    need(not CASE.exists() and not ARCHIVE.exists() and not SUMMARY.exists(), "NEW_PUBLIC_TASK_NAMESPACE")
    CASE.mkdir(mode=0o700)
    payload = None
    child = {"attempted": False, "reaped": False, "exit_code": None, "automatic_retry": False}
    error = None
    proc = None
    logs = []
    try:
        payload = unpack()
        create(CASE / "WRAPPER_RUNTIME.json", wire({"execution_id": RUN, "python": sys.version,
               "executable": sys.executable, "cwd": str(Path.cwd()), "source_envelope_limit": 262144,
               "public_provider_wall_seconds": 90, "wrapper_deadline_seconds": 85,
               "child_wall_seconds": 40, "parent_AS_bytes": 1 << 30,
               "cloud_physical_memory_limit_claimed": False, "payload_sha256": PAYLOAD_SHA}))
        need(time.monotonic() - START < 8, "RESERVED_CHILD_WINDOW")
        env = dict(os.environ)
        for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
            env[name] = "1"
        for suffix in ("stdout", "stderr"):
            logs.append((CASE / ("worker." + suffix)).open("xb"))
        argv = [sys.executable, "-I", "-B", str(CASE / "worker.py")]
        create(CASE / "CHILD_INTENT.json", wire({"execution_id": RUN, "argv": argv,
               "one_child_planned": True, "automatic_retry": False, "source_payload": PAYLOAD_SHA}))
        child["attempted"] = True
        proc = subprocess.Popen(argv, cwd=CASE, env=env, stdin=subprocess.DEVNULL,
                                stdout=logs[0], stderr=logs[1], start_new_session=True)
        child["pid"] = proc.pid
        try:
            child["exit_code"] = proc.wait(timeout=44)
            child["reaped"] = True
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            child["exit_code"] = proc.wait(timeout=5)
            child["reaped"] = True
            raise TimeoutError("FIXED_CHILD_DEADLINE_NO_RETRY")
        need(child["exit_code"] == 0, "AUTHOR_OR_CONTROL_CHILD_FAILED")
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)[:2048]}
    finally:
        if proc is not None and proc.poll() is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
                child["exit_code"] = proc.wait(timeout=5)
                child["reaped"] = True
            except BaseException as cleanup_error:
                child["cleanup_error"] = {"type": type(cleanup_error).__name__, "message": str(cleanup_error)[:1024]}
        for stream in logs:
            stream.flush(); os.fsync(stream.fileno()); stream.close()
    create(CASE / "CHILD_EXTERNAL_TERMINAL.json", wire({"execution_id": RUN, "child": child,
           "error": error, "external_provider_terminal_separate": True, "elapsed_seconds": time.monotonic() - START}))
    source_postcheck = payload is not None and all(
        digest(stable(CASE / row["path"], 4 << 20)) == {k: row[k] for k in ("bytes", "sha256")}
        for row in payload["files"])
    paths = sorted(p for p in CASE.rglob("*") if p.is_file())
    need(len(paths) <= 64, "RAW_MEMBER_LIMIT")
    raw_members = []
    for p in paths:
        raw = stable(p, 4 << 20)
        raw_members.append((str(p.relative_to(CASE)), raw))
    need(sum(len(raw) for _, raw in raw_members) < 16 << 20, "RAW_TOTAL_LIMIT")
    index = {"execution_id": RUN, "all_present_case_files_included": True,
             "original_failure_prefix_preserved": True, "reconstructed_missing_originals": False,
             "files": [{"path": path, **digest(raw)} for path, raw in raw_members]}
    raw_members.append(("COMPLETE_INDEX.json", wire(index)))
    with zipfile.ZipFile(ARCHIVE, "x", compression=zipfile.ZIP_STORED) as z:
        for name, raw in raw_members:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o100600 << 16
            z.writestr(info, raw)
    with ARCHIVE.open("rb") as f:
        os.fsync(f.fileno())
    with zipfile.ZipFile(ARCHIVE) as z:
        need(z.testzip() is None and len(z.infolist()) == len(raw_members), "COMPLETE_ARCHIVE_CRC")
        for name, raw in raw_members:
            need(z.read(name) == raw, "ORIGINAL_RAW_BYTES_RETAINED")
    result = None
    result_path = CASE / "actual_once/RESULT.json"
    if result_path.is_file():
        result = json.loads(stable(result_path, 4 << 20))
    passed = bool(error is None and child["reaped"] and child["exit_code"] == 0 and source_postcheck
                  and result and result.get("status") == "COMPLETED_AUTHOR_EXAMPLE_AND_FIXED_QUADRATIC_CONTROLS")
    summary = {"schema": "hepta.alter-public-colab90.summary.v1", "execution_id": RUN,
               "status": "completed_pending_saved_review" if passed else "failed_with_saved_prefix",
               "planned_process_exit_code": 0 if passed else 1, "child": child, "error": error,
               "source_postcheck": source_postcheck, "complete_raw_custody": True,
               "archive": digest(stable(ARCHIVE, 31 << 20)), "member_count": len(raw_members),
               "actual_result": digest(stable(result_path, 4 << 20)) if result_path.is_file() else None,
               "new_synthetic_random_draws": True, "new_quadratic_gradient_updates": 512 if passed else None,
               "full_model_training_or_real_checkpoint_quality_claimed": False,
               "production_adoptions": 0, "normal_provider_exit_and_release_still_required": True,
               "elapsed_seconds_prefix": time.monotonic() - START}
    create(SUMMARY, wire(summary))
    need(ARCHIVE.stat().st_size + SUMMARY.stat().st_size <= 32 << 20, "PUBLIC_COMBINED_ARTIFACT_LIMIT")
    fd = os.open(Path.cwd(), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    print(json.dumps({"status": summary["status"], "archive": summary["archive"],
                      "member_count": len(raw_members)}), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
