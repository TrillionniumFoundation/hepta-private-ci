#!/usr/bin/env python3
"""Bounded native R7 checks under the existing owner cache's actual lock."""

import fcntl
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import subprocess
import sys
import time

ROOT = Path("/home/qian-qi/hepta-r7-owner-f0372")
SOURCE = ROOT / "source"
CACHE = Path("/home/qian-qi/hepta-reserved-decision-core-native-5362-v1/target-recovered-v1")
LOCK = CACHE.parent / "runner.lock"
OWNED = [
    "codex-rs/hepta-agentd/BUILD.bazel",
    "codex-rs/hepta-agentd/src/cell_head_memory_source.rs",
    "codex-rs/hepta-agentd/src/cell_head_reserved_memory_source.rs",
    "codex-rs/hepta-agentd/src/cell_head_reserved_memory_owner.rs",
    "codex-rs/hepta-agentd/src/cell_head_reserved_memory_owner_tests.rs",
    "codex-rs/hepta-agentd/src/intuition_policy.rs",
    "codex-rs/hepta-agentd/src/lib.rs",
]
COMMANDS = {
    "fmt-before": ["just", "fmt", "--base", "HEAD"],
    "test": [
        "just", "test", "-p", "codex-hepta-agentd", "--lib",
        "--test", "reserved_decision_memory_replay", "--test", "cell_head_memory_source_owner",
        "-E", "test(cell_head_memory_source::reserved_owner::tests) or binary(reserved_decision_memory_replay) or binary(cell_head_memory_source_owner)",
        "--locked", "--offline", "--test-threads", "2", "--retries", "0",
    ],
    "fix": ["just", "fix", "-p", "codex-hepta-agentd", "--locked", "--offline"],
    "fmt-final": ["just", "fmt", "--base", "HEAD"],
}


def git(*args):
    return subprocess.check_output(["git", "-C", str(SOURCE), *args]).decode().strip()


def material():
    paths = set(git("diff", "--name-only", "HEAD").splitlines())
    paths.update(git("ls-files", "--others", "--exclude-standard").splitlines())
    records = {}
    for name in sorted(paths):
        path = SOURCE / name
        if path.is_file():
            records[name] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size}
        elif not path.exists():
            records[name] = {"deleted": True}
        else:
            raise RuntimeError(f"unexpected source type: {name}")
    return {"base": git("rev-parse", "HEAD"), "files": records}


def main():
    phase, run_name = sys.argv[1:]
    command = COMMANDS[phase]
    if not run_name.replace("-", "").isalnum():
        raise ValueError("bounded run name required")
    output = ROOT / ("gate-" + run_name)
    output.mkdir()
    fd = os.open(LOCK, os.O_RDONLY | os.O_NOFOLLOW)
    lock_stat = os.fstat(fd)
    cache_stat = CACHE.lstat()
    if (lock_stat.st_dev, lock_stat.st_ino) != (2050, 55876396) or not stat.S_ISREG(lock_stat.st_mode):
        raise RuntimeError("original lock identity changed")
    if (cache_stat.st_dev, cache_stat.st_ino) != (2050, 55856850) or not stat.S_ISDIR(cache_stat.st_mode):
        raise RuntimeError("original cache identity changed")
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    if (LOCK.lstat().st_dev, LOCK.lstat().st_ino) != (2050, 55876396):
        raise RuntimeError("lock path changed after acquisition")
    env = os.environ.copy()
    env.update({
        "PATH": "/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:" + env["PATH"],
        "RUSTUP_TOOLCHAIN": "1.96.0", "CARGO_TARGET_DIR": str(CACHE),
        "CARGO_BUILD_JOBS": "2", "CARGO_INCREMENTAL": "0", "CARGO_PROFILE_DEV_DEBUG": "0",
        "RUSTFLAGS": "", "CARGO_ENCODED_RUSTFLAGS": "",
    })
    before = material()
    (output / "source-before.json").write_text(json.dumps(before, indent=2) + "\n")
    (output / "owned-before").mkdir()
    for name in OWNED:
        (output / "owned-before" / Path(name).name).write_bytes((SOURCE / name).read_bytes())
    receipt = {
        "schema": "hepta.r7.native-gate.v1", "phase": phase, "run_name": run_name,
        "cwd": str(SOURCE / "codex-rs"), "command": command,
        "lock": {"path": str(LOCK), "device": lock_stat.st_dev, "inode": lock_stat.st_ino},
        "cache": {"path": str(CACHE), "device": cache_stat.st_dev, "inode": cache_stat.st_ino},
        "environment": {name: env[name] for name in ("RUSTUP_TOOLCHAIN", "CARGO_TARGET_DIR", "CARGO_BUILD_JOBS", "CARGO_INCREMENTAL", "CARGO_PROFILE_DEV_DEBUG", "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS")},
        "rustc": subprocess.check_output(["rustc", "--version"], env=env).decode().strip(),
        "just": subprocess.check_output(["just", "--version"], env=env).decode().strip(),
        "start_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "process_limits_requested": {"cpu_quota_percent": 200, "memory_max_bytes": 17179869184, "nice": 5},
        "qualification_projection": "Previous qualification evidence omitted from native build source; not a claim of full published-tree identity.",
    }
    (output / "started.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps({"event": "started", "phase": phase, "output": str(output), "command": command}), flush=True)
    start = time.monotonic()
    usage_before = resource.getrusage(resource.RUSAGE_CHILDREN)
    with (output / "stdout.log").open("wb") as stdout, (output / "stderr.log").open("wb") as stderr:
        result = subprocess.run(command, cwd=SOURCE / "codex-rs", env=env, stdout=stdout, stderr=stderr, check=False)
    usage_after = resource.getrusage(resource.RUSAGE_CHILDREN)
    after = material()
    (output / "source-after.json").write_text(json.dumps(after, indent=2) + "\n")
    (output / "owned-after").mkdir()
    for name in OWNED:
        (output / "owned-after" / Path(name).name).write_bytes((SOURCE / name).read_bytes())
    changed = sorted(name for name in set(before["files"]) | set(after["files"]) if before["files"].get(name) != after["files"].get(name))
    receipt.update({
        "exit_code": result.returncode, "wall_seconds": time.monotonic() - start,
        "child_user_seconds": usage_after.ru_utime - usage_before.ru_utime,
        "child_system_seconds": usage_after.ru_stime - usage_before.ru_stime,
        "child_maxrss_kib": usage_after.ru_maxrss,
        "changed_source_paths": changed,
        "unowned_changed_source_paths": [name for name in changed if name not in OWNED],
        "logs": {name: {"sha256": hashlib.sha256((output / name).read_bytes()).hexdigest(), "bytes": (output / name).stat().st_size} for name in ("stdout.log", "stderr.log")},
    })
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    fcntl.flock(fd, fcntl.LOCK_UN)
    os.close(fd)
    print(json.dumps(receipt), flush=True)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
