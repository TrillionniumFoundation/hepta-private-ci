"""Run the complete compiled Core inventory in an independent source copy.

Nextest's workspace remapping changes runtime working directories while keeping
the actual Cargo build, executable paths, test identities and policies bound.
The authoritative source tree, including its Git directory, remains unchanged.
"""
import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat

import qualification_custody as C

PACKAGE = "codex-core"
EVIDENCE_KEYS = ("source_inventory", "source_physical", "runtime_initial_physical",
                 "configuration", "cargo_metadata", "binaries_metadata",
                 "original_inventory", "relocated_inventory")


def physical_snapshot(root):
    """Include empty directories and physical identity, not access times."""
    rows = []
    for directory, names, files in os.walk(root, followlinks=False):
        names.sort()
        files.sort()
        parent = Path(directory)
        entries = [parent, *(parent / name for name in files)]
        for name in list(names):
            path = parent / name
            if path.is_symlink():
                entries.append(path)
                names.remove(name)
        for path in entries:
            before = path.lstat()
            identity = [before.st_dev, before.st_ino, before.st_mode, before.st_nlink,
                        before.st_uid, before.st_gid, before.st_size,
                        before.st_mtime_ns, before.st_ctime_ns]
            row = {"path": str(path.relative_to(root)), "identity": identity,
                   "xattrs": {key: base64.b64encode(os.getxattr(path, key, follow_symlinks=False)).decode()
                              for key in sorted(os.listxattr(path, follow_symlinks=False))}}
            if stat.S_ISREG(before.st_mode):
                C.require(before.st_nlink == 1, "source file must have independent ownership")
                row.update(kind="file", sha256=C.sha(path))
            elif stat.S_ISLNK(before.st_mode):
                row.update(kind="symlink", target=os.readlink(path))
            else:
                C.require(stat.S_ISDIR(before.st_mode), "unexpected source filesystem entry")
                row["kind"] = "directory"
            after = path.lstat()
            C.require(identity == [after.st_dev, after.st_ino, after.st_mode, after.st_nlink,
                                   after.st_uid, after.st_gid, after.st_size,
                                   after.st_mtime_ns, after.st_ctime_ns],
                      "source changed while its physical identity was read")
            rows.append(row)
    return sorted(rows, key=lambda row: row["path"])


def logical_snapshot(rows):
    return [{"path": row["path"], "kind": row["kind"],
             "mode": stat.S_IMODE(row["identity"][2]), "xattrs": row["xattrs"],
             **({"bytes": row["identity"][6], "sha256": row["sha256"]} if row["kind"] == "file" else {}),
             **({"target": row["target"]} if row["kind"] == "symlink" else {})}
            for row in rows]


def retained_json(run, name, value):
    return C.put(run.output / "reports" / name,
                 (json.dumps(value, sort_keys=True, indent=2) + "\n").encode())


def copy_runtime_source(run, repo, destination, label):
    repo = Path(repo).resolve(strict=True)
    destination = Path(destination)
    C.require(destination.is_absolute() and not destination.exists()
              and destination.parent.resolve(strict=True) == destination.parent
              and not destination.is_relative_to(repo)
              and not repo.is_relative_to(destination), "new independent runtime source required")
    C.require((repo / ".git").is_dir() and not (repo / ".git").is_symlink(),
              "Core runtime copy requires the complete owned Git directory")
    source = C.source_inventory(repo)
    before = physical_snapshot(repo)
    bytes_to_copy = sum(row["identity"][6] for row in before if row["kind"] == "file")
    C.require(shutil.disk_usage(destination.parent).free >= bytes_to_copy + (64 << 20),
              "insufficient space for the independent complete runtime source")
    before_record = retained_json(run, label + "-authoritative-source-before.json", before)
    shutil.copytree(repo, destination, symlinks=True, copy_function=shutil.copy2)
    copied = physical_snapshot(destination)
    C.require(logical_snapshot(copied) == logical_snapshot(before),
              "runtime copy differs from the complete source and Git files")
    source_inodes = {(row["identity"][0], row["identity"][1]) for row in before if row["kind"] == "file"}
    C.require(all((row["identity"][0], row["identity"][1]) not in source_inodes
                  for row in copied if row["kind"] == "file"), "runtime files share source inodes")
    C.require(C.source_inventory(destination) == source, "runtime Git tree or tracked bytes differ")
    C.require(physical_snapshot(repo) == before, "source changed during independent copy")
    return {"source": str(repo), "runtime": str(destination),
            "source_inventory": retained_json(run, label + "-source-inventory.json", source),
            "source_physical": before_record,
            "runtime_initial_physical": retained_json(run, label + "-runtime-initial.json", copied),
            "source_bytes_copied": bytes_to_copy, "tracked_files": len(source["files"])}


