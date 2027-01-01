"""Bind the complete historical workspace before its independent Cargo build."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat

from example_validation_common import identity, track


def validate_tree_manifest(document, revision, tree):
    assert set(document) == {"schema", "source_revision", "source_tree", "entries"}
    assert document["schema"] == "codex.hia.example-original-workspace-tree.v1"
    assert (document["source_revision"], document["source_tree"]) == (revision, tree)
    assert type(document["entries"]) is list and len(document["entries"]) <= 100000
    entries = {}
    children = {"": []}
    expected_trees = {"": tree}
    for row in document["entries"]:
        assert type(row) is dict and row.get("type") in ("tree", "blob")
        keys = {"path", "mode", "type", "sha"} | ({"size"} if row["type"] == "blob" else set())
        assert set(row) == keys
        name = row["path"]
        assert type(name) is str and name and "\\" not in name and "\0" not in name
        path = PurePosixPath(name)
        assert not path.is_absolute() and str(path) == name
        assert not any(part in (".", "..", ".git") for part in path.parts)
        assert name not in entries
        assert type(row["sha"]) is str and len(row["sha"]) == 40
        assert all(character in "0123456789abcdef" for character in row["sha"])
        if row["type"] == "tree":
            assert row["mode"] == "040000"
            expected_trees[name] = row["sha"]
            children[name] = []
        else:
            assert row["mode"] in ("100644", "100755", "120000")
            assert type(row["size"]) is int and row["size"] >= 0
        entries[name] = row
    for name, row in entries.items():
        parent, _, basename = name.rpartition("/")
        assert parent in children, (name, "missing parent tree")
        children[parent].append((basename, row))
    for name, rows in children.items():
        rows.sort(key=lambda item: item[0].encode() + (b"/" if item[1]["type"] == "tree" else b""))
        encoded = b"".join(row["mode"].lstrip("0").encode() + b" " + basename.encode()
                           + b"\0" + bytes.fromhex(row["sha"]) for basename, row in rows)
        actual = hashlib.sha1(b"tree " + str(len(encoded)).encode() + b"\0" + encoded).hexdigest()
        assert actual == expected_trees[name], (name, "historical tree differs")
    return entries


def workspace_snapshot(root, entries):
    root_stat = root.lstat()
    assert stat.S_ISDIR(root_stat.st_mode) and not root.is_symlink()
    actual_paths = set()
    for directory, directories, files in os.walk(root, followlinks=False):
        for name in directories + files:
            actual_paths.add((Path(directory) / name).relative_to(root).as_posix())
    assert actual_paths == set(entries), "complete historical workspace inventory differs"
    snapshot = {".": {"stat": {key: str(getattr(root_stat, key)) for key in
                               ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")}}}
    for name, row in sorted(entries.items()):
        path = root / name
        before = path.lstat()
        observed = {key: str(getattr(before, key)) for key in
                    ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns")}
        if row["type"] == "tree":
            assert stat.S_ISDIR(before.st_mode) and not path.is_symlink(), name
            snapshot[name] = {"stat": observed}
            continue
        assert before.st_nlink == 1, (name, "historical source must not borrow hard links")
        git_hash = hashlib.sha1(b"blob " + str(row["size"]).encode() + b"\0")
        digest = hashlib.sha256()
        size = 0
        if row["mode"] == "120000":
            assert stat.S_ISLNK(before.st_mode), name
            target = path.resolve(strict=True)
            assert target == root or root in target.parents, (name, "external symlink")
            raw = os.fsencode(os.readlink(path))
            git_hash.update(raw)
            digest.update(raw)
            size = len(raw)
        else:
            assert stat.S_ISREG(before.st_mode) and not path.is_symlink(), name
            assert bool(before.st_mode & 0o111) == (row["mode"] == "100755"), name
            with path.open("rb") as source:
                while chunk := source.read(1024 * 1024):
                    git_hash.update(chunk)
                    digest.update(chunk)
                    size += len(chunk)
        after = path.lstat()
        assert observed == {key: str(getattr(after, key)) for key in observed}, name
        assert size == row["size"] and git_hash.hexdigest() == row["sha"], name
        snapshot[name] = {"stat": observed, "bytes": size, "sha256": digest.hexdigest(), "git_blob": row["sha"]}
    final_paths = set()
    for directory, directories, files in os.walk(root, followlinks=False):
        for name in directories + files:
            final_paths.add((Path(directory) / name).relative_to(root).as_posix())
    assert final_paths == actual_paths, "historical inventory changed while reading"
    for name, row in snapshot.items():
        after = (root if name == "." else root / name).lstat()
        assert row["stat"] == {key: str(getattr(after, key)) for key in row["stat"]}, name
    return snapshot


def admit_original_workspace(report, root, metadata_path, original, *, revision, tree,
                             current_root, work):
    root = Path(root).resolve(strict=True)
    metadata_path = Path(metadata_path).resolve(strict=True)
    current_root = Path(current_root).resolve(strict=True)
    work = Path(work).resolve(strict=True)
    assert root.is_dir() and not root.is_symlink()
    assert root != current_root and root not in current_root.parents and current_root not in root.parents
    assert work != root and root not in work.parents
    assert work not in root.parents
    assert metadata_path != root and root not in metadata_path.parents
    assert metadata_path.stat().st_size <= 16 * 1024 * 1024
    metadata = track(report, metadata_path)
    document = json.loads(metadata_path.read_bytes())
    entries = validate_tree_manifest(document, revision, tree)
    custody = {"source_root": str(root), "source_revision": revision, "source_tree": tree,
               "tree_manifest": metadata, "admitted": False, "files_before": None}
    report["original_workspace"] = custody
    assert original, "complete frozen source inventory is required"
    for name, raw in original.items():
        assert name in entries and entries[name]["type"] == "blob"
        assert entries[name]["size"] == len(raw)
        assert entries[name]["sha"] == hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    snapshot = workspace_snapshot(root, entries)
    for name, raw in original.items():
        assert (root / name).read_bytes() == raw, (name, "complete frozen source differs")
    custody.update(admitted=True, files_before=snapshot, frozen_files_verified=len(original),
                   metadata_entries=len(entries), complete_source_tree_verified=True)
    return root


def recheck_original_workspace(report):
    custody = report.get("original_workspace")
    if custody is None or not custody["admitted"]:
        return None
    metadata_path = Path(custody["tree_manifest"]["path"])
    assert identity(metadata_path) == custody["tree_manifest"], "original tree metadata changed"
    document = json.loads(metadata_path.read_bytes())
    entries = validate_tree_manifest(document, custody["source_revision"], custody["source_tree"])
    current = workspace_snapshot(Path(custody["source_root"]), entries)
    assert current == custody["files_before"], "historical workspace changed during qualification"
    custody["files_finally"] = current
    custody["all_inputs_unchanged"] = True
    return True
