from pathlib import Path
import hashlib, json, os, runpy, sys, time, traceback
ROOT = Path('/home/alex/work/wsp-r22-msp-protected-ridge-ef7f2d66edc9-v1')
EXPECTED_PAYLOAD = '6d5cfb75b1eead27b85d2529af1fc4eb9e67be43a1ab65d89dd36db949914e42'
EXPECTED_LOCK = '26bd2ad0e813efa92f55f780c99bc4d999bfcd6c856415adc84fadad7c3cae11'
NAMES = {"CONTRACT.json", "run_primitive.py", "vendor/protected_ridge.py", "vendor/LICENSE", "LOCK.json"}
created = False
def sha(data):
    return hashlib.sha256(data).hexdigest()
try:
    raw = sys.stdin.buffer.read()
    if len(raw) > 1024 * 1024 or sha(raw) != EXPECTED_PAYLOAD:
        raise RuntimeError("stdin payload identity mismatch")
    payload = json.loads(raw)
    files = payload["files"]
    if set(files) != NAMES or payload["schema"] != "msp-protected-ridge-input-payload-v1":
        raise RuntimeError("input path set mismatch")
    blobs = {name: text.encode("utf-8") for name, text in files.items()}
    if sha(blobs["LOCK.json"]) != EXPECTED_LOCK:
        raise RuntimeError("immutable lock mismatch")
    lock = json.loads(blobs["LOCK.json"])
    if set(lock["files"]) != NAMES - {"LOCK.json"}:
        raise RuntimeError("lock path set mismatch")
    for name, metadata in lock["files"].items():
        if len(blobs[name]) != metadata["bytes"] or sha(blobs[name]) != metadata["sha256"]:
            raise RuntimeError("frozen payload file mismatch: " + name)
    # Exclusive root is an additional no-reexecution guard. Reconcile the original
    # durable H job on unknown transport status; never remove this directory.
    ROOT.mkdir(mode=0o700)
    created = True
    (ROOT / "vendor").mkdir(mode=0o700)
    for name, data in blobs.items():
        with (ROOT / name).open("xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        (ROOT / name).chmod(0o444)
    started = {"schema": "msp-protected-ridge-started-v1", "pid": os.getpid(),
               "started_epoch_ns": time.time_ns(), "stdin_sha256": sha(raw),
               "lock_sha256": EXPECTED_LOCK, "executable": sys.executable,
               "idempotency_key": lock["idempotency_key"], "remote_root": str(ROOT)}
    with (ROOT / "STARTED.json").open("x") as f:
        json.dump(started, f, sort_keys=True)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    runpy.run_path(str(ROOT / "run_primitive.py"), run_name="__main__")
except BaseException as error:
    failure = {"schema": "msp-protected-ridge-bootstrap-failure-v1", "error": type(error).__name__,
               "message": str(error), "traceback": traceback.format_exc(), "root_created": created,
               "stdin_sha256": EXPECTED_PAYLOAD, "lock_sha256": EXPECTED_LOCK}
    if created and not (ROOT / "BOOTSTRAP_FAILURE.json").exists():
        with (ROOT / "BOOTSTRAP_FAILURE.json").open("x") as f:
            json.dump(failure, f, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
    print(json.dumps(failure, sort_keys=True), flush=True)
    raise