def native_arguments(native):
    return ["--features", PACKAGE + "/hia-native"] if native else []


def compare_inventory(original, relocated, source, runtime):
    expected = copy.deepcopy(original)
    C.require(isinstance(expected.get("rust-suites"), dict) and expected["rust-suites"],
              "missing original Core suites")
    source_workspace = Path(source) / "codex-rs"
    runtime_workspace = Path(runtime) / "codex-rs"
    for binary, suite in expected["rust-suites"].items():
        C.require(suite.get("package-name") == PACKAGE and suite.get("binary-id") == binary,
                  "unexpected package in Core runtime inventory")
        cwd = Path(suite.get("cwd", ""))
        C.require(cwd.is_absolute() and cwd.is_relative_to(source_workspace),
                  "compiled Core working directory is outside its source workspace")
        suite["cwd"] = str(runtime_workspace / cwd.relative_to(source_workspace))
    C.require(relocated == expected, "workspace remapping changed more than the test working directories")
    return {"all_inventory_fields_equal_except_cwd": True,
            "test_count": original["test-count"], "binary_count": len(expected["rust-suites"])}


def reuse_arguments(state):
    return ["--cargo-metadata", state["cargo_metadata"]["path"],
            "--binaries-metadata", state["binaries_metadata"]["path"],
            "--workspace-remap", str(Path(state["runtime"]) / "codex-rs")]


def recheck(state, *, run=None, label=None, completed=False):
    C.require(state.get("ready") is True, "runtime source was not admitted")
    for key in EVIDENCE_KEYS:
        value = state[key]
        C.require(C.identity(value["path"]) == value, "runtime evidence changed: " + key)
    source = Path(state["source"])
    runtime = Path(state["runtime"])
    expected_physical = json.loads(Path(state["source_physical"]["path"]).read_bytes())
    expected_source = json.loads(Path(state["source_inventory"]["path"]).read_bytes())
    source_inventory_after = C.source_inventory(source)
    runtime_inventory_after = C.source_inventory(runtime)
    C.require(source_inventory_after == runtime_inventory_after == expected_source,
              "source or runtime tracked fixtures, Git head or tree changed")
    actual_physical = physical_snapshot(source)
    C.require(actual_physical == expected_physical, "authoritative source physical identity changed")
    original = json.loads(Path(state["original_inventory"]["path"]).read_bytes())
    relocated = json.loads(Path(state["relocated_inventory"]["path"]).read_bytes())
    result = compare_inventory(original, relocated, source, runtime)
    result["compiled_ELFs"] = C.verify_preserved(state["preserved"], True)
    result.update(authoritative_source_P9_unchanged=True, runtime_tracked_source_unchanged=True,
                  product_execution_inferred=False)
    if completed:
        C.require(run is not None and label, "completed runtime check requires its evidence destination")
        result["source_after"] = retained_json(run, label + "-authoritative-source-after.json", actual_physical)
        result["runtime_source_after"] = retained_json(run, label + "-runtime-source-after.json", runtime_inventory_after)
        for key in ("source_after", "runtime_source_after"):
            run.summary.setdefault("formal_input_identities", {})[label + "-runtime-" + key] = result[key]
    return result


