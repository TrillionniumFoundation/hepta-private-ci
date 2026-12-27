"""Build the immutable native route source against Cargo's actual libraries."""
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
    workspace, target, output = [Path(p).resolve() for p in sys.argv[1:]]
    output.mkdir(parents=True, exist_ok=False)
    driver_name = os.environ.get("HEPTA_DRIVER_SOURCE", "native_driver.rs")
    if driver_name not in ("native_driver.rs", "reusable_driver.rs"):
        raise ValueError("unsupported native driver source")
    source = workspace / "research/decentralized_cell_learning/round2_circuit" / driver_name
    environment = dict(os.environ, CARGO_TARGET_DIR=str(target))
    toolchain = os.environ.get("HEPTA_TOOLCHAIN_BIN")
    cargo = [str(Path(toolchain) / "cargo")] if toolchain else ["cargo", "+1.96.0"]
    rustc = [str(Path(toolchain) / "rustc")] if toolchain else ["rustc", "+1.96.0"]
    if toolchain:
        environment["RUSTC"] = rustc[0]
    command = cargo + ["build", "--locked", "--offline", "--release",
               "-p", "codex-hepta-neuron", "--lib", "--message-format=json"]
    start = time.perf_counter_ns()
    with (output / "cargo.jsonl").open("xb") as out, (output / "cargo.stderr").open("xb") as err:
        built = subprocess.run(command, cwd=workspace / "codex-rs", env=environment, stdout=out, stderr=err)
    cargo_ns = time.perf_counter_ns() - start
    if built.returncode:
        raise RuntimeError(f"Cargo exit {built.returncode}; retained cargo.jsonl and cargo.stderr")
    records = [json.loads(line) for line in (output / "cargo.jsonl").read_text().splitlines()]
    profiles = [r["profile"] for r in records if r.get("reason") == "compiler-artifact"
                and r["target"]["name"] == "codex_hepta_neuron"]
    if len(profiles) != 1:
        raise RuntimeError("ambiguous application compilation profile")
    needed = {"codex_hepta_neuron", "codex_hepta_types", "serde", "serde_json"}
    found = {name: set() for name in needed}
    for record in records:
        if record.get("reason") == "compiler-artifact" and record["profile"] == profiles[0]:
            name = record["target"]["name"]
            if name in found:
                found[name].update(path for path in record["filenames"] if path.endswith(".rlib"))
    if any(len(paths) != 1 for paths in found.values()):
        raise RuntimeError(f"missing or ambiguous library unit: {found}")
    libraries = {name: next(iter(paths)) for name, paths in found.items()}
    binary = output / "native_driver"
    command_rustc = rustc + ["--edition=2024", "--crate-name", "hepta_physical_circuit",
                     str(source), "-C", "opt-level=3", "-L", f"dependency={target / 'release/deps'}", "-o", str(binary)]
    if os.environ.get("HEPTA_SHARED_ROUTER") == "1":
        command_rustc += ["--cfg", "hepta_shared_router"]
    if os.environ.get("HEPTA_REUSABLE_GROUP") == "1":
        command_rustc += ["--cfg", "hepta_reusable_group"]
    for name, path in sorted(libraries.items()):
        command_rustc += ["--extern", f"{name}={path}"]
    start = time.perf_counter_ns()
    with (output / "rustc.stdout").open("xb") as out, (output / "rustc.stderr").open("xb") as err:
        linked = subprocess.run(command_rustc, cwd=workspace, env=environment, stdout=out, stderr=err)
    sources = [*source.parent.glob("*.rs"), workspace / "codex-rs/hepta-intelligence/src/cell_circuit_route.rs"]
    for crate in ("hepta-neuron", "hepta-types", "hepta-infer-core"):
        sources.extend((workspace / "codex-rs" / crate).rglob("*.rs"))
        sources.append(workspace / "codex-rs" / crate / "Cargo.toml")
    receipt = {"cargo_command": command, "cargo_wall_ns": cargo_ns,
               "rustc_command": command_rustc, "rustc_wall_ns": time.perf_counter_ns() - start,
               "rustc_exit": linked.returncode, "application_profile": profiles[0],
               "compiler": subprocess.check_output(rustc + ["-Vv"], env=environment, text=True),
               "source_sha256": {str(p.relative_to(workspace)): sha(p) for p in sources},
               "library_sha256": {name: sha(path) for name, path in sorted(libraries.items())},
               "binary_sha256": sha(binary) if not linked.returncode else None}
    (output / "BUILD_RECEIPT.json").write_text(json.dumps(receipt, indent=2) + "\n")
    if linked.returncode:
        print((output / "rustc.stderr").read_text(), file=sys.stderr)
        raise RuntimeError("native linking failed; original attempt retained")
    print(json.dumps({"binary": str(binary), "sha256": receipt["binary_sha256"],
                      "cargo_wall_ns": cargo_ns, "rustc_wall_ns": receipt["rustc_wall_ns"]}))


if __name__ == "__main__":
    main()
