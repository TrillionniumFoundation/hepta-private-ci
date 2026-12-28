"""Build the frozen third-party graphs used by immutable original Rust oracles."""

import hashlib
import json
from pathlib import Path
import subprocess
import time
import tomllib


FIXTURE = Path(__file__).parent / "fixtures/original_oracle_dependencies"
MANIFEST_SHA256 = "810b3b0c133aa92a096390ca90c2cc19fa2a6ae0c497f9c109a5905bfceb7615"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def package_id(package):
    return package["name"], package["version"], package.get("source")


def edge_ids(package, packages):
    selected = set()
    for edge in package.get("dependencies", []):
        parts = edge.split(" ", 2)
        name = parts[0]
        version = parts[1] if len(parts) >= 2 else None
        source = parts[2].removeprefix("(").removesuffix(")") if len(parts) == 3 else None
        candidates = [item for item in packages if item[0] == name
                      and (version is None or item[1] == version)
                      and (source is None or item[2] == source)]
        require(len(candidates) == 1, "missing or ambiguous frozen dependency edge: " + edge)
        selected.add(candidates[0])
    return selected


def admit_lock(original_raw, prepared_raw):
    """Permit pruning unused features, but no new package, checksum or edge."""
    original_rows = tomllib.loads(original_raw.decode())["package"]
    prepared_rows = tomllib.loads(prepared_raw.decode())["package"]
    original = {package_id(row): row for row in original_rows}
    prepared = {package_id(row): row for row in prepared_rows}
    require(len(original) == len(original_rows) and len(prepared) == len(prepared_rows),
            "duplicate original dependency package")
    require({row["name"] for row in prepared_rows if not row.get("source")} == {
        "hia-original-sha2-dependencies", "hia-original-objective-dependencies",
        "hia-original-contracts-dependencies"}, "unexpected dependency compilation root")
    external = {}
    for key, row in prepared.items():
        if row.get("source") is None:
            continue
        require(key in original and row.get("checksum") == original[key].get("checksum"),
                "original dependency version, source or checksum changed: " + row["name"])
        require(edge_ids(row, prepared) <= edge_ids(original[key], original),
                "original dependency resolution edge changed: " + row["name"])
        external[key] = row
    require(bool(external), "original dependency graph is empty")
    return external


