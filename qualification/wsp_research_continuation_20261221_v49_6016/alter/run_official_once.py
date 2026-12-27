"""One bounded official-example execution; retain success and failure originals."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback
import zipfile


def pin(path):
    path = Path(path)
    data = path.read_bytes()
    return {"path": str(path), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def verify(record):
    assert pin(record["path"]) == {k: record[k] for k in ("path", "bytes", "sha256")}


def save(path, value):
    with Path(path).open("xb") as stream:
        stream.write((json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode())


protocol_path, expected_sha = sys.argv[1:]
assert pin(protocol_path)["sha256"] == expected_sha
protocol = json.loads(Path(protocol_path).read_bytes())
assert Path(sys.executable).resolve() == Path(protocol["interpreter"]["path"])
all_pins = protocol["source_pins"] + protocol["harness_pins"] + [protocol["interpreter"]]
for item in all_pins:
    verify(item)
assert protocol["child_cpu"][1] <= protocol["parent_cpu"][1]
assert 0 in os.sched_getaffinity(0)
root = Path(protocol["execution_root"])
assert not root.exists()
claim = Path(protocol["claim"])
save(claim, {"key": protocol["key"], "protocol_sha256": expected_sha, "root": str(root)})
root.mkdir()
resource.setrlimit(resource.RLIMIT_CPU, tuple(protocol["parent_cpu"]))
resource.setrlimit(resource.RLIMIT_AS, (3 << 30, 3 << 30))
resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
os.sched_setaffinity(0, {0})
os.nice(15)
signal.alarm(35)
before = resource.getrusage(resource.RUSAGE_CHILDREN)
start = time.monotonic()
child = None
timed_out = False
launch_error = None


def child_limits():
    resource.setrlimit(resource.RLIMIT_CPU, tuple(protocol["child_cpu"]))
    resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))


command = [protocol["interpreter"]["path"], "-I", "-B", "-u", protocol["capture_entry"],
           protocol_path, expected_sha, str(root / "EXISTING_VALUES.json")]
save(root / "LAUNCH_INTENT.json", {"key": protocol["key"], "argv": command, "Popen_attempts": 1})
with (root / "STDOUT.txt").open("xb") as stdout, (root / "STDERR.txt").open("xb") as stderr:
    try:
        child = subprocess.Popen(command, cwd=protocol["vendor_root"], env=protocol["environment"],
                                 stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                 start_new_session=True, close_fds=True, preexec_fn=child_limits)
        save(root / "CHILD_STARTED.json", {"pid": child.pid, "key": protocol["key"]})
        try:
            child.wait(timeout=25)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()
    except BaseException:
        launch_error = traceback.format_exc()
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()
after = resource.getrusage(resource.RUSAGE_CHILDREN)
post_errors = []
if pin(protocol_path)["sha256"] != expected_sha:
    post_errors.append(protocol_path)
for item in all_pins:
    try:
        verify(item)
    except BaseException:
        post_errors.append(item["path"])
captured = None
if (root / "EXISTING_VALUES.json").exists():
    captured = json.loads((root / "EXISTING_VALUES.json").read_bytes())
passed = (child is not None and child.returncode == 0 and not timed_out and not launch_error
          and not post_errors and captured is not None and captured["values"].get("ok") is True)
result = {"schema": "hepta.alter.official-example-supervision.v1", "key": protocol["key"],
          "passed": passed, "Popen_attempts": 1, "child_pid": child.pid if child else None,
          "child_returncode": child.returncode if child else None, "timeout": timed_out,
          "launch_error": launch_error, "unknown_launch_outcome": child is None,
          "source_and_interpreter_postcheck_failures": post_errors,
          "waited_child_user_seconds": after.ru_utime - before.ru_utime,
          "waited_child_system_seconds": after.ru_stime - before.ru_stime,
          "waited_child_maxrss_kib": after.ru_maxrss,
          "wall_through_postcheck_seconds": time.monotonic() - start,
          "measurement": "RUSAGE_CHILDREN delta after Popen.wait; one attempted child, constructor failure may internally wait",
          "scope": protocol["scope"], "package_versions": protocol["package_versions"]}
save(root / "RESULT.json", result)
manifest = [pin(path) for path in sorted(root.iterdir()) if path.is_file()]
save(root / "MANIFEST.json", {"files": manifest})
with zipfile.ZipFile(root / "OUTPUTS.zip", "x", zipfile.ZIP_DEFLATED) as archive:
    for path in sorted(root.iterdir()):
        if path.is_file() and path.name != "OUTPUTS.zip":
            archive.write(path, "actual/" + path.name)
    archive.write(protocol_path, "frozen/PROTOCOL.json")
    for item in protocol["source_pins"]:
        archive.write(item["path"], "frozen/vendor/" + item["relative_path"])
    for item in protocol["harness_pins"]:
        archive.write(item["path"], "frozen/" + Path(item["path"]).name)
save(root / "ARCHIVE_RECEIPT.json", pin(root / "OUTPUTS.zip"))
signal.alarm(0)
print(json.dumps({"passed": passed, "result": pin(root / "RESULT.json"), "archive": pin(root / "OUTPUTS.zip")}))
sys.exit(0 if passed else 1)
