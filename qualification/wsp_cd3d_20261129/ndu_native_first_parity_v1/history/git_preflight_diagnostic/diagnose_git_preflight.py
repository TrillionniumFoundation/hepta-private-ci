"""One finite Git-preflight diagnostic on the exact original source checkout.

Only seven predetermined Git metadata commands run. No Cargo, compiler example,
Python oracle, model, checkpoint, dataset, installation, network or retry.
A new hosted runner cannot recover the old discarded Git stderr retroactively.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import subprocess
import sys
import time

EXPECTED_HEAD = "cdd5f18c9f9e9f5d0d4f54aa7380bf0e2cd4f1c7"
EXPECTED_TREE = "0c451fde255b8b0240388724e1331abd776a9ce8"
PROFILE_PATH = "qualification/ndu_conditional_native_20261129/NATIVE_SOURCE_PROFILE_V1.json"
PROFILE_SHA256 = "aed66cd5761e0ebf66bd0e6518ee47f6c301281349196606115a05b2dc134891"
RUN_KEY = "ndu-git-preflight-diagnostic-v1-20261129-cd3d"
BATCH_WALL = 90.0
CHILD_WALL = 10.0
CHILD_CPU = 5
MAX_OUTPUT = 1048576
MIB = 1024 * 1024
DEFAULT_ARGS = ["status", "--porcelain", "--untracked-files=all"]
PACKED_ARGS = [
    "-c", "core.packedGitWindowSize=16m",
    "-c", "core.packedGitLimit=64m",
    "-c", "core.deltaBaseCacheLimit=16m",
] + DEFAULT_ARGS
COMMANDS = [
    ("git_version", ["--version"], 2048 * MIB),
    ("git_head", ["rev-parse", "HEAD"], 2048 * MIB),
    ("git_tree", ["rev-parse", "HEAD^{tree}"], 2048 * MIB),
    ("git_selected_config", ["config", "--show-origin", "--get-regexp",
     r"^(core\.[pP]acked[Gg]it[Ww]indow[Ss]ize|core\.[pP]acked[Gg]it[Ll]imit|core\.[dD]elta[Bb]ase[Cc]ache[Ll]imit|index\.threads)$"], 2048 * MIB),
    ("original_status_as256", DEFAULT_ARGS, 256 * MIB),
    ("packed_windows_status_as256", PACKED_ARGS, 256 * MIB),
    ("default_status_as2048_control", DEFAULT_ARGS, 2048 * MIB),
]


def require(value, message):
    if not value:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read_regular(path, maximum):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path,
            "canonical file path required")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= maximum,
                "bounded regular file required")
        raw = bytearray()
        while len(raw) < before.st_size:
            value = os.read(fd, min(65536, before.st_size - len(raw)))
            require(bool(value), "short file read")
            raw.extend(value)
        require(os.read(fd, 1) == b"", "file grew")
        after = os.fstat(fd)
        require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns,
                 before.st_ctime_ns) ==
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns,
                 after.st_ctime_ns), "file changed during reading")
    finally:
        os.close(fd)
    return bytes(raw)


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_new(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL
                 | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    finally:
        os.close(fd)
    sync_dir(Path(path).parent)
    return identity(raw)


def write_json(path, value):
    return write_new(path, (json.dumps(value, sort_keys=True, indent=2,
                                      allow_nan=False) + "\n").encode())


def profile_binding(repo):
    raw = read_regular(repo / PROFILE_PATH, 65536)
    require(hashlib.sha256(raw).hexdigest() == PROFILE_SHA256,
            "original exact source profile required")
    profile = json.loads(raw)
    rows = []
    for item in profile["files"]:
        path = Path(item["path"])
        require(not path.is_absolute() and ".." not in path.parts, "profile path")
        data = read_regular(repo / path, 1048576)
        got = identity(data)
        require(got == {"bytes": item["bytes"], "sha256": item["sha256"]},
                "original profile file mismatch")
        rows.append(dict(got, path=item["path"]))
    return {"profile": identity(raw), "files": rows}


def child_limits(expected_parent, address_space):
    libc = ctypes.CDLL(None, use_errno=True)
    prctl = libc.prctl
    prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong,
                     ctypes.c_ulong, ctypes.c_ulong]
    prctl.restype = ctypes.c_int
    if prctl(1, int(signal.SIGKILL), 0, 0, 0) != 0:
        raise OSError(ctypes.get_errno(), "parent-death setup")
    if os.getppid() != expected_parent:
        os.kill(os.getpid(), signal.SIGKILL)
        os._exit(125)
    resource.setrlimit(resource.RLIMIT_AS, (address_space, address_space))
    resource.setrlimit(resource.RLIMIT_CPU, (CHILD_CPU, CHILD_CPU))
    resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_OUTPUT, MAX_OUTPUT))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))


def run_command(name, args, as_bytes, repo, output, git, began, ordinal):
    require(1 <= ordinal <= 7, "exact finite command cap")
    require(time.monotonic() - began < BATCH_WALL, "batch budget before launch")
    argv = [str(git)] + args
    intent = {
        "schema": "hepta.ndu.git-diagnostic-intent.v1", "run_key": RUN_KEY,
        "name": name, "ordinal": ordinal, "argv": argv, "cwd": str(repo),
        "address_space_bytes": as_bytes, "cpu_seconds": CHILD_CPU,
        "wall_seconds": CHILD_WALL, "each_stdout_stderr_bytes": MAX_OUTPUT,
        "no_retry": True, "source_worktree_mutation_requested": False,
        "scope": "Git status may refresh disposable index metadata; no tracked source, model, service or policy edit is requested.",
    }
    write_json(output / (name + ".INTENT.json"), intent)
    stdout_path = output / (name + ".stdout")
    stderr_path = output / (name + ".stderr")
    out_fd = os.open(stdout_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    err_fd = os.open(stderr_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    process = None
    timeout = False
    error = None
    reap_error = None
    before = resource.getrusage(resource.RUSAGE_CHILDREN)
    started = time.monotonic()
    parent = os.getpid()
    try:
        require(BATCH_WALL - (time.monotonic() - began) > 0, "budget before Popen")
        process = subprocess.Popen(
            argv, cwd=repo, stdin=subprocess.DEVNULL, stdout=out_fd, stderr=err_fd,
            close_fds=True, start_new_session=True,
            preexec_fn=lambda: child_limits(parent, as_bytes))
        remaining = min(CHILD_WALL - (time.monotonic() - started),
                        BATCH_WALL - (time.monotonic() - began))
        require(remaining > 0, "budget after Popen")
        process.communicate(timeout=remaining)
    except subprocess.TimeoutExpired:
        timeout = True
    except BaseException as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                process.communicate(timeout=1.0)
            except BaseException as exc:
                reap_error = {"type": type(exc).__name__, "message": str(exc)}
        os.fsync(out_fd)
        os.fsync(err_fd)
        os.close(out_fd)
        os.close(err_fd)
        sync_dir(output)
    after = resource.getrusage(resource.RUSAGE_CHILDREN)
    stdout = read_regular(stdout_path, MAX_OUTPUT)
    stderr = read_regular(stderr_path, MAX_OUTPUT)
    record = {
        "schema": "hepta.ndu.git-diagnostic-process.v1", "run_key": RUN_KEY,
        "name": name, "ordinal": ordinal, "argv": argv, "cwd": str(repo),
        "pid": process.pid if process is not None else None,
        "returncode": process.poll() if process is not None else None,
        "launched": process is not None,
        "reaped": process is not None and process.poll() is not None,
        "timeout": timeout, "supervision_error": error, "reap_error": reap_error,
        "wall_seconds": time.monotonic() - started,
        "address_space_bytes": as_bytes,
        "cpu_user_delta_seconds": after.ru_utime - before.ru_utime,
        "cpu_system_delta_seconds": after.ru_stime - before.ru_stime,
        "cumulative_waited_children_maxrss_kib": after.ru_maxrss,
        "rss_scope": "Cumulative maximum of waited children, not a per-child sum.",
        "stdout": identity(stdout), "stderr": identity(stderr),
        "original_helper_gate": process is not None and process.poll() == 0 and not stderr,
    }
    record["terminal_observed"] = bool(
        process is not None and record["reaped"] and not timeout
        and error is None and reap_error is None)
    pin = write_json(output / (name + ".PROCESS.json"), record)
    require(record["terminal_observed"], "command process incomplete; no retry")
    return record, stdout, pin


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    began = time.monotonic()
    resource.setrlimit(resource.RLIMIT_AS, (3072 * MIB, 3072 * MIB))
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    def alarm_handler(_signal, _frame):
        raise TimeoutError("diagnostic 90-second alarm")
    signal.signal(signal.SIGALRM, alarm_handler)
    signal.alarm(90)
    repo = Path(args.repo)
    require(repo.is_absolute() and repo.resolve(strict=True) == repo, "canonical repo")
    output = Path(args.output)
    require(output.is_absolute() and output.parent.resolve(strict=True) == output.parent
            and not output.is_relative_to(repo), "new output outside checkout")
    output.mkdir(mode=0o700, exist_ok=False)
    git_name = shutil.which("git")
    require(git_name is not None, "Git executable required")
    git = Path(git_name).resolve(strict=True)
    mode = git.stat().st_mode
    require(not mode & (stat.S_ISUID | stat.S_ISGID), "ordinary Git executable required")
    require("security.capability" not in os.listxattr(git, follow_symlinks=False),
            "capability-bearing Git refused")
    executable = dict(identity(read_regular(git, 67108864)), path=str(git))
    binding = profile_binding(repo)
    packs = []
    for path in sorted((repo / ".git/objects/pack").glob("*")):
        metadata = path.stat(follow_symlinks=False)
        require(stat.S_ISREG(metadata.st_mode), "ordinary pack metadata file")
        packs.append({"name": path.name, "bytes": metadata.st_size})
    claim = {
        "schema": "hepta.ndu.git-diagnostic-claim.v1", "run_key": RUN_KEY,
        "status": "CLAIMED_BEFORE_FIRST_METADATA_COMMAND", "pid": os.getpid(),
        "expected_head": EXPECTED_HEAD, "expected_tree": EXPECTED_TREE,
        "git_executable": executable, "python_version": sys.version,
        "source_profile": binding, "git_pack_file_metadata": packs,
        "planned_commands": [{"name": n, "argv": [str(git)] + a,
                              "address_space_bytes": limit}
                             for n, a, limit in COMMANDS],
        "maximum_git_processes": 7, "batch_wall_seconds": BATCH_WALL,
        "controller_address_space_bytes": 3072 * MIB,
        "per_child_wall_seconds": CHILD_WALL, "per_child_cpu_seconds": CHILD_CPU,
        "per_child_reap_allowance_seconds": 1,
        "source_limit_scope": "Only this new metadata-only diagnostic uses the bounded 2GiB comparison. The old native/parity profile remains unchanged.",
        "historical_limit": "The original Git stdout/stderr/code were discarded. A new runner and pack layout are not an exact replay of that old process.",
        "model_forwards": 0, "fixture_processes": 0, "cargo_invocations": 0,
        "oracle_invocations": 0, "checkpoint_mutations": 0,
    }
    write_json(output / "CLAIM.json", claim)
    result = {"schema": "hepta.ndu.git-diagnostic-result.v1", "run_key": RUN_KEY,
              "status": "INCOMPLETE", "commands": [], "model_forwards": 0,
              "fixture_processes": 0, "cargo_invocations": 0,
              "oracle_invocations": 0, "checkpoint_mutations": 0}
    try:
        for ordinal, (name, argv, address_space) in enumerate(COMMANDS, 1):
            record, stdout, pin = run_command(
                name, argv, address_space, repo, output, git, began, ordinal)
            result["commands"].append({"name": name, "returncode": record["returncode"],
                                       "original_helper_gate": record["original_helper_gate"],
                                       "process_receipt": pin})
            if name == "git_head":
                require(record["returncode"] == 0
                        and stdout.decode("ascii").strip() == EXPECTED_HEAD,
                        "original exact checkout head required")
            if name == "git_tree":
                require(record["returncode"] == 0
                        and stdout.decode("ascii").strip() == EXPECTED_TREE,
                        "original exact source tree required")
        require(profile_binding(repo) == binding, "tracked profile changed")
        require(time.monotonic() - began <= BATCH_WALL, "batch budget")
        result["status"] = "COMPLETE_DIAGNOSTIC_NOT_PARITY"
        result["source_profile_before_after_identical"] = True
    except BaseException as exc:
        result["status"] = "FAIL_OR_INCOMPLETE_NO_RETRY"
        result["error"] = {"type": type(exc).__name__, "message": str(exc)}
    finally:
        result["seconds"] = time.monotonic() - began
        result["git_process_attempts_with_terminal_records"] = len(result["commands"])
        result["old_run_classification_unchanged"] = "One failed outer preflight, zero fixture/harness starts."
        pin = write_json(output / "RESULT.json", result)
        signal.alarm(0)
        print(json.dumps({"status": result["status"], "result": pin}, sort_keys=True))
    return 0 if result["status"] == "COMPLETE_DIAGNOSTIC_NOT_PARITY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
