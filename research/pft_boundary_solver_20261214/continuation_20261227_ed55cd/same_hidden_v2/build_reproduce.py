"""Reconstruct the exact four-crate build slice from an integrated Git checkout.

This builds the native qualifier but does not run it or read model observations.
The SOURCE_FREEZE manifest, rather than a moving branch name, fixes every byte.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--cargo", type=Path, required=True)
    parser.add_argument("--toolchain", default="stable")
    args = parser.parse_args()
    bundle = Path(__file__).resolve().parent
    shared_v1 = bundle.parent / "same_hidden_v1"
    freeze = json.loads((bundle / "SOURCE_FREEZE.json").read_text())
    destination = args.destination.resolve()
    destination.mkdir(parents=True, exist_ok=False)
    special = {
        "Cargo.toml": "slice.Cargo.toml",
        "Cargo.lock": "slice.Cargo.lock",
        "typed-consumer-qualification/Cargo.toml": "prior_qual_Cargo.toml",
    }
    for relative, expected in freeze["files"].items():
        if relative in special:
            source = shared_v1 / "qualification" / special[relative]
        elif relative.startswith("typed-consumer-qualification/src/"):
            source = bundle / "qualification" / Path(relative).name
            if not source.exists():
                source = shared_v1 / "qualification" / Path(relative).name
        else:
            source = args.repository / "codex-rs" / relative
        payload = source.read_bytes()
        if len(payload) != expected["bytes"] or hashlib.sha256(payload).hexdigest() != expected["sha256"]:
            raise ValueError(f"frozen source mismatch: {relative}")
        target = destination / "source" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    environment = os.environ.copy()
    environment.update(RUSTUP_TOOLCHAIN=args.toolchain,
                       CARGO_TARGET_DIR=str(destination / "target"),
                       CARGO_BUILD_JOBS="2", RUSTFLAGS="", CARGO_ENCODED_RUSTFLAGS="")
    started = time.monotonic()
    command = [str(args.cargo), "build", "--offline", "--locked", "--release",
               "-p", "codex-pft-typed-consumer-qualification"]
    result = subprocess.run(command, cwd=destination / "source", env=environment,
                            capture_output=True, text=True, timeout=300)
    (destination / "build.stdout").write_text(result.stdout)
    (destination / "build.stderr").write_text(result.stderr)
    binary = destination / "target/release/codex-pft-typed-consumer-qualification"
    receipt = {"exit_code": result.returncode,
               "wall_seconds": time.monotonic() - started,
               "source_freeze_sha256": hashlib.sha256((bundle / "SOURCE_FREEZE.json").read_bytes()).hexdigest(),
               "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest() if binary.exists() else None,
               "scientific_execution": False}
    (destination / "BUILD_REPRODUCTION.json").write_text(json.dumps(receipt, indent=2))
    if result.returncode:
        raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