def prepare_runtime(run, repo, native, config, environment, dependencies, captured, label):
    """Return state, dependencies and the complete relocated custody stage."""
    state = {"ready": False}
    runtime = run.output / "tmp" / (label + "-runtime-source")
    dependencies = (*dependencies, captured)
    def copied(_):
        state.update(copy_runtime_source(run, repo, runtime, label))
        state.update(configuration=C.identity(config), native=native,
                     original_inventory=captured["result"]["inventory"],
                     preserved=captured["result"]["preserved"])
        C.require(state["configuration"] == captured["result"]["configuration"],
                  "runtime copy received a different nextest configuration")
        return {key: value for key, value in state.items() if key != "preserved"}
    copied_stage = run.stage(label + "-runtime-source-copy", depends=dependencies, check=copied)
    dependencies += (copied_stage,)
    common = ["--config-file", str(config), "--profile", "local",
              "--ignore-default-filter", "--run-ignored", "all"]
    def metadata_admission(key):
        def checked(item):
            state[key] = C.identity(item["stdout"])
            data = json.loads(Path(item["stdout"]).read_bytes())
            if key == "cargo_metadata":
                C.require(data.get("workspace_root") == str(repo / "codex-rs")
                          and data.get("target_directory") == environment["CARGO_TARGET_DIR"],
                          "Cargo metadata is not from the current source and target")
            else:
                C.require(data.get("rust-build-meta") == json.loads(
                    Path(state["original_inventory"]["path"]).read_bytes())["rust-build-meta"],
                    "binary metadata differs from the retained compiled build")
            return state[key]
        return checked
    binaries = run.stage(label + "-runtime-binaries-metadata",
        ["cargo", "nextest", "list", "--locked", "-p", PACKAGE, *common,
         "--message-format", "json", "--list-type", "binaries-only", *native_arguments(native)],
        cwd=repo / "codex-rs", env=environment, depends=dependencies,
        check=metadata_admission("binaries_metadata"))
    dependencies += (binaries,)
    metadata = run.stage(label + "-runtime-cargo-metadata",
        ["cargo", "metadata", "--locked", "--format-version", "1", *native_arguments(native)],
        cwd=repo / "codex-rs", env=environment, depends=dependencies,
        check=metadata_admission("cargo_metadata"))
    dependencies += (metadata,)
    reuse = (reuse_arguments(state) if all(stage["status"] == "passed" for stage in dependencies)
             else [])
    def admitted(item):
        original = json.loads(Path(state["original_inventory"]["path"]).read_bytes())
        relocated, ids = C.inventory_rows(Path(item["stdout"]), PACKAGE)
        proof = compare_inventory(original, relocated, repo, runtime)
        C.require(ids == captured["result"]["compiled_test_ids"], "complete Core identities changed")
        state["relocated_inventory"] = C.identity(item["stdout"])
        state["ready"] = True
        try:
            checked = recheck(state)
        except BaseException:
            state["ready"] = False
            raise
        bound = run.summary.setdefault("formal_input_identities", {})
        for key in EVIDENCE_KEYS:
            bound[label + "-runtime-" + key] = state[key]
        return {**captured["result"], "inventory": state["relocated_inventory"],
                "runtime_workspace": {**proof, **checked, "path": str(runtime),
                    "source": str(repo), "native": native,
                    "evidence": {key: state[key] for key in EVIDENCE_KEYS},
                    "metadata_commands": {"binaries": binaries["command"], "cargo": metadata["command"]}}}
    relocated = run.stage(label + "-runtime-compiled-custody",
        ["cargo", "nextest", "list", *reuse, *common, "--message-format", "json"],
        cwd=repo / "codex-rs", env=environment, depends=dependencies, check=admitted)
    return state, (*dependencies, relocated), relocated


def execution_command(original, state):
    C.require(state.get("ready") is True, "runtime workspace unavailable for execution")
    original = list(original)
    prefix = ["just", "test", "-p", PACKAGE, "--locked"]
    C.require(original[:len(prefix)] == prefix, "unexpected Core build command")
    remaining = original[len(prefix):]
    features = native_arguments(state["native"])
    if features:
        matches = [i for i in range(len(remaining)) if remaining[i:i + len(features)] == features]
        C.require(len(matches) == 1, "native Core features changed")
        i = matches[0]
        remaining = remaining[:i] + remaining[i + len(features):]
    policy = ["--config-file", state["configuration"]["path"], "--profile", "local",
              "--ignore-default-filter", "--no-tests", "fail", "--retries", "0",
              "--run-ignored", "all"]
    C.require(remaining in (policy, [*policy, "--test-threads", "2"]),
              "Core execution policy changed during workspace transport")
    return ["just", "test", *reuse_arguments(state), *remaining]


