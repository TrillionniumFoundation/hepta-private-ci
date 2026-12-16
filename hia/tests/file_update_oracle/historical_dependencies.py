"""Capture an immutable historical owner's real, separate Cargo graph.

Callers must separately qualify old/current/native public behavior. Ordinary
default capture claims no arithmetic policy qualification. Explicit mode 0 or 1
also requires actual Cargo profile and unchanged-argv arithmetic observations.
"""

import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import subprocess
import tarfile
import tomllib

from . import cargo, identity


ORIGINALS = {
    "a2014bc6bfa1c1c9957edb3f14f8ae7d9ddcc095": "475a24b1d0e96520327767e618b7e69c7fbe9b4a",
    "aeb88f596b83186456caac577080bcb2f253ad32": "29386bcac408706d83ee0aa2a51107bb115a1295",
}
WORKSPACE_SHA = "344073ad2f842700540b6b76a412740dbca7453c9303c94cc1ab60979665e1b7"
LOCK_SHA = "70e7aaa26f47946700fd8d2bc8dfdcbd9458fbf56891826a32b168cd24fbc955"
OWNER_MANIFEST_SHA = "aed216791ef6c3e37a9201da476355a7c7f3e1614c6ac799f62ce45ecbe9611a"

WINDOWS_PACKAGE = "registry+https://github.com/rust-lang/crates.io-index#windows_x86_64_gnu@0.52.6"

# Only observe argv and then exec the exact compiler. No flags, source, output,
# feature selection or environment are rewritten by this observer.
RUSTC_OBSERVER = r'''#!/usr/bin/python3
import fcntl, json, os, sys
record = {"compiler": sys.argv[1], "argv": sys.argv[2:], "cwd": os.getcwd(),
          "environment": {name: os.environ.get(name) for name in
                          ("CARGO_CRATE_NAME", "CARGO_MANIFEST_DIR", "CARGO_PKG_NAME", "CARGO_PKG_VERSION")}}
data = (json.dumps(record, sort_keys=True) + "\n").encode()
fd = os.open(os.environ["HIA_HISTORICAL_RUSTC_OBSERVATIONS"], os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW)
try:
    fcntl.flock(fd, fcntl.LOCK_EX)
    while data:
        written = os.write(fd, data)
        if written <= 0:
            raise OSError("rustc observation write made no progress")
        data = data[written:]
finally:
    os.close(fd)
os.execv(sys.argv[1], sys.argv[1:])
'''


def require(condition, message):
    if not condition:
        raise RuntimeError("historical dependency capture: " + message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def record(path):
    path = Path(path)
    require(path.resolve(strict=True) == path, "noncanonical input: " + str(path))
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode), "nonregular input: " + str(path))
        value = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
        after = os.fstat(stream.fileno())
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")
    require(all(getattr(before, name) == getattr(after, name) for name in fields),
            "input changed during capture: " + str(path))
    named = path.lstat()
    require(all(getattr(after, name) == getattr(named, name) for name in fields),
            "input name changed during capture: " + str(path))
    return {"path": str(path), "bytes": before.st_size, "sha256": value.hexdigest(),
            "mode": stat.S_IMODE(before.st_mode), "device": before.st_dev, "inode": before.st_ino,
            "links": before.st_nlink, "mtime_ns": before.st_mtime_ns, "ctime_ns": before.st_ctime_ns}


def recheck_records(rows):
    for row in rows:
        require(record(row["path"]) == row, "input changed after use: " + row["path"])


def write_new(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
    return record(path)


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args],
                                   env={**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1"},
                                   timeout=60)


