#!/usr/bin/env python3
"""Format only the owned source; this operation never borrows a build cache."""

import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import time

ROOT = Path("/home/qian-qi/hepta-r7-owner-f0372")
SOURCE = ROOT / "source"
OUTPUT = ROOT / "gate-fmt-source-only-v1"
UNUSED_TARGET = ROOT / "format-unused-target"


def material():
    def git(*args):
        return subprocess.check_output(["git", "-C", str(SOURCE), *args], text=True).strip()
    names = set(git("diff", "--name-only", "HEAD").splitlines())
    names.update(git("ls-files", "--others", "--exclude-standard").splitlines())
    return {"base": git("rev-parse", "HEAD"), "files": {
        name: {"sha256": hashlib.sha256((SOURCE / name).read_bytes()).hexdigest(),
               "bytes": (SOURCE / name).stat().st_size}
        for name in sorted(names)
    }}


def main():
    OUTPUT.mkdir()
    if UNUSED_TARGET.exists():
        raise RuntimeError("source-only format target must not exist")
    env = os.environ.copy()
    env.update({"PATH": "/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu/bin:/home/qian-qi/.cargo/bin:" + env["PATH"],
                "RUSTUP_TOOLCHAIN": "1.96.0", "CARGO_TARGET_DIR": str(UNUSED_TARGET)})
    before = material()
    (OUTPUT / "source-before.json").write_text(json.dumps(before, indent=2) + "\n")
    start = time.monotonic()
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    command = ["just", "fmt", "--base", "HEAD"]
    with (OUTPUT / "stdout.log").open("wb") as stdout, (OUTPUT / "stderr.log").open("wb") as stderr:
        result = subprocess.run(command, cwd=SOURCE / "codex-rs", env=env,
                                stdout=stdout, stderr=stderr, check=False)
    after_usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    after = material()
    (OUTPUT / "source-after.json").write_text(json.dumps(after, indent=2) + "\n")
    receipt = {"schema": "hepta.r7.source-only-format.v1", "command": command,
        "exit_code": result.returncode, "wall_seconds": time.monotonic() - start,
        "child_user_seconds": after_usage.ru_utime - usage.ru_utime,
        "child_system_seconds": after_usage.ru_stime - usage.ru_stime,
        "child_maxrss_kib": after_usage.ru_maxrss,
        "borrowed_build_cache": False, "borrowed_cache_lock_attempted": False,
        "private_unused_target_created": UNUSED_TARGET.exists(),
        "changed_source_paths": sorted(name for name in set(before["files"]) | set(after["files"])
                                      if before["files"].get(name) != after["files"].get(name)),
        "identical_to_tested_source": after == json.loads((ROOT / "gate-test-v1/source-before.json").read_text()),
        "logs": {name: {"sha256": hashlib.sha256((OUTPUT / name).read_bytes()).hexdigest(),
                         "bytes": (OUTPUT / name).stat().st_size}
                 for name in ("stdout.log", "stderr.log")}}
    (OUTPUT / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt))
    if UNUSED_TARGET.exists():
        raise RuntimeError("formatter unexpectedly created a target directory")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
