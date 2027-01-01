#!/usr/bin/env python3
"""Build the research executable against actual Cargo-produced native libraries.

No dependency manifest or product startup is modified. Cargo's artifact stream,
exact linker arguments, source/library/binary hashes and timings are retained.
"""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    if len(sys.argv) != 4:
        raise SystemExit("usage: build_native.py workspace target-directory output-directory")
    workspace, target, output = map(lambda x: Path(x).resolve(), sys.argv[1:])
    output.mkdir(parents=True, exist_ok=False)
    source = workspace / "qualification/cell_circuit_route_20261208/native_driver.rs"
    environment = dict(os.environ, CARGO_TARGET_DIR=str(target))
    command = ["cargo", "build", "--locked", "--offline", "-p", "codex-hepta-automation",
               "-p", "codex-hepta-intelligence", "-p", "codex-hepta-fleet", "--message-format=json"]
    started = time.perf_counter_ns()
    with (output / "cargo.jsonl").open("xb") as metadata, (output / "cargo.stderr").open("xb") as log:
        completed = subprocess.run(command, cwd=workspace / "codex-rs", env=environment,
                                   stdout=metadata, stderr=log)
    build_ns = time.perf_counter_ns() - started
    if completed.returncode:
        for line in (output / "cargo.jsonl").read_text().splitlines():
            record = json.loads(line)
            if record.get("reason") == "compiler-message" and record["message"]["level"] == "error":
                print(record["message"].get("rendered"), file=sys.stderr)
        raise RuntimeError(f"Cargo failed with {completed.returncode}; full logs retained")
    needed = {"codex_hepta_automation", "codex_hepta_intelligence", "codex_hepta_neuron",
              "codex_hepta_contracts", "codex_hepta_types", "codex_hepta_paths",
              "codex_hepta_fleet", "tokio", "serde_json"}
    artifacts = {name: set() for name in needed}
    native_paths = set()
    records = [json.loads(line) for line in (output / "cargo.jsonl").read_text().splitlines()]
    application_profiles = [r["profile"] for r in records if r.get("reason") == "compiler-artifact"
                            and r["target"]["name"] == "codex_hepta_automation"]
    if len(application_profiles) != 1:
        raise RuntimeError("ambiguous application compilation unit")
    application_profile = application_profiles[0]
    for record in records:
        if record.get("reason") == "compiler-artifact":
            name = record["target"]["name"]
            # Cargo also emits host/build-dependency units. They cannot be used
            # as the application's Tokio runtime or serde type universe.
            if name in needed and record["profile"] == application_profile:
                artifacts[name].update(x for x in record["filenames"] if x.endswith(".rlib"))
        if record.get("reason") == "build-script-executed":
            native_paths.update(record.get("linked_paths", []))
    if any(len(paths) != 1 for paths in artifacts.values()):
        raise RuntimeError(f"Missing or ambiguous native libraries: {artifacts}")
    libraries = {name: next(iter(paths)) for name, paths in artifacts.items()}
    binary = output / "native_driver"
    rustc = ["rustc", "--edition=2024", "--crate-name", "hepta_native_cell_circuit",
             str(source), "-C", "debuginfo=1", "-C", "opt-level=1", "-L",
             f"dependency={target / 'debug/deps'}", "-o", str(binary)]
    for name, path in sorted(libraries.items()):
        rustc.extend(["--extern", f"{name}={path}"])
    for path in sorted(native_paths):
        rustc.extend(["-L", path])
    started = time.perf_counter_ns()
    with (output / "rustc.stdout").open("xb") as out, (output / "rustc.stderr").open("xb") as log:
        linked = subprocess.run(rustc, cwd=workspace / "codex-rs", env=environment, stdout=out, stderr=log)
    link_ns = time.perf_counter_ns() - started
    receipt = {"cargo_command": command, "cargo_wall_ns": build_ns, "rustc_command": rustc,
               "application_profile": application_profile,
               "rustc_wall_ns": link_ns, "rustc_exit": linked.returncode,
               "source_sha256": {p.name: sha(p) for p in source.parent.glob("native_*.rs")},
               "library_sha256": {name: sha(path) for name, path in sorted(libraries.items())},
               "compiler": subprocess.check_output(["rustc", "-Vv"], cwd=workspace / "codex-rs", text=True),
               "binary_sha256": sha(binary) if linked.returncode == 0 else None}
    (output / "BUILD_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    if linked.returncode:
        print((output / "rustc.stderr").read_text(), file=sys.stderr)
        raise RuntimeError("native bridge compilation failed; exact inputs and logs retained")
    print(json.dumps({"binary": str(binary), "sha256": receipt["binary_sha256"],
                      "cargo_wall_ns": build_ns, "rustc_wall_ns": link_ns}))


if __name__ == "__main__":
    main()