def source(root):
    head, tree = git(root, "rev-parse", "HEAD", "HEAD^{tree}").decode().splitlines()
    require(ORIGINALS.get(head) == tree, "original is not either exact pinned publication")
    require(not git(root, "status", "--porcelain=v1", "--untracked-files=all"), "original checkout is not clean")
    raw_commit = git(root, "cat-file", "commit", head)
    require(hashlib.sha1(b"commit " + str(len(raw_commit)).encode() + b"\0" + raw_commit).hexdigest() == head
            and raw_commit.splitlines()[0] == ("tree " + tree).encode(), "raw original commit differs")
    rows = []
    for entry in filter(None, git(root, "ls-tree", "-rz", "--full-tree", "HEAD").split(b"\0")):
        metadata, name = entry.split(b"\t", 1)
        mode, kind, blob = metadata.decode().split()
        require(kind == "blob" and mode in ("100644", "100755", "120000"), "unsupported original source entry")
        relative = os.fsdecode(name)
        path = root / relative
        if mode == "120000":
            before = path.lstat()
            require(stat.S_ISLNK(before.st_mode), "original Git symlink changed")
            data = os.fsencode(os.readlink(path))
            after = path.lstat()
            require((before.st_dev, before.st_ino, before.st_mtime_ns, before.st_ctime_ns)
                    == (after.st_dev, after.st_ino, after.st_mtime_ns, after.st_ctime_ns), "original symlink changed during read")
            bound = {"path": str(path), "bytes": len(data), "sha256": digest(data),
                     "device": before.st_dev, "inode": before.st_ino, "mtime_ns": before.st_mtime_ns,
                     "ctime_ns": before.st_ctime_ns, "symlink_text": os.fsdecode(data)}
        else:
            bound = record(path)
            require(bound["mode"] == (0o755 if mode == "100755" else 0o644), "original mode differs from Git")
            data = path.read_bytes()
            require(digest(data) == bound["sha256"], "original bytes changed during Git validation")
        require(hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest() == blob,
                "original physical bytes differ from complete Git tree: " + relative)
        rows.append({"relative_path": relative, "git_mode": mode, "git_blob": blob, **bound})
    return {"root": str(root), "head": head, "tree": tree, "raw_commit_sha256": digest(raw_commit), "files": rows}


def default_environment(environment, target):
    child = dict(environment)
    for name in list(child):
        if name in ("RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER", "CARGO_FEATURE_HIA_NATIVE") or name.startswith("CODEX_HIA_"):
            child.pop(name)
    # Unreviewed injected rustc flags could enable cfgs independently of Cargo's
    # feature receipt. Normal build-profile and job-count settings are retained.
    require(not child.get("RUSTFLAGS") and not child.get("CARGO_ENCODED_RUSTFLAGS"),
            "external Rust flags need a separately admitted historical configuration")
    child.update(CARGO_TARGET_DIR=str(target), CARGO_INCREMENTAL="0",
                 CARGO_PROFILE_DEV_DEBUG="0", CARGO_PROFILE_TEST_DEBUG="0", PYTHONDONTWRITEBYTECODE="1")
    return child


def options(argv, name):
    values = []
    for index, word in enumerate(argv):
        if word == name:
            require(index + 1 < len(argv), "missing rustc option value")
            values.append(argv[index + 1])
    return values


def independent_stage(graph):
    """Keep the original admitted graph's names, but separate every stage inode."""
    for item in graph["files"].values():
        destination = Path(item["path"])
        temporary = destination.with_name(destination.name + ".independent-copy")
        with Path(item["source"]).open("rb") as reader, temporary.open("xb") as writer:
            shutil.copyfileobj(reader, writer, length=1024 * 1024)
        temporary.chmod(stat.S_IMODE(Path(item["source"]).stat().st_mode))
        require(identity.sha(temporary) == item["sha256"], "independent artifact copy differs")
        os.replace(temporary, destination)
        require(destination.stat().st_nlink == 1, "stage still aliases a mutable Cargo artifact")
    cargo.verify_graph(graph)


def fingerprint_inputs(graph, packages):
    rows = []
    for unit in graph["units"]:
        primary = next(name for name in unit["files"] if Path(name).suffix in {".rlib", ".so"})
        source_path = Path(graph["files"][primary]["source"])
        suffix = source_path.stem.rsplit("-", 1)[-1]
        package = packages[unit["package_id"]]
        path = source_path.parent.parent / ".fingerprint" / (package["name"] + "-" + suffix) / (
            "lib-" + unit["target"]["name"] + ".json")
        bound = record(path)
        require(bound["sha256"] == unit["fingerprint_sha256"], "actual Cargo unit fingerprint changed")
        rows.append(bound)
    return rows


