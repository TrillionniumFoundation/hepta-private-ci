"""Create new owned source files, verify normal installed route, execute no science or CLI."""
import os, sys, time, signal, resource
START = time.monotonic()
def stopped(_signal, _frame):
    os._exit(124)
signal.signal(signal.SIGALRM, stopped)
signal.signal(signal.SIGXCPU, stopped)
signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM, signal.SIGXCPU})
resource.setrlimit(resource.RLIMIT_CPU, (10, 11))
resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
resource.setrlimit(resource.RLIMIT_FSIZE, (4 << 20, 4 << 20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
signal.setitimer(signal.ITIMER_REAL, 20)
import ast, base64, hashlib, json, stat
from pathlib import Path
RUN = "wsp-bd719729-alter-public-ridge-gd256-v1"
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/wsp-alter-public90-bd719729-v1")

def need(ok, message):
    if not ok:
        raise ValueError(message)

def desc(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def wire(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def read(path, maximum=262144):
    path = Path(path)
    need(path.is_absolute() and not path.is_symlink(), "ABSOLUTE_REGULAR_PATH")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and a.st_size <= maximum, "BOUNDED_REGULAR_SINGLE_LINK")
        with os.fdopen(fd, "rb", closefd=False) as f:
            raw = f.read(maximum + 1)
        b = os.fstat(fd)
        keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        need(all(getattr(a, k) == getattr(b, k) for k in keys) and len(raw) == a.st_size, "STABLE_READ")
        return raw
    finally:
        os.close(fd)

def create(path, raw):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as f:
            need(f.write(raw) == len(raw), "COMPLETE_WRITE")
            f.flush(); os.fsync(fd)
    finally:
        os.close(fd)
    need(read(path, 2 << 20) == raw, "EXACT_STAGED_READBACK")

def main():
    raw = sys.stdin.buffer.read((1 << 20) + 1)
    need(len(raw) <= 1 << 20, "STAGING_INPUT_LIMIT")
    value = json.loads(raw)
    need(value["execution_id"] == RUN and value["root"] == str(ROOT), "NEW_ROOT_IDENTITY")
    need(not ROOT.exists() and not ROOT.is_symlink(), "NEW_ONCE_ROOT")
    route = value["route"]
    before = {}
    for name, item in route.items():
        seen = {"path": item["path"], **desc(read(item["path"]))}
        need(seen == item, "INSTALLED_NORMAL_ROUTE_IDENTITY")
        before[name] = seen
    files = value["files"]
    need(type(files) is list and 1 <= len(files) <= 32, "STAGING_FILE_COUNT")
    names = set(); total = 0
    for row in files:
        path = Path(row["path"])
        need(not path.is_absolute() and ".." not in path.parts and str(path) == row["path"] and
             row["path"] not in names, "UNIQUE_RELATIVE_SOURCE")
        names.add(row["path"])
        data = row["text"].encode()
        total += len(data)
        need(len(data) <= 262144 and total <= 1 << 20, "STAGING_BYTE_BOUNDS")
        need(desc(data) == {k: row[k] for k in ("bytes", "sha256")}, "STAGING_FILE_IDENTITY")
        if row["path"].endswith(".py"):
            ast.parse(data, filename=row["path"])
    ROOT.mkdir(mode=0o700)
    for row in files:
        create(ROOT / row["path"], row["text"].encode())
    freeze_raw = read(ROOT / "CONTROL_SOURCE_FREEZE.json")
    freeze = json.loads(freeze_raw)
    need(freeze["schema"] == "hepta.alter-public90.control-freeze.v1", "CONTROL_FREEZE_SCHEMA")
    for item in freeze["files"]:
        need(desc(read(ROOT / item["path"], 2 << 20)) == {k:item[k] for k in ("bytes","sha256")}, "FROZEN_SOURCE_BYTES")
    review_raw = read(ROOT / "CONTROL_SOURCE_REVIEW.json")
    review = json.loads(review_raw)
    admission_raw = read(ROOT / "ROOT_TRANSPORT_ADMISSION.json")
    admission = json.loads(admission_raw)
    need(review["review_pass"] is True and review["control_source_freeze_sha256"] == desc(freeze_raw)["sha256"] and
         admission["normal_execution_admitted"] is True and admission["production_adoption_admitted"] is False,
         "ROOT_SOURCE_AND_TRANSPORT_SCOPE")
    after = {name:{"path":row["path"], **desc(read(row["path"]))} for name,row in route.items()}
    need(before == after, "INSTALLED_ROUTE_POSTCHECK")
    cloud = {"path":str(ROOT / "cloud_entry.py"), **desc(read(ROOT / "cloud_entry.py"))}
    metadata = {"schema":"hepta.alter-public90.metadata-result.v1", "execution_id":RUN,
        "status":"metadata_completed", "all_staged_readback_exact":True,
        "math_cases_executed":0, "CLI_calls":0, "cloud_entry":cloud,
        "control_freeze_sha256":desc(freeze_raw)["sha256"],
        "control_review_sha256":desc(review_raw)["sha256"],
        "root_transport_admission_sha256":desc(admission_raw)["sha256"],
        "installed_route_before":before, "source_file_count":len(files),
        "source_bytes":total, "python":sys.version, "executable":sys.executable,
        "listed_route_identity_scope":"Byte identity of listed installed routing files; no accounts changed",
        "source_payload":desc(raw), "CPU_seconds_prefix":time.process_time(),
        "wall_seconds_prefix":time.monotonic()-START}
    metadata_raw = wire(metadata)
    create(ROOT / "METADATA_RESULT.json", metadata_raw)
    print(json.dumps({"status":"metadata_completed", "execution_id":RUN,
          "metadata_result":{"path":str(ROOT / "METADATA_RESULT.json"), **desc(metadata_raw)},
          "cloud_entry":cloud, "CLI_calls":0, "task_imports":0}), flush=True)
    return 0

if __name__ == "__main__":
    try:
        status = main()
    except BaseException as exc:
        print(json.dumps({"status":"metadata_failed", "error_type":type(exc).__name__,
              "message":str(exc)[:1024], "automatic_retry":False}), file=sys.stderr, flush=True)
        status = 1
    raise SystemExit(status)
