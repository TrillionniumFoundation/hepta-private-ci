"""Bind this actual H supervisor request to its reviewed no-deadline branch."""
import hashlib
import json
import os
from pathlib import Path
import re
import time

RUNNER_SHA = "0af32c1592056e9e8eae1ad6b6a20e78dfd5d44fd22a35cc0fa53fedc736710f"
RUNNER_BYTES = 47411
JOB_ROOT = Path("/Users/qianqi/.local/state/hepta-runtime-mac-worker/jobs")


def read(path, maximum):
    if not path.is_file() or path.is_symlink():
        raise ValueError("ordinary_actual_host_file:"+str(path))
    before = path.stat()
    if before.st_size > maximum:
        raise ValueError("bounded_actual_host_file")
    with path.open("rb") as handle:
        raw = handle.read(maximum+1)
    after = path.stat()
    key = lambda row:(row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns, row.st_ctime_ns)
    if len(raw) > maximum or len(raw) != after.st_size or key(before) != key(after):
        raise ValueError("stable_actual_host_file")
    return raw


def verify(output, expected_command, expected_environment, helper):
    job = os.environ.get("HEPTA_RUNTIME_JOB_ID", "")
    if re.fullmatch(r"[0-9a-f]+-[0-9a-f]+-[0-9a-f]+", job) is None:
        raise ValueError("actual_host_job_identity")
    folder = JOB_ROOT/job
    runner = read(folder/"runner.py", 65536)
    if len(runner) != RUNNER_BYTES or hashlib.sha256(runner).hexdigest() != RUNNER_SHA:
        raise ValueError("actual_supervisor_not_reviewed")
    request_raw = read(folder/"request.json", 65536)
    request = json.loads(request_raw)
    timeout = request.get("timeout_seconds")
    if timeout is not None and not (type(timeout) is int and timeout == 0):
        raise ValueError("actual_host_request_has_finite_timeout")
    if request.get("hia_worker_release") is not None or request.get("hia_worker_terminal") is not None:
        raise ValueError("selected_worker_deadline_not_in_compile_scope")
    if (request.get("job_id") != job or request.get("job_dir") != str(folder)
        or request.get("execution_mode") != "operator" or request.get("platform") != "macos"
        or request.get("executable") != "/bin/sh"
        or request.get("args") != ["-c", expected_command]
        or request.get("env") != expected_environment):
        raise ValueError("actual_host_compile_request_differs")
    until = time.monotonic()+5
    while not (folder/"child.json").exists():
        if time.monotonic() >= until:
            raise ValueError("actual_host_child_identity_not_published")
        time.sleep(0.05)
    child_raw = read(folder/"child.json", 4096)
    child = json.loads(child_raw)
    if child.get("pid") != os.getpid():
        raise ValueError("actual_host_child_not_exec_replaced_runner")
    for name, raw in (("ACTUAL_HOST_RUNNER.py", runner),
                      ("ACTUAL_HOST_REQUEST.json", request_raw),
                      ("ACTUAL_HOST_CHILD.json", child_raw)):
        helper.write_bytes_new(output/name, raw)
    result = dict(job_id=job, actual_pid=os.getpid(), runner_sha256=RUNNER_SHA,
        request_sha256=hashlib.sha256(request_raw).hexdigest(),
        child_sha256=hashlib.sha256(child_raw).hexdigest(), actual_timeout_seconds=timeout,
        actual_timeout_field_present="timeout_seconds" in request,
        selected_worker_deadline=None, ordinary_deadline_evaluates_to=None,
        explicit_cancellation_or_host_failure_still_possible=True)
    helper.write_json_new(output/"ACTUAL_HOST_TIMEOUT_READBACK.json", result)
    return result