def registry_search_inputs(messages, packages, original, target):
    """Bind the exact Windows import-library package also declared on Linux."""
    result = {}
    locked = tomllib.loads((original / "codex-rs/Cargo.lock").read_text())["package"]
    for message in messages:
        if message.get("reason") != "build-script-executed":
            continue
        for value in message.get("linked_paths", []):
            kind, separator, name = value.partition("=")
            require(separator and kind == "native", "unadmitted historical native search kind")
            root = Path(name).resolve(strict=True)
            if root.is_relative_to(target):
                continue
            require(message["package_id"] == WINDOWS_PACKAGE and message["linked_libs"] == [],
                    "unreviewed external native search declaration")
            package = packages[WINDOWS_PACKAGE]
            require((package["name"], package["version"], package["source"])
                    == ("windows_x86_64_gnu", "0.52.6", "registry+https://github.com/rust-lang/crates.io-index"),
                    "external package identity differs")
            manifest = Path(package["manifest_path"]).resolve(strict=True)
            package_root = manifest.parent
            require(package_root.name == "windows_x86_64_gnu-0.52.6" and package_root.parent.parent.name == "src"
                    and root == package_root / "lib", "external root is not the exact metadata package lib directory")
            locks = [row for row in locked if (row["name"], row["version"], row.get("source"))
                     == (package["name"], package["version"], package["source"])]
            require(len(locks) == 1, "external package lacks one exact old-lock checksum")
            archive = package_root.parents[2] / "cache" / package_root.parent.name / (package_root.name + ".crate")
            archive_record = record(archive)
            archive_bytes = archive.read_bytes()
            require(archive_record["sha256"] == locks[0]["checksum"] == digest(archive_bytes),
                    "complete registry archive differs from the immutable old lock")
            bindings, library_members, directories = [archive_record], {}, set()
            with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as stream:
                seen = set()
                for member in stream:
                    path = PurePosixPath(member.name)
                    require(path.parts and path.parts[0] == package_root.name and not path.is_absolute()
                            and ".." not in path.parts and "." not in path.parts and member.name not in seen,
                            "invalid registry archive member")
                    seen.add(member.name)
                    relative = PurePosixPath(*path.parts[1:])
                    if member.isdir():
                        continue
                    require(member.isfile(), "registry source archive contains an alias")
                    actual = record(package_root / str(relative))
                    content = stream.extractfile(member).read()
                    require((actual["bytes"], actual["sha256"]) == (member.size, digest(content)),
                            "unpacked registry source differs from exact crate archive")
                    bindings.append(actual)
                    if relative.parts and relative.parts[0] == "lib":
                        library_relative = str(PurePosixPath(*relative.parts[1:]))
                        require(library_relative not in library_members, "duplicate registry library member")
                        library_members[library_relative] = {"bytes": member.size, "sha256": actual["sha256"]}
                        for parent in PurePosixPath(library_relative).parents:
                            if str(parent) != ".":
                                directories.add(str(parent))
            require(library_members, "registry package has no bound import libraries")
            result[str(root)] = {"package_id": WINDOWS_PACKAGE, "crate_checksum": locks[0]["checksum"],
                                 "archive": archive_record, "input_bindings": bindings,
                                 "members": library_members, "directories": sorted(directories),
                                 "windows_execution_qualified": False}
    return result


def native_search_inputs(graph, target, registry_inputs):
    result = {}
    for value in graph["native_paths"]:
        kind, separator, name = value.partition("=")
        require(separator and kind == "native", "unadmitted historical native search kind")
        root = Path(name).resolve(strict=True)
        require(root.is_dir() and (root.is_relative_to(target) or str(root) in registry_inputs),
                "native search root escaped the historical target or exact bound registry package")
        rows, directories = [], []
        for parent, children, files in os.walk(root, followlinks=False):
            children.sort()
            for child in children:
                path = Path(parent) / child
                require(not path.is_symlink(), "native search directory contains a symlink")
                directories.append(str(path.relative_to(root)))
            for filename in sorted(files):
                rows.append(record(Path(parent) / filename))
        if str(root) in registry_inputs:
            expected = registry_inputs[str(root)]
            require({str(Path(row["path"]).relative_to(root)): {key: row[key] for key in ("bytes", "sha256")}
                     for row in rows} == expected["members"] and sorted(directories) == expected["directories"],
                    "complete registry library directory differs from the exact crate archive")
        result[value] = {"directories": directories, "files": rows}
    return result


