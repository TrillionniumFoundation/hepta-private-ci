"""Select frozen consumer libraries from their completed Cargo build's events.

The shared target can contain other versions, features and source packages.
Only this invocation's exact locked package, target and feature tuple is a
candidate. Cargo's fresh artifacts remain valid; unrelated files on disk do not.
"""

import hashlib
import json
from pathlib import Path
import tomllib


REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"
LIBRARIES = {
    "sha2": ("sha2", "frozen-types/Cargo.toml", ["default", "std"]),
    "serde_json": ("serde_json", "Cargo.toml", ["default", "std"]),
    "codex_hepta_types": ("codex-hepta-types", "Cargo.toml", ["default"]),
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def read_input(path, inputs):
    path = Path(path).resolve(strict=True)
    require(path.is_file(), "Cargo artifact input is not a regular file")
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    require(inputs.setdefault(str(path), digest) == digest,
            "Cargo artifact input changed: " + str(path))
    return raw


def select_libraries(build, original, dependencies, names, inputs, ambiguity):
    """Return only libraries emitted for the exact frozen source build."""
    read_input(Path(__file__), inputs)
    original = Path(original).resolve(strict=True)
    dependencies = Path(dependencies).resolve(strict=True)
    argv = build["argv"]
    require(build["exit_code"] == 0 and argv[1:3] == ["build", "--locked"]
            and argv.count("--message-format=json-render-diagnostics") == 1,
            "frozen Cargo artifact selection requires the successful JSON build")
    require(argv.count("--manifest-path") == 1 and argv.count("--target-dir") == 1
            and Path(argv[argv.index("--manifest-path") + 1]).resolve(strict=True)
            == original / "Cargo.toml"
            and Path(argv[argv.index("--target-dir") + 1]).resolve(strict=True)
            == dependencies.parent.parent,
            "Cargo artifact command belongs to another consumer or target")
    events, finished = [], 0
    for line in read_input(build["stdout"], inputs).splitlines():
        # Cargo does not control arbitrary text printed by a procedural macro.
        if not line.startswith(b"{"):
            continue
        event = json.loads(line)
        require(isinstance(event, dict) and finished == 0,
                "invalid Cargo event or event after build-finished")
        if event.get("reason") == "build-finished":
            require(event.get("success") is True, "Cargo JSON build did not succeed")
            finished += 1
        elif event.get("reason") == "compiler-artifact":
            events.append(event)
    require(finished == 1, "Cargo artifact stream has no unique successful completion")
    lock = tomllib.loads(read_input(original / "Cargo.lock", inputs).decode())
    result = {}
    for name in names:
        package_name, owner, features = LIBRARIES[name]
        owner = original / owner
        manifest = tomllib.loads(read_input(owner, inputs).decode())
        dependency = manifest["dependencies"][package_name]
        local_manifest = None
        if name == "codex_hepta_types":
            require(dependency == {"path": "frozen-types"},
                    "frozen primitive dependency source/features changed")
            local_manifest = original / "frozen-types/Cargo.toml"
            local = tomllib.loads(read_input(local_manifest, inputs).decode())
            require(local["package"]["name"] == package_name
                    and local["features"] == {"default": [], "hia-native": []},
                    "frozen primitive package/features changed")
            version = local["package"]["version"]
            source = "path+" + local_manifest.parent.as_uri()
            package_ids = {source + "#" + package_name + "@" + version,
                           source + "#" + version}
        else:
            require(isinstance(dependency, str) and dependency.startswith("="),
                    "consumer registry dependency must keep its exact frozen version")
            version = dependency[1:]
            source = REGISTRY
            package_ids = {source + "#" + package_name + "@" + version}
        locked = [row for row in lock["package"]
                  if row["name"] == package_name and row["version"] == version
                  and row.get("source") == (REGISTRY if local_manifest is None else None)]
        require(len(locked) == 1, "frozen Cargo package identity is absent or ambiguous")
        matches = [event for event in events
                   if event.get("package_id") in package_ids
                   and event.get("target", {}).get("name") == name
                   and sorted(event.get("features", [])) == features]
        require(len(matches) == 1, ambiguity.format(name=name))
        event = matches[0]
        target = event["target"]
        require(target.get("kind") == ["lib"] and target.get("crate_types") == ["lib"]
                and event.get("profile", {}).get("test") is False
                and type(event.get("fresh")) is bool,
                "frozen Cargo artifact is not the requested non-test library")
        manifest_path = Path(event["manifest_path"])
        require(manifest_path.is_absolute(), "Cargo artifact manifest must be absolute")
        manifest_path = manifest_path.resolve(strict=True)
        require(local_manifest is None or manifest_path == local_manifest,
                "Cargo artifact uses another frozen primitive source")
        actual = tomllib.loads(read_input(manifest_path, inputs).decode())
        require(actual["package"]["name"] == package_name
                and actual["package"]["version"] == version,
                "Cargo artifact manifest does not match the locked package")
        lib = actual.get("lib", {})
        source_path = Path(target["src_path"])
        require(source_path.is_absolute()
                and source_path.resolve(strict=True)
                == (manifest_path.parent / lib.get("path", "src/lib.rs")).resolve(strict=True)
                and lib.get("name", package_name.replace("-", "_")) == name,
                "Cargo artifact target does not match its package source")
        read_input(source_path, inputs)
        filenames = event.get("filenames")
        require(isinstance(filenames, list)
                and all(isinstance(value, str) for value in filenames),
                "Cargo artifact filenames are invalid")
        candidates = [Path(value) for value in filenames if Path(value).suffix == ".rlib"]
        require(len(candidates) == 1, ambiguity.format(name=name))
        library = candidates[0]
        require(library.is_absolute() and library.resolve(strict=True).parent == dependencies
                and library.name.startswith("lib" + name + "-"),
                "Cargo library is outside this build's dependency directory")
        library = library.resolve(strict=True)
        raw = read_input(library, inputs)
        require(raw.startswith(b"!<arch>\n"), "Cargo library is not an rlib archive")
        selection = {"event": event, "locked_package": locked[0],
                     "dependency_manifest": str(owner), "path": str(library),
                     "bytes": len(raw), "sha256": inputs[str(library)]}
        previous = build.setdefault("selected_libraries", {}).setdefault(name, selection)
        require(previous == selection, "Cargo library selection changed")
        result[name] = library
    return result
