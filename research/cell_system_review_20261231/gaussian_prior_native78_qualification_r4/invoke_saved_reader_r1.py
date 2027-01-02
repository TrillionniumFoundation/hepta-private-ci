"""One bounded saved-evidence read; the child is a non-spawning stdlib reader."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


request_path = Path(sys.argv[1]).resolve(strict=True)
request_raw = request_path.read_bytes()
request = json.loads(request_raw)
assert request["schema"] == "hepta.prior-native78-r4.saved-reader-request.r1"
assert request["automatic_retries"] == 0 and request["timeout_seconds"] == 70
root = Path(request["execution_directory"])
root.mkdir(mode=0o700)
reader, binding = Path(request["reader"]), Path(request["binding"])
assert digest(reader.read_bytes()) == request["reader_sha256"]
assert digest(binding.read_bytes()) == request["binding_sha256"]
argv = [sys.executable, "-I", "-S", "-B", str(reader), str(binding), request["binding_sha256"]]
assert request["argv"] == argv
save(root / "OUTER_INTENT.private.json", {"request": request, "request_sha256": digest(request_raw),
     "exact_argv": argv, "candidate_or_science_commands": 0})
start = time.monotonic()
child = None
failure = None
returncode = None
with (root / "stdout.original").open("xb") as stdout, (root / "stderr.original").open("xb") as stderr:
    try:
        child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                 close_fds=True, start_new_session=True)
        returncode = child.wait(timeout=70)
    except BaseException as error:
        failure = {"type": type(error).__name__, "message": str(error)}
        if child is not None and child.poll() is None:
            child.kill()
            returncode = child.wait(timeout=5)
    finally:
        for stream in (stdout, stderr):
            stream.flush()
            os.fsync(stream.fileno())
streams = {}
for suffix in ("stdout", "stderr"):
    path = root / (suffix + ".original")
    assert path.stat().st_size <= 4 * 1024**2
    raw = path.read_bytes()
    streams[suffix] = {"bytes": len(raw), "sha256": digest(raw)}
result_file = root / "result/RESULT.json"
failure_file = root / "result/FAILURE.json"
accepted = (returncode == 0 and failure is None and result_file.is_file()
            and json.loads(result_file.read_bytes())["status"] == "accepted" and not failure_file.exists()
            and (root / "result/CLOSED.json").is_file())
record = {"schema": "hepta.prior-native78-r4.saved-reader-outer.r1", "accepted": accepted,
          "returncode": returncode, "failure": failure, "pid": child.pid if child else None,
          "direct_reader_reaped": child is not None and returncode is not None,
          "timeout_seconds": 70, "elapsed_seconds": time.monotonic() - start,
          "stdout": streams["stdout"], "stderr": streams["stderr"],
          "request_sha256": digest(request_raw), "reader_sha256": request["reader_sha256"],
          "binding_sha256": request["binding_sha256"], "automatic_retries": 0,
          "new_candidate_imports_builds_tests_native_worker_calls": 0,
          "no_descendant_process_scope_claim": True}
save(root / "OUTER_RESULT.private.json", record)
print(json.dumps(record, sort_keys=True))
raise SystemExit(0 if accepted else 1)
