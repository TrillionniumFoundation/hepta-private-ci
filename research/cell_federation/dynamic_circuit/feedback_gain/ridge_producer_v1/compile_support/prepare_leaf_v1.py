"""Create an isolated exact-Git leaf and explicit binary registration; no build."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib

API_COMMIT = "08e013ee3bb077a906c60fa9c4798ada5dadbebc"
WRAPPER_COMMIT = "aa0dbca8513af19d8ca76034e81e71a8abe8548c"
CRATES = ("hepta-neuron", "hepta-types", "hepta-infer-core")
WRAPPER = "research/cell_federation/dynamic_circuit/feedback_gain/ridge_producer_v1/rust/"
SHARED = "research/cell_federation/memory_router_adapter/rust_builder/"
WRAPPER_FILES = ("main.rs", "wire.rs", "encode.rs", "journal.rs", "source.rs", "candidate.rs", "train.rs")
WORKSPACE_SHA = "1b057473fda5d0c4ab14e989ab62915ad4fcba603b662fec0e4002021af051e2"
LOCK_SHA = "34ab09926ec9727da0d5f93da3ede6e151abe9168c48497d140c34ef4515330d"
REGISTRATION = ('\n[[bin]]\nname = "hepta-memory-ridge-producer"\n'
                'path = "../../'+WRAPPER+'main.rs"\n')
EXECUTION_HELPER = "research/cell_federation/dynamic_circuit/feedback_gain/online_head_owner/natural_compile_execution_v1.py"
HELPER_COMMIT = "36c67d771996091d5a9f3251a7ed8774c0dc7408"
HELPER_SHA = "e9fde91a1b129cf45d5f24b7202ef7c8c9f089fc82711bc2e080cb7bec611a75"
MAX_FILES, MAX_TOTAL = 1024, 134217728


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def git(repo, *args):
    result = subprocess.run(["/usr/bin/git", *args], cwd=repo, capture_output=True, check=False)
    require(result.returncode == 0, "git_read_failed:"+result.stderr.decode(errors="replace")[:4096])
    return result.stdout


def validate_templates(repo, workspace_raw, lock_raw):
    require(sha(workspace_raw) == WORKSPACE_SHA and sha(lock_raw) == LOCK_SHA,
            "frozen_leaf_templates")
    root_raw = git(repo, "show", API_COMMIT+":codex-rs/Cargo.toml")
    root_lock = git(repo, "show", API_COMMIT+":codex-rs/Cargo.lock")
    leaf, original = tomllib.loads(workspace_raw.decode()), tomllib.loads(root_raw.decode())
    require(set(leaf) == {"workspace", "profile"}
            and set(leaf["workspace"]) == {"members", "resolver", "package", "dependencies", "lints"}
            and set(leaf["workspace"]["members"]) == set(CRATES)
            and len(leaf["workspace"]["members"]) == len(CRATES), "exact_leaf_workspace")
    for key in ("resolver", "package", "lints"):
        require(leaf["workspace"][key] == original["workspace"][key], "original_workspace_field:"+key)
    require(leaf["profile"] == original["profile"], "original_profiles")
    deps = leaf["workspace"]["dependencies"]
    require(set(deps) == {"serde", "serde_json", "sha2", "pretty_assertions"}
            and all(value == original["workspace"]["dependencies"][name]
                    for name, value in deps.items()), "original_dependency_declarations")
    packages = tomllib.loads(root_lock.decode())["package"]
    key = lambda row:(row["name"], row["version"], row.get("source"))
    by_key = {key(row):row for row in packages}
    selected = tomllib.loads(lock_raw.decode())["package"]
    require(len(by_key) == len(packages) and len(selected) == 27, "original_lock_shape")
    for row in selected:
        original_row = by_key[key(row)]
        require(row.get("checksum") == original_row.get("checksum"),
                "original_lock_checksum")
        require("source" in row or row["name"] in {"codex-"+name for name in CRATES},
                "only_original_workspace_packages")
    def resolved_edges(row, universe):
        edges = []
        for dependency in row.get("dependencies", []):
            parts = dependency.split()
            require(1 <= len(parts) <= 3, "locked_dependency_shape")
            name = parts[0]
            version = parts[1] if len(parts) >= 2 and not parts[1].startswith("(") else None
            source = parts[-1][1:-1] if parts[-1].startswith("(") and parts[-1].endswith(")") else None
            matches = [candidate for candidate in universe if candidate["name"] == name
                and (version is None or candidate["version"] == version)
                and (source is None or candidate.get("source") == source)]
            require(len(matches) == 1, "unambiguous_locked_dependency")
            edges.append(key(matches[0]))
        return sorted(edges, key=lambda value:tuple("" if part is None else part for part in value))
    graph, omitted = [], []
    selected_keys = {key(row) for row in selected}
    for row in selected:
        leaf_edges = resolved_edges(row, selected)
        original_edges = resolved_edges(by_key[key(row)], packages)
        projected = [edge for edge in original_edges if edge in selected_keys]
        require(leaf_edges == projected, "same_selected_lock_graph_projection")
        outside = [edge for edge in original_edges if edge not in selected_keys]
        omitted.extend((row["name"], edge[0], edge[1]) for edge in outside)
        graph.append(dict(package=key(row), edges=leaf_edges,
            full_workspace_edges=original_edges, outside_leaf_edges=outside,
            checksum=row.get("checksum")))
    require(set(omitted) == {
        ("crypto-common", "rand_core", "0.6.4"),
        ("digest", "subtle", "2.6.1"),
        ("generic-array", "zeroize", "1.9.1"),
        ("serde_json", "foldhash", "0.2.0"),
        ("serde_json", "indexmap", "2.14.2"),
        ("sha2", "sha2-asm", "0.6.4"),
    } and len(omitted) == 6, "exact_original_outside_leaf_edges")
    return root_raw, root_lock, graph, sorted(omitted)


def prepare(repo, workspace_path, lock_path, destination):
    require(sys.flags.optimize == 0, "prepare_requires_nonoptimized_python")
    require(all(path.is_absolute() for path in (repo, workspace_path, lock_path, destination))
            and not destination.exists(), "absolute_new_leaf_directory")
    workspace_raw, lock_raw = workspace_path.read_bytes(), lock_path.read_bytes()
    original_workspace, original_lock, lock_graph, omitted_edges = validate_templates(repo, workspace_raw, lock_raw)
    destination.mkdir()
    leaf = destination/"leaf"
    write(destination/"ORIGINAL_WORKSPACE.toml", original_workspace)
    write(destination/"ORIGINAL_WORKSPACE.lock", original_lock)
    write(leaf/"codex-rs/Cargo.toml", workspace_raw)
    write(leaf/"codex-rs/Cargo.lock", lock_raw)
    originals, support, wrappers, shared, total = [], [], [], [], 0
    tree = git(repo, "ls-tree", "-r", "-z", API_COMMIT, "--",
               *("codex-rs/"+name for name in CRATES))
    entries = [entry for entry in tree.split(b"\0") if entry]
    require(0 < len(entries) <= MAX_FILES, "bounded_original_crate_tree")
    for entry in entries:
        prefix, raw_path = entry.split(b"\t", 1)
        mode, kind, blob = prefix.decode().split()
        path = raw_path.decode()
        require(kind == "blob" and mode in ("100644", "100755")
                and ".." not in Path(path).parts and not Path(path).is_absolute(),
                "ordinary_original_git_source")
        raw = git(repo, "cat-file", "blob", blob)
        total += len(raw)
        require(total <= MAX_TOTAL, "bounded_original_source_bytes")
        write(leaf/path, raw)
        (leaf/path).chmod(int(mode[-3:], 8))
        originals.append(dict(path=path, bytes=len(raw), sha256=sha(raw),
                              git_blob=blob, commit=API_COMMIT))
    for name in ("rust-toolchain.toml", "rustfmt.toml", "clippy.toml"):
        path = "codex-rs/"+name
        raw = git(repo, "show", API_COMMIT+":"+path)
        write(leaf/path, raw)
        support.append(dict(path=path, bytes=len(raw), sha256=sha(raw), commit=API_COMMIT))
    for prefix, names, collection in (
            (WRAPPER, WRAPPER_FILES, wrappers), (SHARED, ("files.rs", "wire.rs"), shared)):
        for name in names:
            path = prefix+name
            blob = git(repo, "rev-parse", WRAPPER_COMMIT+":"+path).decode().strip()
            raw = git(repo, "cat-file", "blob", blob)
            write(leaf/path, raw)
            collection.append(dict(path=path, bytes=len(raw), sha256=sha(raw),
                                   git_blob=blob, commit=WRAPPER_COMMIT))
    cargo_path = "codex-rs/hepta-neuron/Cargo.toml"
    original_cargo = (leaf/cargo_path).read_bytes()
    require(not any(item.get("name") == "hepta-memory-ridge-producer"
                    for item in tomllib.loads(original_cargo.decode()).get("bin", [])),
            "unique_new_binary_registration")
    write(destination/"ORIGINAL_NEURON_CARGO.toml", original_cargo)
    compiled_cargo = original_cargo+REGISTRATION.encode()
    temporary = leaf/(cargo_path+".registration.pending")
    write(temporary, compiled_cargo)
    os.replace(temporary, leaf/cargo_path)
    directory_fd = os.open((leaf/cargo_path).parent, os.O_RDONLY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
    helper_raw = git(repo, "show", HELPER_COMMIT+":"+EXECUTION_HELPER)
    require(sha(helper_raw) == HELPER_SHA, "frozen_owned_process_helper")
    write(destination/"natural_compile_execution_v1.py", helper_raw)
    helper = dict(path=str(destination/"natural_compile_execution_v1.py"),
        source_path=EXECUTION_HELPER, commit=HELPER_COMMIT,
        bytes=len(helper_raw), sha256=sha(helper_raw))
    compiled_inputs = []
    for row in (*originals, *support, *wrappers, *shared):
        expected = compiled_cargo if row["path"] == cargo_path else git(
            repo, "show", row["commit"]+":"+row["path"])
        raw = (leaf/row["path"]).read_bytes()
        require(raw == expected, "copied_input_bytes:"+row["path"])
        compiled_inputs.append(dict(path=row["path"], bytes=len(raw), sha256=sha(raw)))
    for path, raw in (("codex-rs/Cargo.toml", workspace_raw), ("codex-rs/Cargo.lock", lock_raw)):
        require((leaf/path).read_bytes() == raw, "copied_template_bytes")
        compiled_inputs.append(dict(path=path, bytes=len(raw), sha256=sha(raw)))
    require(len({row["path"] for row in compiled_inputs}) == len(compiled_inputs),
            "unique_compiled_input_paths")
    result = dict(schema="hepta.memory-ridge.producer.rust-leaf.v1",
        api_commit=API_COMMIT, wrapper_commit=WRAPPER_COMMIT, leaf=str(leaf),
        execution_helper=helper,
        complete_original_crates=originals, support_files=support,
        wrapper_files=wrappers, shared_files=shared, compiled_inputs=compiled_inputs,
        cargo_registration=dict(path=cargo_path, original_sha256=sha(original_cargo),
            original_copy=str(destination/"ORIGINAL_NEURON_CARGO.toml"),
            appended=REGISTRATION, compiled_sha256=sha(compiled_cargo)),
        workspace_template=dict(path=str(workspace_path), bytes=len(workspace_raw), sha256=sha(workspace_raw)),
        lock_template=dict(path=str(lock_path), bytes=len(lock_raw), sha256=sha(lock_raw)),
        original_workspace_sha256=sha(original_workspace), original_lock_sha256=sha(original_lock),
        external_lock_entries_same_source_version_checksum=True, lock_entries=27,
        normalized_full_locked_dependency_edges_equal=False,
        normalized_selected_graph_projection_equal=True, locked_graph=lock_graph,
        exact_outside_leaf_edges=omitted_edges,
        graph_scope="package version source checksum and exact selected graph projection; six full-workspace-only edges retained explicitly; not full graph, feature or binary equivalence",
        compile_attempts=0, model_calls=0)
    raw = (json.dumps(result, sort_keys=True, indent=2)+"\n").encode()
    write(destination/"SOURCES.json", raw)
    print(json.dumps(dict(leaf=str(leaf), source_manifest_path=str(destination/"SOURCES.json"),
        source_manifest_sha256=sha(raw), original_crate_files=len(originals),
        compiled_inputs=len(compiled_inputs), compile_attempts=0, model_calls=0), sort_keys=True))


if __name__ == "__main__":
    require(sys.flags.optimize == 0, "prepare_requires_nonoptimized_python")
    require(len(sys.argv) == 5, "expected_repo_workspace_template_lock_template_new_destination")
    prepare(*(Path(value) for value in sys.argv[1:]))
