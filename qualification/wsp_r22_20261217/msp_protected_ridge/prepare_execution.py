"""Freeze exact execution bytes without importing Torch or starting remote work."""
from pathlib import Path
import ast
import hashlib
import json

ROOT = Path(__file__).resolve().parent
REMOTE = "/home/alex/work/wsp-r22-msp-protected-ridge-ef7f2d66edc9-v1"
KEY = "wsp-r22-msp-protected-ridge-9ed2aebf-ef7f2d66edc9-v1"
PYTHON = "/home/alex/.local/share/heptatrader/laya-runtime/venvs/20261021-rocm714-torch213-transformers5202/bin/python"


def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def write_new(name, data):
    with (ROOT / name).open("xb") as f:
        f.write(data)
    return dict(bytes=len(data), sha256=digest(data))


inputs = ["CONTRACT.json", "run_primitive.py", "vendor/protected_ridge.py", "vendor/LICENSE"]
blobs = {name: (ROOT / name).read_bytes() for name in inputs}
if digest(blobs["CONTRACT.json"]) != "dffccded2a8a9cfbaf57ffda2dfe27aacd9736b6c7820a3e99243a28abfffcc4":
    raise RuntimeError("predeclared finite contract changed")
if digest(blobs["vendor/protected_ridge.py"]) != "05343fe260aee58a6ae7211c8f2b7f9fc741d64cb849e88fca1006f450764cc0":
    raise RuntimeError("unmodified upstream module changed")
ast.parse(blobs["run_primitive.py"], filename="run_primitive.py")
lock = {
    "schema": "msp-protected-ridge-execution-lock-v1",
    "status_at_freeze": "NOT_EXECUTED",
    "upstream_commit": "9ed2aebf8a03c66efb418c1c19b5c4c096947ce6",
    "host": "pocket4", "remote_root": REMOTE, "idempotency_key": KEY,
    "executable": PYTHON, "official_call_budget": 8, "group_budget": 6,
    "scope": "Synthetic official primitive only; no model/data/holdout or Hepta checkpoint access",
    "files": {name: dict(bytes=len(data), sha256=digest(data)) for name, data in blobs.items()},
}
lock_data = encode(lock)
write_new("LOCK.json", lock_data)
blobs["LOCK.json"] = lock_data
payload = {"schema": "msp-protected-ridge-input-payload-v1", "files": {name: data.decode() for name, data in blobs.items()}}
payload_data = encode(payload)
write_new("stdin_payload.json", payload_data)
bootstrap = '''from pathlib import Path
import hashlib, json, os, runpy, sys, time, traceback
ROOT = Path(__REMOTE__)
EXPECTED_PAYLOAD = __PAYLOAD_SHA__
EXPECTED_LOCK = __LOCK_SHA__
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
        f.write("\\n")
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
            f.write("\\n")
            f.flush()
            os.fsync(f.fileno())
    print(json.dumps(failure, sort_keys=True), flush=True)
    raise
'''.replace("__REMOTE__", repr(REMOTE)).replace("__PAYLOAD_SHA__", repr(digest(payload_data))).replace("__LOCK_SHA__", repr(digest(lock_data)))
ast.parse(bootstrap, filename="bootstrap.py")
bootstrap_data = bootstrap.encode()
write_new("bootstrap.py", bootstrap_data)
request = {
    "host": "pocket4", "executable": PYTHON, "args": ["-I", "-B", "-c", bootstrap],
    "cwd": "/home/alex/work", "idempotency_key": KEY,
    "cpu_quota_percent": 50, "memory_max_bytes": 2 * 1024 ** 3, "nice": 19, "timeout_seconds": 120,
    "env": {"OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1",
            "CUDA_VISIBLE_DEVICES": "", "HIP_VISIBLE_DEVICES": "", "ROCR_VISIBLE_DEVICES": ""},
    "stdin": payload_data.decode(),
}
request_data = encode(request)
write_new("evaluation_request.json", request_data)
manifest = {
    "schema": "msp-protected-ridge-preexecution-manifest-v1", "status_at_freeze": "PREPARED_NOT_SUBMITTED",
    "host": "pocket4", "cwd": request["cwd"], "remote_root": REMOTE, "idempotency_key": KEY,
    "executable": PYTHON, "request_path": "evaluation_request.json",
    "request_file_sha256": digest(request_data), "request_file_bytes": len(request_data),
    "request_file_hash_is_not_H_internal_request_digest": True,
    "stdin_sha256": digest(payload_data), "stdin_bytes": len(payload_data),
    "bootstrap_sha256": digest(bootstrap_data), "lock_sha256": digest(lock_data),
    "contract_sha256": digest(blobs["CONTRACT.json"]), "official_source_sha256": digest(blobs["vendor/protected_ridge.py"]),
    "runner_sha256": digest(blobs["run_primitive.py"]), "official_calls": 8, "groups": 6,
    "resource_request": {key: request[key] for key in ("cpu_quota_percent", "memory_max_bytes", "nice", "timeout_seconds")},
    "local_preparation": "Official function has not been imported or executed; only AST parsing and independent Fraction oracle checks.",
}
write_new("INPUT_MANIFEST.json", encode(manifest))
print(json.dumps(manifest, indent=2, sort_keys=True))
