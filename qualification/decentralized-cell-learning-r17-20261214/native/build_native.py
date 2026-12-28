"""Build the unchanged Cargo owner crate, then link the bounded replay consumer."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, CARGO_TARGET_DIR=str(args.target.resolve()))
    cargo = shutil.which("cargo")
    rustc = shutil.which("rustc")
    if not cargo or not rustc:
        raise SystemExit("Rust toolchain missing from PATH")
    command = [cargo, "build", "--locked", "--offline", "-p",
               "codex-hepta-neuron", "--lib", "--message-format=json"]
    started = time.perf_counter_ns()
    with (output / "cargo.jsonl").open("w") as stdout, (output / "cargo.stderr").open("w") as stderr:
        status = subprocess.run(command, cwd=args.workspace / "codex-rs", env=env,
                                stdout=stdout, stderr=stderr)
    receipt = {"cargo_command": command, "cargo_exit": status.returncode,
               "cargo_wall_ns": time.perf_counter_ns() - started}
    if status.returncode:
        (output / "BUILD_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")
        raise SystemExit(status.returncode)
    rows = [json.loads(row) for row in (output / "cargo.jsonl").read_text().splitlines()
            if row.startswith("{")]
    owners = [row for row in rows if row.get("reason") == "compiler-artifact"
              and row["target"]["name"] == "codex_hepta_neuron"]
    if len(owners) != 1:
        raise RuntimeError("ambiguous application owner build")
    profile = owners[0]["profile"]
    needed = {"codex_hepta_neuron", "codex_hepta_types", "serde_json"}
    libraries = {name: set() for name in needed}
    native_paths = set()
    for row in rows:
        if row.get("reason") == "build-script-executed":
            native_paths.update(row["linked_paths"])
        if row.get("reason") != "compiler-artifact" or row.get("profile") != profile:
            continue
        name = row["target"]["name"]
        if name in needed:
            libraries[name].update(path for path in row["filenames"] if path.endswith(".rlib"))
    if any(len(paths) != 1 for paths in libraries.values()):
        raise RuntimeError(f"ambiguous Cargo libraries: {libraries}")
    libraries = {name: Path(next(iter(paths))) for name, paths in libraries.items()}
    binary = output / "native_blocks"
    command = [rustc, "--edition=2024", "--crate-name", "hepta_native_blocks",
               str(args.source.resolve()), "-C", "debuginfo=1", "-C", "opt-level=1",
               "-L", f"dependency={args.target.resolve() / 'debug/deps'}", "-o", str(binary)]
    for name, path in sorted(libraries.items()):
        command.extend(["--extern", f"{name}={path}"])
    for path in sorted(native_paths):
        command.extend(["-L", path])
    started = time.perf_counter_ns()
    with (output / "rustc.stdout").open("w") as stdout, (output / "rustc.stderr").open("w") as stderr:
        status = subprocess.run(command, cwd=args.workspace / "codex-rs", env=env,
                                stdout=stdout, stderr=stderr)
    receipt.update({"rustc_command": command, "rustc_exit": status.returncode,
                    "rustc_wall_ns": time.perf_counter_ns() - started,
                    "application_profile": profile,
                    "source_sha256": digest(args.source),
                    "library_sha256": {name: digest(path) for name, path in libraries.items()},
                    "compiler": subprocess.check_output(
                        [rustc, "-Vv"], cwd=args.workspace / "codex-rs", env=env, text=True)})
    if binary.exists():
        receipt["binary_sha256"] = digest(binary)
    (output / "BUILD_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt))
    raise SystemExit(status.returncode)


if __name__ == "__main__":
    main()
