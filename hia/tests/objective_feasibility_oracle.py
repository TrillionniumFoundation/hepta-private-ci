"""Compile the complete immutable Objective/types libraries as the original oracle."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import tomllib

from objective_original import ROOT, frozen_sources, require, sha
import frozen_oracle_workspace as frozen_dependencies


def build_original(output, dependency_target=None):
    output = Path(output).resolve()
    require(not output.exists(), "oracle output already exists")
    require(ROOT != output and ROOT not in output.parents, "oracle output must be external")
    output.mkdir(parents=True)
    sources, inventory = frozen_sources()
    source_root = output / "sources"
    for name, raw in sources.items():
        path = source_root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    original_lock = tomllib.loads(sources["codex-rs/Cargo.lock"].decode())
    locked = lambda lock: {(p["name"], p["version"], p.get("source"), p.get("checksum"))
                           for p in lock["package"] if p.get("source")}
    if dependency_target is not None:
        current_lock = tomllib.loads((ROOT / "codex-rs/Cargo.lock").read_text())
        require(locked(current_lock) <= locked(original_lock),
                "oracle dependency lock drift: preserve the original dependency versions")
    dependency_state = None
    libraries = {}
    env = dict(os.environ)
    for key in ("CODEX_HIA_NATIVE_LIB_DIR", "HIA_SOURCE", "LD_PRELOAD"):
        env.pop(key, None)
    if dependency_target is None:
        target = output / "dependency-target"
        env.update(CARGO_TARGET_DIR=str(target), CARGO_BUILD_JOBS="1", CARGO_INCREMENTAL="0")
        dependency_root, dependency_state = frozen_dependencies.prepare(
            "objective", sources, output / "dependency-source")
        dependency_started = time.monotonic()
        metadata = subprocess.run(["cargo", "+1.96.0", "metadata", "--format-version=1"],
                                  cwd=dependency_root / "codex-rs", env=env,
                                  capture_output=True, timeout=900)
        (output / "dependency-metadata.stdout").write_bytes(metadata.stdout)
        (output / "dependency-metadata.stderr").write_bytes(metadata.stderr)
        require(metadata.returncode == 0, "original dependency resolution failed")
        frozen_dependencies.seal_lock(dependency_state)
        remaining = 900 - (time.monotonic() - dependency_started)
        require(remaining > 0, "original dependency build budget expired")
        command = ["cargo", "+1.96.0", "build", "--locked", "-p", "codex-hepta-objective",
                   "--no-default-features", "--lib", "--message-format=json"]
        result = subprocess.run(command, cwd=dependency_root / "codex-rs", env=env,
                                capture_output=True, timeout=remaining)
        (output / "dependencies.stdout").write_bytes(result.stdout)
        (output / "dependencies.stderr").write_bytes(result.stderr)
        require(result.returncode == 0, "oracle dependency build failed")
        for line in result.stdout.decode().splitlines():
            row = json.loads(line)
            if row.get("reason") != "compiler-artifact":
                continue
            name = row["target"]["name"]
            if name in ("sha2", "serde", "serde_json"):
                paths = [Path(p) for p in row["filenames"] if p.endswith(".rlib")]
                require(len(paths) == 1, "ambiguous oracle dependency artifact")
                libraries[name] = paths[0]
    else:
        target = Path(dependency_target).resolve()
        for name in ("sha2", "serde", "serde_json"):
            paths = list((target / "debug/deps").glob(f"lib{name}-*.rlib"))
            require(len(paths) == 1, f"explicit oracle dependency cache is ambiguous: {name}")
            libraries[name] = paths[0]
    require(set(libraries) == {"sha2", "serde", "serde_json"}, "missing oracle dependency")
    dependency_hashes = {str(p): sha(p.read_bytes()) for p in libraries.values()}
    dependencies = target / "debug/deps"
    common = ["rustc", "+1.96.0", "--edition=2024", "-C", "opt-level=2",
              "-L", "dependency=" + str(dependencies), "-L", "dependency=" + str(output)]
    commands = []
    def run(arguments, name):
        command = common + arguments
        commands.append(command)
        result = subprocess.run(command, env=env, capture_output=True, timeout=300)
        (output / (name + ".stdout")).write_bytes(result.stdout)
        (output / (name + ".stderr")).write_bytes(result.stderr)
        require(result.returncode == 0, "original Rust compilation failed: " + name)

    types = output / "libcodex_hepta_types.rlib"
    run(["--crate-name", "codex_hepta_types", "--crate-type", "rlib",
         str(source_root / "codex-rs/hepta-types/src/lib.rs"),
         "--extern", "sha2=" + str(libraries["sha2"]), "-o", str(types)], "types")
    objective = output / "libcodex_hepta_objective.rlib"
    run(["--crate-name", "codex_hepta_objective", "--crate-type", "rlib",
         str(source_root / "codex-rs/hepta-objective/src/lib.rs"),
         "--extern", "codex_hepta_types=" + str(types),
         "--extern", "serde=" + str(libraries["serde"]),
         "--extern", "serde_json=" + str(libraries["serde_json"]), "-o", str(objective)], "objective")
    driver = ROOT / "hia/tests/fixtures/objective_feasibility_oracle.rs"
    executable = output / "objective-original"
    run(["--crate-name", "objective_original", str(driver),
         "--extern", "original=" + str(objective), "--extern", "types=" + str(types),
         "--extern", "serde_json=" + str(libraries["serde_json"]), "-o", str(executable)], "driver")
    require(all((source_root / name).read_bytes() == raw for name, raw in sources.items()),
            "original source changed while compiling")
    require(all(sha(Path(p).read_bytes()) == expected for p, expected in dependency_hashes.items()),
            "original dependency artifact changed while compiling")
    if dependency_state is not None:
        frozen_dependencies.recheck(dependency_state)
    receipt = {
        "dependency_workspace": None if dependency_state is None else
            {key: value for key, value in dependency_state.items() if key != "original_lock"},
        "passed": True, "original_revision": inventory["revision"],
        "complete_original_files": len(sources), "original_archive_sha256": inventory["archive_sha256"],
        "commands": commands, "dependency_hashes": dependency_hashes,
        "rustc_version": subprocess.check_output(["rustc", "+1.96.0", "--version"], env=env, text=True).strip(),
        "driver_sha256": sha(driver.read_bytes()), "executable_sha256": sha(executable.read_bytes()),
        "library_hashes": {str(p): sha(p.read_bytes()) for p in (types, objective)},
    }
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    return executable, receipt
