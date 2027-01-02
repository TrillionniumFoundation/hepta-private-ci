"""Create one new task directory from bounded stdin and run its frozen worker once."""
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import time

sys.dont_write_bytecode = True
start, start_utc = time.perf_counter(), datetime.now(timezone.utc).isoformat()
raw = sys.stdin.buffer.read((1 << 20) + 1)
if len(raw) > 1 << 20:
    raise ValueError("stdin exceeds 1 MiB")
def unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate request key")
        obj[key] = value
    return obj
request = json.loads(raw, object_pairs_hook=unique)
host = request["host"]
if host not in ("rog", "desktop") or request["task"] != "80a60dcb04f5-distributed-digits-v1":
    raise ValueError("task identity")
target = Path(request["remote_directory"])
if target != Path("/home/qian-qi/pft-research-80a60dcb04f5-distributed-digits-v1"):
    raise ValueError("task-specific target")
target.mkdir(exist_ok=False)
written = 0
for name, encoded in request["files"].items():
    relative = PurePosixPath(name)
    if relative.is_absolute() or ".." in relative.parts or "." in relative.parts:
        raise ValueError("unsafe input path")
    value = base64.b64decode(encoded, validate=True)
    written += len(value)
    if written > 1 << 20:
        raise ValueError("decoded bundle exceeds 1 MiB")
    path = target.joinpath(*relative.parts)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(value)
sys.path.insert(0, str(target))
from wire import check_frozen, write_new
protocol, digest = check_frozen(target)
if digest != request["bundle_manifest_sha256"] or host not in protocol["shards"]:
    raise ValueError("bundle admission")
prepared = time.perf_counter()
env = dict(os.environ)
env["PYTHONDONTWRITEBYTECODE"] = "1"
invocation = [sys.executable, "-B", "-u", str(target / "shard_worker.py"), "--host", host]
process = subprocess.run(invocation, cwd=target, env=env, timeout=120, check=False)
end = time.perf_counter()
receipt = {"schema": "hepta.two-host-digits.bootstrap-receipt.v1", "host": host,
           "start_utc": start_utc, "end_utc": datetime.now(timezone.utc).isoformat(),
           "remote_directory": str(target), "stdin_bytes": len(raw),
           "stdin_sha256": hashlib.sha256(raw).hexdigest(), "decoded_bundle_bytes": written,
           "bundle_manifest_sha256": digest, "worker_argv": invocation,
           "worker_returncode": process.returncode,
           "preparation_wall_seconds": prepared-start,
           "worker_subprocess_wall_seconds": end-prepared,
           "bootstrap_wall_seconds": end-start}
write_new(target / "bootstrap_receipt.json", receipt)
print(json.dumps(receipt, sort_keys=True), flush=True)
raise SystemExit(process.returncode)