def owner_invocations(path, original, rustc, graph, packages, owner):
    observations = [json.loads(line) for line in path.read_text().splitlines()]
    selected = []
    files = {item["source"]: item for item in graph["files"].values()}
    for observation in observations:
        require(Path(observation["compiler"]).resolve(strict=True) == rustc, "compiler observer received another compiler")
        argv = observation["argv"]
        if options(argv, "--crate-name") != ["codex_apply_patch"]:
            continue
        require(Path(observation["cwd"]) == original / "codex-rs", "original owner rustc cwd differs")
        require([word for word in argv if word.endswith(".rs")] == ["apply-patch/src/lib.rs"],
                "actual original owner Rust source entry differs")
        require('feature="hia-native"' not in options(argv, "--cfg"), "historical default owner enabled native dispatch")
        externs = {}
        for value in options(argv, "--extern"):
            name, separator, filename = value.partition("=")
            require(separator and name not in externs and filename in files, "actual owner extern is absent from complete Cargo graph")
            item = files[filename]
            package = packages[item["package_id"]]
            require(name in graph["direct"] and package["id"] == graph["direct"][name]["unit"]["package_id"],
                    "selected original extern package differs")
            externs[name] = {"selected": record(filename), "stage_path": item["path"],
                             "package_id": item["package_id"], "name": package["name"], "version": package["version"]}
        selected.append({**observation, "extern_inputs": externs, "test": "--test" in argv})
    libraries = [row for row in selected if not row["test"] and options(row["argv"], "--crate-type") == ["lib"]]
    require(len(libraries) == 1, "expected one actual historical default owner library invocation")
    expected = {dep["rename"] or dep["name"] for dep in owner["dependencies"] if dep["kind"] is None and not dep["optional"]}
    require(set(libraries[0]["extern_inputs"]) == {name.replace("-", "_") for name in expected},
            "actual original owner's normal extern inventory differs")
    owner_name = Path(graph["direct"]["codex_apply_patch"]["path"]).name
    owner_source = Path(graph["files"][owner_name]["source"])
    require(options(libraries[0]["argv"], "--out-dir") == [str(owner_source.parent)]
            and "extra-filename=-" + owner_source.stem.rsplit("-", 1)[1] in options(libraries[0]["argv"], "-C"),
            "actual original rustc invocation does not name the admitted owner artifact")
    return {"all_observations": record(path), "owner_invocations": selected,
            "owner_library_rustc_argv": libraries[0]["argv"], "owner_library_invocation": libraries[0]}


