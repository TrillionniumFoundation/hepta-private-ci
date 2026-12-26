"""Record one explicit original-profile build. No tests or experiment are launched."""

import argparse
import os
from pathlib import Path
import platform
import subprocess
import time

from run_supplement import HERE, WORK, read, save_once, sha, sources, verify_original


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["original", "target", "out"]:
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    for name in ["original", "target", "out"]:
        setattr(args, name, getattr(args, name).resolve())
    if any(path == args.original or args.original in path.parents for path in [args.target, args.out]):
        raise RuntimeError("Never build or write within the frozen original experiment")
    protocol = read(HERE / "PROTOCOL.json")
    if sha(HERE / "PROTOCOL.json") != (HERE / "PROTOCOL.sha256").read_text().strip():
        raise RuntimeError("Supplement protocol changed")
    verify_original(args.original, protocol)
    blocked = [name for name, value in os.environ.items() if value and (
        name.startswith("CARGO_PROFILE_") or name in {"RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "CARGO_BUILD_RUSTFLAGS", "CARGO_INCREMENTAL", "CARGO_BUILD_TARGET"}
        or (name.startswith("CARGO_TARGET_") and name.endswith("_RUSTFLAGS")))]
    if blocked:
        raise RuntimeError(f"No profile/rustflags overrides permitted: {sorted(blocked)}")
    args.out.mkdir(parents=True, exist_ok=False)
    command = ["cargo", "build", "--release", "--locked", "--offline", "-p", "codex-hepta-neuron", "--example", "digits_head_krylov"]
    environment = dict(os.environ, CARGO_BUILD_JOBS="1", CARGO_TARGET_DIR=str(args.target))
    receipt = {"schema": "hepta.public-digits.krylov-build.v1", "command": command,
        "cwd": str(WORK / "codex-rs"), "protocol_sha256": sha(HERE / "PROTOCOL.json"),
        "sources_before": sources(), "profile_overrides": "none", "platform": platform.platform(),
        "build_jobs": 1, "target_directory": str(args.target), "started_at_unix_ns": time.time_ns(),
        "rustc_verbose_version": subprocess.check_output(["rustc", "-Vv"], text=True),
        "cargo_version": subprocess.check_output(["cargo", "-V"], text=True)}
    started = time.perf_counter_ns()
    with (args.out / "stdout.log").open("xb") as stdout, (args.out / "stderr.log").open("xb") as stderr:
        try:
            result = subprocess.run(command, cwd=WORK / "codex-rs", env=environment, stdout=stdout, stderr=stderr, check=False)
        except OSError as error:
            receipt.update(exit_code=None, spawn_error=str(error))
        else:
            receipt["exit_code"] = result.returncode
    receipt["wall_ns"] = time.perf_counter_ns() - started
    receipt["sources_after"] = sources()
    for name in ["stdout.log", "stderr.log"]:
        receipt[name + "_sha256"] = sha(args.out / name)
    binary = args.target / "release/examples/digits_head_krylov"
    if receipt["exit_code"] == 0:
        receipt.update(binary_sha256=sha(binary), binary_bytes=binary.stat().st_size, binary_path=str(binary))
    save_once(args.out / "BUILD_RECEIPT.json", receipt)
    if receipt["exit_code"] != 0 or receipt["sources_before"] != receipt["sources_after"]:
        raise SystemExit("Build failed or source changed; all logs/receipt are retained, no experiment was started")


if __name__ == "__main__":
    main()