def replay_runtime(root, label, current, post):
    """Recompute workspace evidence from exported originals, not summary flags.

    The existing consumer custody replayer retains responsibility for preserved
    test ELF files. Here their full inventory and unchanged target paths are
    checked along with both source snapshots and the complete runtime copy.
    """
    C.require(current.get("status") == post.get("status") == "passed",
              "runtime workspace stages did not both pass")
    result = current["result"]
    workspace = result["runtime_workspace"]
    evidence = workspace["evidence"]
    C.require(set(evidence) == set(EVIDENCE_KEYS), "runtime evidence inventory is incomplete")
    C.require(current["name"] == label + "-runtime-compiled-custody"
              and type(workspace["native"]) is bool
              and label.startswith("native-" if workspace["native"] else "default-"),
              "unexpected runtime inventory stage or feature mode")
    remote_output = Path(evidence["relocated_inventory"]["path"]).parent.parent
    C.require(Path(evidence["relocated_inventory"]["path"]) ==
              remote_output / "logs" / (label + "-runtime-compiled-custody.stdout"),
              "unexpected runtime inventory evidence path")
    for key, suffix in (("source_after", "-authoritative-source-after.json"),
                        ("runtime_source_after", "-runtime-source-after.json")):
        C.require(Path(post["result"][key]["path"]) == remote_output / "reports" / (label + suffix),
                  "unexpected completed runtime evidence path")
    root = Path(root).resolve(strict=True)
    def read(record):
        path = Path(record["path"])
        C.require(path.is_absolute() and ".." not in path.parts and path.is_relative_to(remote_output),
                  "runtime replay evidence is outside the retained run")
        local = root / path.relative_to(remote_output)
        C.require(local.resolve(strict=True).is_relative_to(root) and not local.is_symlink(),
                  "runtime replay evidence escaped its local root")
        raw = local.read_bytes()
        C.require(len(raw) == record["bytes"] and hashlib.sha256(raw).hexdigest() == record["sha256"],
                  "runtime replay evidence bytes changed")
        return raw
    raw = {key: read(record) for key, record in evidence.items()}
    before = json.loads(raw["source_physical"])
    after = json.loads(read(post["result"]["source_after"]))
    copied = json.loads(raw["runtime_initial_physical"])
    C.require(before and before == after, "original full source physical snapshot changed")
    for rows in (before, copied):
        C.require(isinstance(rows, list) and len(rows) == len({row["path"] for row in rows})
                  and rows == sorted(rows, key=lambda row: row["path"])
                  and any(row["path"] == "." for row in rows)
                  and all(len(row["identity"]) == 9 for row in rows),
                  "incomplete or duplicate full physical snapshot")
    C.require(logical_snapshot(before) == logical_snapshot(copied),
              "initial complete runtime source or Git copy differs")
    original_inodes = {(row["identity"][0], row["identity"][1]) for row in before if row["kind"] == "file"}
    C.require(all(row["identity"][3] == 1 and (row["identity"][0], row["identity"][1]) not in original_inodes
                  for row in copied if row["kind"] == "file"), "runtime copy shares original file ownership")
    source_inventory = json.loads(raw["source_inventory"])
    runtime_after = json.loads(read(post["result"]["runtime_source_after"]))
    C.require(runtime_after == source_inventory, "runtime tracked fixtures or Git identity changed")
    physical = {row["path"]: row for row in before}
    names = [row["path"] for row in source_inventory["files"]]
    C.require(names and len(names) == len(set(names)), "source inventory has missing or duplicate names")
    for row in source_inventory["files"]:
        actual = physical[row["path"]]
        if actual["kind"] == "symlink":
            data = actual["target"].encode()
            mode, size, digest = "120000", len(data), hashlib.sha256(data).hexdigest()
        else:
            C.require(actual["kind"] == "file" and actual["identity"][3] == 1, "invalid original tracked file")
            mode = "100755" if actual["identity"][2] & 0o111 else "100644"
            size, digest = actual["identity"][6], actual["sha256"]
        C.require((row["mode"], row["bytes"], row["sha256"]) == (mode, size, digest),
                  "tracked source inventory differs from complete physical evidence")
    original = json.loads(raw["original_inventory"])
    relocated = json.loads(raw["relocated_inventory"])
    proof = compare_inventory(original, relocated, workspace["source"], workspace["path"])
    ids = sorted([binary, name] for binary, suite in relocated["rust-suites"].items()
                 for name in suite["testcases"])
    C.require(len(ids) == len(set(map(tuple, ids))) == relocated["test-count"]
              and ids == result["compiled_test_ids"] and result["inventory"] == evidence["relocated_inventory"]
              and result["configuration"] == evidence["configuration"]
              and result["preserved"]["inventory"] == evidence["original_inventory"],
              "relocated inventory lost its complete original custody binding")
    cargo = json.loads(raw["cargo_metadata"])
    binaries = json.loads(raw["binaries_metadata"])
    C.require(cargo["workspace_root"] == str(Path(workspace["source"]) / "codex-rs")
              and cargo["target_directory"] == original["rust-build-meta"]["target-directory"]
              and binaries["rust-build-meta"] == original["rust-build-meta"],
              "runtime build metadata changed source or target identity")
    common = ["--config-file", evidence["configuration"]["path"], "--profile", "local",
              "--ignore-default-filter", "--run-ignored", "all"]
    expected_commands = {"binaries": ["cargo", "nextest", "list", "--locked", "-p", PACKAGE, *common,
                                      "--message-format", "json", "--list-type", "binaries-only", *native_arguments(workspace["native"])],
                         "cargo": ["cargo", "metadata", "--locked", "--format-version", "1", *native_arguments(workspace["native"])]}
    state = {**evidence, "runtime": workspace["path"]}
    C.require(workspace["metadata_commands"] == expected_commands
              and current["command"] == ["cargo", "nextest", "list", *reuse_arguments(state), *common, "--message-format", "json"],
              "runtime metadata transport commands or native features changed")
    return {**proof, "source_P9_read_back_equal": True, "complete_independent_copy_read_back_equal": True,
            "metadata_and_commands_read_back": True, "tracked_source_count": len(names),
            "runtime_workspace_replayed": True, "product_execution_inferred": False}
