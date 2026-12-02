"""Record a native follow-up with unchanged gate after preserving the first failure."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


RUNTIME = "4beb35851a31254f42672a6323c1db1200d33d82"
CELL = "e7ce4f83a805a00eb6b9c5aad9490c96a0a199ab"
BASE = "d28e19fb275915ec6336ca8c0e2a4d87ad871975"
INPUT_PATHS = [
    "codex-rs/hepta-neuron", "codex-rs/hepta-types", "codex-rs/hepta-infer-core",
    "codex-rs/Cargo.toml", "codex-rs/Cargo.lock", "codex-rs/rust-toolchain.toml",
    "codex-rs/.cargo", "codex-rs/.config/nextest.toml", "scripts/run-nextest.py", "scripts/just-shell.py", "justfile",
]


def main(args):
    root = args.repo.resolve(strict=True)
    cwd = root / "codex-rs"
    evidence = args.evidence.resolve()
    evidence.mkdir(parents=True, exist_ok=False)
    target = args.target.resolve()
    environment = dict(os.environ, CARGO_TARGET_DIR=str(target))

    def git(*command):
        return subprocess.check_output(["git", *command], cwd=root, text=True).strip()

    def write(name, value):
        (evidence / name).write_text(json.dumps(value, indent=2) + "\n")

    def pressure_snapshot():
        names = ("/proc/pressure/io", "/proc/pressure/cpu", "/proc/pressure/memory",
                 "/proc/loadavg", "/proc/meminfo", "/proc/diskstats")
        return {"unix_seconds": time.time(), "readings": {
            name: Path(name).read_text() for name in names if Path(name).is_file()}}

    def hashes():
        paths = subprocess.check_output(["git", "ls-files", "-z", "--", *INPUT_PATHS], cwd=root)
        return {p: hashlib.sha256((root / p).read_bytes()).hexdigest()
                for p in paths.decode().split("\0") if p}

    def version(command):
        value = subprocess.run(command, cwd=cwd, env=environment, text=True, capture_output=True)
        return {"command": command, "cwd": str(cwd), "exit_code": value.returncode,
                "stdout": value.stdout, "stderr": value.stderr}

    assert git("merge-base", RUNTIME, CELL) == BASE
    parents = git("show", "-s", "--format=%P", args.merge_commit).split()
    assert parents == [RUNTIME, CELL], parents
    for parent in (RUNTIME, CELL, args.merge_commit, *args.followup):
        subprocess.run(["git", "merge-base", "--is-ancestor", parent, "HEAD"], cwd=root, check=True)
    subprocess.run(["git", "diff", "--exit-code", "--", "codex-rs"], cwd=root, check=True)
    subprocess.run(["git", "diff", "--cached", "--exit-code", "--", "codex-rs"], cwd=root, check=True)

    before = hashes()
    write("load_before.json", pressure_snapshot())
    profile = root / "codex-rs/.config/nextest.toml"
    profile_blob = git("show", "HEAD:codex-rs/.config/nextest.toml")
    assert profile.read_text().strip() == profile_blob
    write("gate.json", {
        "profile_path": str(profile),
        "profile_sha256": hashlib.sha256(profile.read_bytes()).hexdigest(),
        "profile_text": profile.read_text(), "profile_matches_head": True,
        "inherited_environment": {key: os.environ.get(key) for key in
            ("TMPDIR", "TMP", "TEMP", "NEXTEST_PROFILE", "RUST_MIN_STACK",
             "CARGO_BUILD_JOBS", "CARGO_TARGET_DIR")},
        "only_test": args.only_test,
        "note": "No timeout, retry count, temporary-directory or Rust-source change.",
    })
    write("source_before.json", before)
    metadata = {
        "runtime_parent": RUNTIME, "cell_abi_parent": CELL, "common_base": BASE,
        "integration_merge": args.merge_commit, "merge_parents": parents,
        "followup_commits": args.followup,
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "tested_head": git("rev-parse", "HEAD"), "cwd": str(cwd),
        "target_dir": str(target), "source_files": len(before),
        "versions": [version(command) for command in (
            ["rustc", "-Vv"], ["cargo", "-V"], ["just", "--version"],
            ["cargo", "nextest", "--version"],
        )],
        "scope": "One combined codex-hepta-neuron native package; no scientific or production authority.",
    }
    write("environment.json", metadata)
    command = ["just", "test", "-p", "codex-hepta-neuron", "--offline", "--test-threads", "4"]
    if args.only_test:
        command += ["-E", "test(=" + args.only_test + ")"]
    start = time.monotonic()
    print(json.dumps({"phase": "test_started", "command": command, "cwd": str(cwd),
                      "tested_head": metadata["tested_head"]}), flush=True)
    with (evidence / "test.stdout.log").open("w") as stdout, (evidence / "test.stderr.log").open("w") as stderr:
        result = subprocess.run(command, cwd=cwd, env=environment, stdout=stdout, stderr=stderr, text=True)
    seconds = time.monotonic() - start
    after = hashes()
    write("load_after.json", pressure_snapshot())
    write("source_after.json", after)
    compiler_file = target / ".rustc_info.json"
    compiler = {"path": str(compiler_file), "available": compiler_file.is_file()}
    if compiler_file.is_file():
        data = compiler_file.read_bytes()
        compiler.update(sha256=hashlib.sha256(data).hexdigest(), contents=json.loads(data))
    write("target_compiler.json", compiler)
    receipt = {
        "command": command, "cwd": str(cwd), "target_dir": str(target),
        "tested_head": metadata["tested_head"], "exit_code": result.returncode,
        "seconds": seconds, "source_hashes_unchanged": before == after,
        "logs": {name: {"bytes": (evidence / name).stat().st_size,
                        "sha256": hashlib.sha256((evidence / name).read_bytes()).hexdigest()}
                 for name in ("test.stdout.log", "test.stderr.log")},
        "test_counts": "Read the preserved native nextest summary; never add separate-parent totals.",
    }
    write("test_receipt.json", receipt)
    print(json.dumps(receipt), flush=True)
    if before != after:
        raise RuntimeError("source changed during the test")
    return result.returncode


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--merge-commit", required=True)
    parser.add_argument("--followup", action="append", default=[])
    parser.add_argument("--only-test")
    sys.exit(main(parser.parse_args()))