def capture(original, producer, rustc, target, output, env, *, policy_mode=None):
    """Build the exact old graph in a new target; return graph/packages/receipt."""
    original, producer, rustc = (Path(value).resolve(strict=True) for value in (original, producer, rustc))
    require(policy_mode is None or type(policy_mode) is int and policy_mode in (0, 1),
            "unknown historical arithmetic policy")
    target, output = Path(target).absolute(), Path(output).absolute()
    for path in (target, output):
        require(path.resolve(strict=False) == path and not path.exists(), "target and output must be new, canonical paths")
        require(all(not path.is_relative_to(root) and not root.is_relative_to(path) for root in (original, producer)),
                "historical construction overlaps a source checkout")
    require(not target.is_relative_to(output) and not output.is_relative_to(target), "target and receipt directory must be separate")
    original_before = source(original)
    producer_before = identity.clean_identity(producer)
    for relative, expected in (("codex-rs/Cargo.toml", WORKSPACE_SHA), ("codex-rs/Cargo.lock", LOCK_SHA),
                               ("codex-rs/apply-patch/Cargo.toml", OWNER_MANIFEST_SHA)):
        require(identity.sha(original / relative) == expected, "complete original declaration differs: " + relative)
    code = [record(Path(module.__file__).resolve(strict=True)) for module in (cargo, identity)]
    require(Path(cargo.__file__).resolve() == producer / "hia/tests/file_update_oracle/cargo.py"
            and Path(identity.__file__).resolve() == producer / "hia/tests/file_update_oracle/identity.py",
            "shared Cargo helpers are not from the declared producer")
    code.append(record(Path(__file__).resolve(strict=True)))
    environment = default_environment(env, target)
    output.mkdir(parents=True)
    prepared_policy = None
    if policy_mode is not None:
        from . import historical_policy
        code.append(record(Path(historical_policy.__file__).resolve(strict=True)))
        prepared_policy = historical_policy.prepare(producer, output, policy_mode)
    target.parent.mkdir(parents=True, exist_ok=True)
    commands_dir = output / "commands"
    commands_dir.mkdir()
    commands = cargo.Commands(commands_dir)
    source_record = write_new(output / "SOURCE_BEFORE.json", original_before)
    # The shared compiler() reads os.environ. Use the same fixed identity checks
    # with the explicit scrubbed environment, without mutating the caller's global
    # current-policy environment or accidentally admitting its native wrapper.
    real_cargo = rustc.with_name("cargo")
    require(identity.sha(rustc) == identity.RUSTC_SHA256, "fixed historical rustc changed")
    version = commands.run("rustc-version", [rustc, "-vV"], cwd=original, env=environment).read_text()
    require("commit-hash: " + identity.RUSTC_COMMIT in version and "host: x86_64-unknown-linux-gnu" in version,
            "historical compiler commit or host differs")
    cargo_version = commands.run("cargo-version", [real_cargo, "--version"], cwd=original, env=environment).read_text()
    require(cargo_version.startswith("cargo 1.96.1 "), "historical Cargo is not the fixed toolchain")
    compiler = {"rustc_sha256": identity.sha(rustc), "rustc_version": version,
                "cargo_sha256": identity.sha(real_cargo), "cargo_version": cargo_version, "policy_wrapper": None}
    historical = dict(environment)
    historical.update(RUSTC=str(rustc), RUSTUP_TOOLCHAIN="1.96.1")
    historical.setdefault("CARGO_BUILD_JOBS", "1")
    require(identity.sha(rustc) == identity.RUSTC_SHA256, "fixed historical rustc changed")
    compiler_bindings = [record(rustc), record(real_cargo)]
    _, packages, owner, dependencies, metadata = cargo.metadata(real_cargo, original, historical, commands)
    manifest_inputs = [record(Path(row["manifest_path"])) for row in metadata["packages"].values()]
    require(all(row["sha256"] == metadata["packages"][key]["manifest_sha256"]
                for key, row in zip(metadata["packages"], manifest_inputs)), "metadata manifest capture differs")
    metadata_record = write_new(output / "METADATA_INPUTS.json", metadata)
    observer = output / "rustc-observer.py"
    with observer.open("xb") as stream:
        stream.write(RUSTC_OBSERVER.encode())
    observer.chmod(0o755)
    observer_record = record(observer)
    observations = output / "rustc-observations.jsonl"
    observations.touch(exist_ok=False)
    observed_environment = {**historical, "RUSTC_WRAPPER": str(observer), "HIA_HISTORICAL_RUSTC_OBSERVATIONS": str(observations)}
    if policy_mode == 1:
        artifacts_path = commands.run("cargo-default", [real_cargo, "build", "--locked",
            "--no-default-features", "--config", prepared_policy["profile"]["path"],
            "-p", "codex-apply-patch", "--tests", "--message-format=json-render-diagnostics"],
            cwd=original / "codex-rs", env=observed_environment, jsonl=True)
    else:
        artifacts_path = cargo.capture(real_cargo, original, observed_environment, False, commands)
    graph = cargo.admit(artifacts_path, packages, owner, dependencies, target, output / "dependencies",
                        native=False, arithmetic_policy=0 if policy_mode is None else policy_mode)
    independent_stage(graph)
    fingerprints = fingerprint_inputs(graph, packages)
    messages = [json.loads(line) for line in artifacts_path.read_text().splitlines()]
    registry_inputs = registry_search_inputs(messages, packages, original, target)
    native_searches = native_search_inputs(graph, target, registry_inputs)
    all_units = [row for row in messages if row.get("reason") == "compiler-artifact"]
    artifact_inputs = {}
    for unit in all_units:
        require(unit["package_id"] in packages and unit["target"] in packages[unit["package_id"]]["targets"],
                "an actual compiler unit is outside original metadata")
        for filename in unit["filenames"]:
            path = Path(filename).resolve(strict=True)
            require(path.is_relative_to(target), "actual Cargo artifact escaped the historical target")
            artifact_inputs[str(path)] = record(path)
    observed = owner_invocations(observations, original, rustc, graph, packages, owner)
    policy_receipt = None
    if prepared_policy is not None:
        policy_receipt = historical_policy.qualify(producer, rustc, graph, packages, observed,
                                                  output, prepared_policy)
    graph_record = write_new(output / "GRAPH.json", graph)
    unit_record = write_new(output / "COMPILER_UNITS.json", {"units": all_units,
                             "build_scripts": [row for row in messages if row.get("reason") == "build-script-executed"],
                             "artifacts": artifact_inputs, "rustc": observed})
    protected = [*code, *compiler_bindings, *manifest_inputs, *artifact_inputs.values(), *fingerprints, observer_record,
                 source_record, metadata_record, graph_record, unit_record, observed["all_observations"]]
    protected.extend(record(item["path"]) for item in graph["files"].values())
    protected.extend(row for search in native_searches.values() for row in search["files"])
    protected.extend(row for package in registry_inputs.values() for row in package["input_bindings"])
    for command in commands.records:
        protected.extend(record(command[name]) for name in ("stdout", "stderr"))
    commands_record = record(commands_dir / "commands.json")
    protected.append(commands_record)
    recheck_records(protected)
    cargo.verify_graph(graph)
    require(native_search_inputs(graph, target, registry_inputs) == native_searches, "complete native search inventory changed")
    original_after = source(original)
    require(original_after == original_before and identity.clean_identity(producer) == producer_before,
            "original or producer source identity changed during historical construction")
    after_record = write_new(output / "SOURCE_AFTER.json", original_after)
    receipt = {"schema": "codex.hia.complete-historical-default-dependencies.v1", "passed": True,
               "scope": "Actual complete old-lock Cargo graph; public semantic qualification remains separate.",
               "original": {key: original_before[key] for key in ("root", "head", "tree")},
               "producer": producer_before, "producer_root": str(producer),
               "target": str(target), "source_before": source_record,
               "source_after": after_record, "source_file_count": len(original_before["files"]),
               "toolchain": compiler, "compiler_identity_scope": "Fixed rustc executable and full version; exact toolchain Cargo executable and version.",
               "metadata": metadata_record, "actual_graph": graph_record, "actual_units": unit_record,
               "direct_dependencies": sorted(dependencies), "library_unit_count": len(graph["units"]),
               "compiler_unit_count": len(all_units), "library_file_count": len(graph["files"]),
               "native_search_inputs": native_searches, "cargo_unit_fingerprints": fingerprints,
               "registry_search_inputs": registry_inputs,
               "independent_stage": True, "observer": observer_record, "rustc_observation": observed,
               "commands": commands_record, "input_bindings": protected,
               "original_source_and_inputs_unchanged": True, "native_enabled": False,
               "similar_policy_modes_qualified": [] if policy_mode is None else [policy_mode],
               "arithmetic_policy": policy_receipt, "public_observations_qualified": False,
               "mixed_current_externs_used": False, "current_hia_wrapper_removed": True}
    receipt_file = write_new(output / "RECEIPT.json", receipt)
    return {"graph": graph, "packages": packages, "receipt": receipt,
            "receipt_file": receipt_file, "environment": historical}


