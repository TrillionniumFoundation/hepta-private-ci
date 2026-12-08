"""Owner-side launch boundary for explicitly registered public-only profiles."""

import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

from .child_identity import FILES, ROOT, identity
from .common import canonical, sha


LEGACY_PROFILE = "hepta.public-stage-cas-child-identity.v2"
BOOTSTRAP = "import runpy,sys; sys.path.insert(0,sys.argv.pop(1)); runpy.run_module('experiments.stateful_tool_loop_v2.{entry}',run_name='__main__')"


def profile(schema):
    if schema == LEGACY_PROFILE:
        return FILES, identity, "child"
    from .stage_identity import FILES as stage_files, SCHEMA, identity as stage_identity
    if schema == SCHEMA:
        return stage_files, stage_identity, "stage_child"
    from .stage_planner_identity import FILES as consumer_files, SCHEMA as CONSUMER, identity as consumer_identity
    if schema == CONSUMER:
        return consumer_files, consumer_identity, "stage_planner_child"
    raise ValueError("unregistered public implementation profile")


def save_raw(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return sha(raw)


def write(path, value):
    return save_raw(path, (canonical(value)+"\n").encode())


def validate_copy(root, expected):
    allowed, _, _ = profile(expected["schema"])
    relative = Path("experiments/stateful_tool_loop_v2")
    paths = list(root.rglob("*"))
    if root.is_symlink() or any(p.is_symlink() for p in paths):
        raise ValueError("public copy cannot contain links")
    if (set(expected["project_module_sha256"]) != set(allowed) or
            {p.relative_to(root).as_posix() for p in paths if p.is_dir()} != {"experiments", relative.as_posix()}):
        raise ValueError("only the fixed registered public package may be copied")
    actual = {p.relative_to(root).as_posix(): sha(p.read_bytes()) for p in paths if p.is_file()}
    wanted = {(relative / name).as_posix(): digest for name, digest in expected["project_module_sha256"].items()}
    if actual != wanted:
        raise ValueError("public copy contains missing, changed or private extra files")
    return actual


def copy_public(root, schema=LEGACY_PROFILE):
    allowed, identify, _ = profile(schema)
    root.mkdir()
    package = root / "experiments/stateful_tool_loop_v2"
    package.mkdir(parents=True)
    expected = identify()
    for name in allowed:
        path = ROOT / name
        if path.is_symlink():
            raise ValueError("public source cannot be a link")
        save_raw(package / name, path.read_bytes())
    validate_copy(root, expected)
    return expected


def run_public(folder, public_root, payload):
    folder.mkdir()
    validate_copy(public_root, payload["expected_identity"])
    raw = (canonical(payload)+"\n").encode()
    request_sha = save_raw(folder / "STDIN.bin", raw)
    _, _, entry = profile(payload["expected_identity"]["schema"])
    argv = [sys.executable, "-I", "-S", "-B", "-c", BOOTSTRAP.format(entry=entry), str(public_root.resolve()), "--request-sha256", request_sha]
    environment = dict(LANG="C.UTF-8", LC_ALL="C.UTF-8")
    write(folder / "LAUNCH.json", dict(argv=argv, cwd=str(public_root.resolve()), environment=environment,
        request_sha256=request_sha, request_bytes=len(raw), mode=payload["mode"]))
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    begin = time.perf_counter()
    record = dict(pid=None, returncode=None, timed_out=False, response_status="UNKNOWN")
    try:
        process = subprocess.Popen(argv, cwd=public_root, env=environment, stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as error:
        after = resource.getrusage(resource.RUSAGE_CHILDREN)
        record.update(response_status="LAUNCH_FAILED_UNKNOWN", error_type=type(error).__name__,
            wall_seconds=time.perf_counter()-begin,
            cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime)
        write(folder / "PROCESS.json", record)
        raise RuntimeError("original public child launch failed; no retry") from error
    record["pid"] = process.pid
    try:
        stdout, stderr = process.communicate(raw, timeout=30)
    except subprocess.TimeoutExpired:
        record["timed_out"] = True
        process.kill()
        stdout, stderr = process.communicate()
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    record.update(returncode=process.returncode, wall_seconds=time.perf_counter()-begin,
        cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
        stdout_sha256=save_raw(folder / "STDOUT.bin", stdout), stderr_sha256=save_raw(folder / "STDERR.bin", stderr))
    value = None
    try:
        value = json.loads(stdout)
        if (type(value) is dict and process.returncode == 0 and not record["timed_out"] and value.get("status") == "COMPLETED"
                and value.get("request_sha256") == request_sha and value.get("operation_id") == payload["operation_id"]):
            record["response_status"] = "COMPLETED"
    except (ValueError, TypeError):
        pass
    write(folder / "PROCESS.json", record)
    if record["response_status"] != "COMPLETED":
        raise RuntimeError("original public child failed or returned an unjoined response; no retry")
    validate_copy(public_root, payload["expected_identity"])
    return value, record