def build(output, original_lock, profile, environment):
    """Build only one original feature profile in a fresh external target."""
    output = Path(output).resolve()
    project, target = output / "dependency-project", output / "dependency-target"
    require(not project.exists() and not target.exists(), "fresh original dependency output required")
    manifest_path = FIXTURE / "manifest.json"
    raw = manifest_path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == MANIFEST_SHA256, "original dependency project manifest changed")
    manifest = json.loads(raw)
    require(manifest["schema"] == "codex.hia.original-oracle-dependency-project.v1"
            and profile in manifest["profiles"], "unknown original dependency profile")
    names = manifest["profiles"][profile]
    inputs = {str(Path(__file__).resolve()): digest(__file__), str(manifest_path.resolve()): MANIFEST_SHA256}
    stored, materialized = set(), set()
    project.mkdir(parents=True)
    for row in manifest["files"]:
        relative, destination = Path(row["path"]), Path(row["materialize"])
        require(not relative.is_absolute() and ".." not in relative.parts
                and not destination.is_absolute() and ".." not in destination.parts
                and row["path"] not in stored and row["materialize"] not in materialized,
                "invalid original dependency project path")
        stored.add(row["path"])
        materialized.add(row["materialize"])
        path = FIXTURE / relative
        require(path.is_file() and not path.is_symlink(), "linked or missing original dependency input")
        content = path.read_bytes()
        require((len(content), hashlib.sha256(content).hexdigest()) == (row["bytes"], row["sha256"]),
                "original dependency project input changed: " + row["path"])
        destination = project / destination
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        inputs[str(path.resolve())] = row["sha256"]
        inputs[str(destination)] = row["sha256"]
    require(stored == {path.relative_to(FIXTURE).as_posix() for path in FIXTURE.rglob("*")
                       if path.is_file() and path != manifest_path}, "dependency fixture inventory changed")
    external = admit_lock(original_lock, (project / "Cargo.lock").read_bytes())
    allowed_package_ids = {source + "#" + name + "@" + version for name, version, source in external}
    env = dict(environment, CARGO_TARGET_DIR=str(target), CARGO_BUILD_JOBS="1", CARGO_INCREMENTAL="0")
    package = "hia-original-" + profile + "-dependencies"
    crate = package.replace("-", "_")
    command = ["cargo", "+1.96.0", "build", "--locked", "-p", package,
               "--lib", "--message-format=json"]
    stdout, stderr = output / "dependencies.stdout", output / "dependencies.stderr"
    observation = {"argv": command, "cwd": str(project), "timeout_seconds": 900, "retries": 0}
    started = time.monotonic()
    try:
        with stdout.open("wb") as so, stderr.open("wb") as se:
            result = subprocess.run(command, cwd=project, env=env, stdout=so, stderr=se, timeout=900)
        observation["returncode"] = result.returncode
    except subprocess.TimeoutExpired:
        observation["timed_out"] = True
        raise
    finally:
        observation["elapsed_seconds"] = time.monotonic() - started
        observation["stdout"] = str(stdout)
        observation["stderr"] = str(stderr)
        (output / "dependency-command.json").write_text(json.dumps(observation, indent=2, sort_keys=True) + "\n")
    require(result.returncode == 0, "frozen original dependency build failed")
    rows = [json.loads(line) for line in stdout.read_bytes().splitlines()]
    require(rows[-1] == {"reason": "build-finished", "success": True},
            "original dependency build lacks its successful terminal record")
    emitted, parents = {name: {} for name in names}, []
    for row in rows:
        if row.get("reason") != "compiler-artifact":
            continue
        name = row["target"]["name"]
        require(name == crate or row["package_id"] in allowed_package_ids,
                "Cargo selected a foreign original dependency package")
        if name == crate:
            require(Path(row["manifest_path"]).resolve() == project / profile / "Cargo.toml"
                    and Path(row["target"]["src_path"]).resolve() == project / profile / "src/lib.rs",
                    "original dependency compilation root differs")
            parents.append(row)
        elif name in names:
            require(row["target"]["kind"] == ["lib"] and row["profile"]["test"] is False,
                    "unexpected original dependency target")
            candidates = [Path(path).resolve() for path in row["filenames"] if path.endswith(".rlib")]
            require(len(candidates) == 1 and candidates[0].parent == target / "debug/deps",
                    "original dependency artifact path differs")
            emitted[name][candidates[0]] = row
    require(len(parents) == 1, "original dependency compilation unit is ambiguous")
    parent_row = parents[0]
    require(parent_row["target"]["kind"] == ["lib"] and parent_row["profile"]["test"] is False,
            "unexpected original dependency compilation root kind")
    metadata = [Path(path).resolve() for path in parent_row["filenames"] if path.endswith(".rmeta")]
    aliases = [Path(path).resolve() for path in parent_row["filenames"] if path.endswith(".rlib")]
    require(len(metadata) == len(aliases) == 1 and metadata[0].parent == target / "debug/deps",
            "original dependency root metadata differs")
    parent = metadata[0].with_suffix(".rlib")
    require(digest(parent) == digest(aliases[0]), "original dependency root alias differs")
    # Reuse the existing unit-fingerprint selector; its default contracts-root
    # behavior and negative controls remain unchanged.
    import cognitive_revision_original
    fingerprint_libraries = cognitive_revision_original.fingerprint_libraries
    selector = Path(cognitive_revision_original.__file__).resolve()
    inputs[str(selector)] = digest(selector)
    libraries, selection = fingerprint_libraries(
        target, parent, names, emitted, parent_row, package_name=package)
    inputs.update(selection)
    inputs.update({str(path): digest(path) for path in (stdout, stderr, metadata[0], aliases[0])})
    for path in sorted((target / "debug/deps").iterdir()):
        require(path.is_file() and not path.is_symlink(), "unexpected original dependency artifact kind")
        inputs[str(path)] = digest(path)
    require(all(digest(path) == expected for path, expected in inputs.items()),
            "original dependency input changed during compilation")
    receipt = {"schema": "codex.hia.original-oracle-dependencies.v1", "passed": True,
               "profile": profile, "command": command, "target": str(target),
               "command_observation": observation,
               "project": str(project), "inputs": inputs,
               "original_lock_sha256": hashlib.sha256(original_lock).hexdigest(),
               "external_packages": list(external.values()), "parent_unit": parent_row,
               "selected_units": {name: emitted[name][path] for name, path in libraries.items()},
               "whole_product_qualified": False, "original_product_sources_changed": False}
    (output / "dependency-receipt.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    return target, libraries, receipt