def recheck(captured):
    """Repeat full byte and source custody after a caller has used the old graph."""
    receipt = captured["receipt"]
    require(record(captured["receipt_file"]["path"]) == captured["receipt_file"], "capture receipt changed")
    require(json.loads(Path(captured["receipt_file"]["path"]).read_bytes()) == receipt,
            "in-memory historical receipt differs from its bound file")
    require(receipt["schema"] == "codex.hia.complete-historical-default-dependencies.v1" and receipt["passed"] is True,
            "historical capture receipt did not complete")
    recheck_records(receipt["input_bindings"])
    require(record(receipt["source_after"]["path"]) == receipt["source_after"], "historical terminal source record changed")
    expected = json.loads(Path(receipt["source_before"]["path"]).read_bytes())
    require(source(Path(receipt["original"]["root"])) == expected, "complete historical source changed after consumers")
    require(digest((json.dumps(captured["graph"], indent=2, sort_keys=True) + "\n").encode())
            == receipt["actual_graph"]["sha256"], "in-memory historical graph differs from its bound record")
    cargo.verify_graph(captured["graph"])
    require(fingerprint_inputs(captured["graph"], captured["packages"]) == receipt["cargo_unit_fingerprints"],
            "actual Cargo unit fingerprints changed after consumers")
    if receipt.get("arithmetic_policy") is not None:
        from . import historical_policy
        historical_policy.recheck(receipt["producer_root"], receipt["arithmetic_policy"])
    require(native_search_inputs(captured["graph"], Path(receipt["target"]), receipt["registry_search_inputs"]) == receipt["native_search_inputs"],
            "complete native search inventory changed after consumers")

