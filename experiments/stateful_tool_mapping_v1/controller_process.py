"""Owner launcher; only the fixed fourteen public files and public stdin cross."""
import json
from pathlib import Path
import resource
import subprocess
import sys
import time
from experiments.stateful_tool_loop_v2.common import canonical, sha
from experiments.stateful_tool_loop_v2.public_process import save_raw, write
from .controller_identity import FILES, ROOT, identity

BOOTSTRAP = "import runpy,sys; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module('experiments.stateful_tool_mapping_v1.controller_child',run_name='__main__')"


def validate_copy(root, expected):
    paths = list(root.rglob("*"))
    if root.is_symlink() or any(path.is_symlink() for path in paths):
        raise ValueError("no links in the public controller copy")
    wanted_dirs = {"experiments", "experiments/stateful_tool_loop_v2", "experiments/stateful_tool_mapping_v1"}
    if {p.relative_to(root).as_posix() for p in paths if p.is_dir()} != wanted_dirs:
        raise ValueError("only two fixed public packages may enter the child")
    actual = {p.relative_to(root).as_posix(): sha(p.read_bytes()) for p in paths if p.is_file()}
    if set(actual) != set(FILES) or actual != expected["complete_public_sources"]:
        raise ValueError("public child file roster or exact bytes changed")
    return actual


def copy_public(root):
    root.mkdir(mode=0o700)
    for name in ("experiments", "experiments/stateful_tool_loop_v2", "experiments/stateful_tool_mapping_v1"):
        (root / name).mkdir(mode=0o700)
    expected = identity()
    for name in FILES:
        save_raw(root / name, (ROOT / name).read_bytes())
    validate_copy(root, expected)
    return expected


def run_public(folder, public_root, payload):
    folder.mkdir(mode=0o700)
    validate_copy(public_root, payload["expected_identity"])
    raw = (canonical(payload)+"\n").encode("ascii")
    digest = save_raw(folder / "STDIN.bin", raw)
    argv = [sys.executable, "-I", "-S", "-B", "-c", BOOTSTRAP, str(public_root.resolve()), "--request-sha256", digest]
    environment = dict(LANG="C.UTF-8", LC_ALL="C.UTF-8")
    write(folder / "LAUNCH.json", dict(argv=argv, cwd=str(public_root.resolve()), environment=environment,
        request_sha256=digest, request_bytes=len(raw), mode=payload["mode"]))
    before, wall = resource.getrusage(resource.RUSAGE_CHILDREN), time.perf_counter()
    record = dict(pid=None, returncode=None, timed_out=False, response_status="UNKNOWN")
    stdout, stderr = b"", b""
    try:
        process = subprocess.Popen(argv, cwd=public_root, env=environment, stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        record["pid"] = process.pid
        try:
            stdout, stderr = process.communicate(raw, timeout=30)
        except subprocess.TimeoutExpired:
            record["timed_out"] = True
            process.kill()
            stdout, stderr = process.communicate()
        record["returncode"] = process.returncode
    except OSError as error:
        record.update(error_type=type(error).__name__, error=str(error))
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    record.update(wall_seconds=time.perf_counter()-wall,
        cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
        stdout_sha256=save_raw(folder / "STDOUT.bin", stdout), stderr_sha256=save_raw(folder / "STDERR.bin", stderr))
    value = None
    try:
        value = json.loads(stdout)
        if (type(value) is dict and record["returncode"] == 0 and not record["timed_out"]
                and value.get("status") == "COMPLETED" and value.get("request_sha256") == digest
                and value.get("operation_id") == payload["operation_id"] and value.get("mode") == payload["mode"]):
            record["response_status"] = "COMPLETED"
    except (ValueError, TypeError):
        pass
    write(folder / "PROCESS.json", record)
    if record["response_status"] != "COMPLETED":
        raise RuntimeError("original public controller failed or remains UNKNOWN; no retry")
    validate_copy(public_root, payload["expected_identity"])
    return value, record
