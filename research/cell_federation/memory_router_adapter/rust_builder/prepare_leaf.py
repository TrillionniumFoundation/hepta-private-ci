"""Materialize complete pinned crates and the new research binary for offline build.

This command prepares source only. It does not compile, run tests, or invoke a
Memory/Cell model. Original project sources and locks are never modified.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tomllib

API_COMMIT = "02690b6b74aa445ff540759b8cbbbbdf504adf5b"
CRATES = ("hepta-neuron", "hepta-types", "hepta-infer-core")
WORKSPACE_SHA = "1b057473fda5d0c4ab14e989ab62915ad4fcba603b662fec0e4002021af051e2"
LOCK_SHA = "34ab09926ec9727da0d5f93da3ede6e151abe9168c48497d140c34ef4515330d"
BUILDER_FILES = ("main.rs", "binding.rs", "wire.rs", "files.rs", "journal.rs")
MAX_FILES, MAX_TOTAL = 1024, 134_217_728


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def git(repo, *args):
    result = subprocess.run(["git", *args], cwd=repo, capture_output=True, check=False)
    if result.returncode:
        raise RuntimeError(result.stderr.decode())
    return result.stdout


def package_key(package):
    return package["name"], package["version"], package.get("source")


def prepare(repo, builder_commit, workspace_path, lock_path, destination):
    assert len(builder_commit) == 40 and all(c in "0123456789abcdef" for c in builder_commit)
    for path in (repo, workspace_path, lock_path, destination):
        assert path.is_absolute()
    assert not destination.exists()
    workspace_raw, lock_raw = workspace_path.read_bytes(), lock_path.read_bytes()
    assert sha(workspace_raw) == WORKSPACE_SHA and sha(lock_raw) == LOCK_SHA
    root_raw = git(repo, "show", API_COMMIT+":codex-rs/Cargo.toml")
    root_lock_raw = git(repo, "show", API_COMMIT+":codex-rs/Cargo.lock")
    template, original = tomllib.loads(workspace_raw.decode()), tomllib.loads(root_raw.decode())
    assert set(template) == {"workspace", "profile"}
    leaf_workspace, original_workspace = template["workspace"], original["workspace"]
    assert set(leaf_workspace) == {"members", "resolver", "package", "dependencies", "lints"}
    assert set(leaf_workspace["members"]) == set(CRATES)
    assert len(leaf_workspace["members"]) == len(CRATES)
    for name in ("resolver", "package", "lints"):
        assert leaf_workspace[name] == original_workspace[name]
    assert template["profile"] == original["profile"]
    dependencies = leaf_workspace["dependencies"]
    assert set(dependencies) == {"serde", "serde_json", "sha2", "pretty_assertions"}
    for name, value in dependencies.items():
        assert value == original_workspace["dependencies"][name]
    leaf_lock = tomllib.loads(lock_raw.decode())
    original_lock = tomllib.loads(root_lock_raw.decode())
    originals = {package_key(item): item for item in original_lock["package"]}
    assert len(originals) == len(original_lock["package"])
    assert len(leaf_lock["package"]) == 27
    for item in leaf_lock["package"]:
        prior = originals[package_key(item)]
        assert item.get("checksum") == prior.get("checksum")
        if "source" not in item:
            assert item["name"] in {"codex-"+name for name in CRATES}
    destination.mkdir()
    leaf = destination/"leaf"
    write(destination/"ORIGINAL_CARGO.toml", root_raw)
    write(destination/"ORIGINAL_CARGO.lock", root_lock_raw)
    write(leaf/"codex-rs/Cargo.toml", workspace_raw)
    write(leaf/"codex-rs/Cargo.lock", lock_raw)
    records, total = [], 0
    tree = git(repo, "ls-tree", "-r", "-z", API_COMMIT, "--",
               *("codex-rs/"+name for name in CRATES))
    entries = [entry for entry in tree.split(b"\0") if entry]
    assert 0 < len(entries) <= MAX_FILES
    for entry in entries:
        prefix, raw_path = entry.split(b"\t", 1)
        mode, kind, blob = prefix.decode().split()
        path = raw_path.decode()
        assert kind == "blob" and mode in ("100644", "100755")
        assert ".." not in Path(path).parts and not Path(path).is_absolute()
        raw = git(repo, "cat-file", "blob", blob)
        total += len(raw)
        assert total <= MAX_TOTAL
        write(leaf/path, raw)
        (leaf/path).chmod(int(mode[-3:], 8))
        records.append(dict(path=path, bytes=len(raw), sha256=sha(raw),
                            git_blob=blob, api_commit=API_COMMIT))
    support = []
    for name in ("rust-toolchain.toml", "rustfmt.toml", "clippy.toml"):
        path = "codex-rs/"+name
        raw = git(repo, "show", API_COMMIT+":"+path)
        write(leaf/path, raw)
        support.append(dict(path=path, bytes=len(raw), sha256=sha(raw)))
    builder = []
    for name in BUILDER_FILES:
        source = "research/cell_federation/memory_router_adapter/rust_builder/"+name
        raw = git(repo, "show", builder_commit+":"+source)
        path = "codex-rs/hepta-neuron/src/bin/hepta-memory-router-builder/"+name
        write(leaf/path, raw)
        builder.append(dict(path=path, source=source, commit=builder_commit,
                            bytes=len(raw), sha256=sha(raw)))
    for row in (*records, *support, *builder):
        assert sha((leaf/row["path"]).read_bytes()) == row["sha256"]
    receipt = dict(schema="hepta.memory-router.rust-leaf.v1", api_commit=API_COMMIT,
        builder_commit=builder_commit, leaf=str(leaf), complete_original_crates=records,
        support_files=support, builder_files=builder, copied_source_bytes=total,
        workspace_template=dict(path=str(workspace_path), sha256=sha(workspace_raw)),
        lock_template=dict(path=str(lock_path), sha256=sha(lock_raw)),
        original_workspace_sha256=sha(root_raw), original_lock_sha256=sha(root_lock_raw),
        external_lock_entries_same_source_version_checksum=True,
        lock_entries=len(leaf_lock["package"]), compile_attempts=0, model_calls=0)
    write(destination/"SOURCES.json", (json.dumps(receipt, sort_keys=True, indent=2)+"\n").encode())
    print(json.dumps(dict(leaf=str(leaf), source_files=len(records), builder_files=len(builder),
                         source_manifest_sha256=sha((destination/"SOURCES.json").read_bytes()),
                         compile_attempts=0, model_calls=0), sort_keys=True))


if __name__ == "__main__":
    if len(sys.argv) != 6:
        raise SystemExit("expected repo builder_commit workspace_template lock_template new_destination")
    prepare(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]), Path(sys.argv[5]))
