"""Task-local byte binding and create-only output helpers; no network or model."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

HERE = Path(__file__).resolve().parent
MAX_JSON = 4 << 20

def require(value, message):
    if not value:
        raise RuntimeError(message)

def no_duplicates(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "duplicate JSON key")
        out[key] = value
    return out

def read_json(path, cap=MAX_JSON):
    raw = read_bytes(path, cap)
    return json.loads(raw, object_pairs_hook=no_duplicates,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))

def regular(path):
    path = Path(path)
    require(path.is_absolute(), "absolute path required")
    for item in [*reversed(path.parents), path]:
        info = item.lstat()
        require(not stat.S_ISLNK(info.st_mode), "symlink refused: " + str(item))
    info = path.stat()
    require(stat.S_ISREG(info.st_mode), "regular file required: " + str(path))
    return info

def read_bytes(path, cap):
    info = regular(path)
    require(0 <= info.st_size <= cap, "file extent cap: " + str(path))
    with Path(path).open("rb") as stream:
        data = stream.read(cap + 1)
    require(len(data) == info.st_size and len(data) <= cap, "file changed during read")
    return data

def pin(path, cap=32 << 20):
    first = regular(path)
    require(first.st_size <= cap, "file extent cap")
    digest = hashlib.sha256()
    count = 0
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            count += len(chunk)
            require(count <= cap, "file grew past cap")
            digest.update(chunk)
    after = Path(path).stat()
    require((first.st_dev, first.st_ino, first.st_size, first.st_mtime_ns, first.st_ctime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "source changed while hashing")
    require(count == first.st_size, "short source read")
    return {"bytes": count, "sha256": digest.hexdigest()}

def directory_identity(path):
    path = Path(path)
    require(path.is_absolute() and path.resolve() == path, "canonical directory required")
    info = path.stat()
    require(stat.S_ISDIR(info.st_mode), "directory required")
    return {"path": str(path), "dev": info.st_dev, "ino": info.st_ino,
            "uid": info.st_uid, "mode": stat.S_IMODE(info.st_mode)}

def fsync_dir(path):
    fd = os.open(str(path), os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

def save_raw(path, raw, cap=MAX_JSON):
    path = Path(path)
    require(len(raw) <= cap, "output cap")
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fsync_dir(path.parent)
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def save_json(path, value):
    return save_raw(path, (json.dumps(value, sort_keys=True, indent=2,
                                     allow_nan=False) + "\n").encode())

def copy_exact(source, target, expected):
    source, target = Path(source), Path(target)
    require(pin(source) == expected, "input identity differs: " + str(source))
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with source.open("rb") as src, target.open("xb") as dst:
        total = 0
        for chunk in iter(lambda: src.read(1 << 20), b""):
            total += len(chunk)
            require(total <= expected["bytes"], "copy extent changed")
            dst.write(chunk)
        dst.flush()
        os.fsync(dst.fileno())
    fsync_dir(target.parent)
    require(pin(target) == expected, "copied bytes differ")
    target.chmod(0o400)
    return expected

def contract():
    return read_json(HERE / "CONTRACT.json")

def verify_source():
    seal = read_json(HERE / "SOURCE_SEAL.json")
    require(seal["schema"] == "hepta.r21.finalwords_source_seal.v2", "source seal schema")
    for row in seal["files"]:
        require("/" not in row["path"] and row["path"] not in (".", ".."), "seal path")
        require(pin(HERE / row["path"], 8 << 20) ==
                {"bytes": row["bytes"], "sha256": row["sha256"]}, "source changed: " + row["path"])
    expected = {row["path"] for row in seal["files"]} | {"SOURCE_SEAL.json"}
    require({p.name for p in HERE.iterdir()} == expected, "source directory has extra/missing files")
    return pin(HERE / "SOURCE_SEAL.json")

def load_plan(path):
    p = read_json(path)
    c = contract()
    require(p["schema"] == "hepta.r21.scan.final64.finalwords_plan.v2" and
            p["status"] == "ROOT_RESOLVED_INPUT_PATHS", "plan not materialized")
    require(p["host"] == "rog" and p["task_root"] == c["task_root"] and
            p["source_root"] == c["source_root"] == str(HERE), "namespace")
    require(p["source_checkout"] in c["source_candidates"] and
            p["public_cache_root"] in c["input_candidates"], "unregistered warm cache")
    require(set(p["archive_paths"]) == set(map(str, range(8))), "all eight original archive paths required")
    for item in c["archives"]:
        value = p["archive_paths"][str(item["shard"])]
        restored = str(Path(c["saved_inputs_root"]) / "shards" / (str(item["shard"]) + ".npz"))
        require(value in (item["source_path"], restored), "unregistered archive source")
    require(type(p["selected_cpu_ids"]) is list and len(p["selected_cpu_ids"]) == 2 and
            all(type(x) is int and x >= 0 for x in p["selected_cpu_ids"]) and
            p["selected_cpu_ids"] == sorted(set(p["selected_cpu_ids"])), "two root-selected CPUs required")
    require(all(Path(x).is_absolute() and Path(x).resolve() == Path(x)
                for x in p["dependency_paths"]), "dependency path")
    require(pin(Path(p["management_proof_path"]), 1 << 20)["sha256"] ==
            p["management_proof_sha256"], "management proof bytes")
    proof = read_json(p["management_proof_path"], 1 << 20)
    require(proof["schema"] == "hepta.r21.final64.original_identity_reconciliation.v1" and
            proof["original_preflight_key"] == c["old_preflight_key"] and
            proof["original_formal_key"] == c["old_formal_key"] and
            proof["preflight_authoritatively_reconciled"] is True and
            proof["original_formal_authoritatively_never_started"] is True and
            proof["original_formal_remains_not_submitted"] is True and
            proof["old_F_started_absent"] is True and
            proof["no_other_final_reader_started"] is True and
            proof["new_amendment_key"] == c["new_key"], "root reconciliation does not permit new attempt")
    require(bool(proof.get("authoritative_management_evidence")),
            "management evidence references required; no invented absence")
    return p

def gate_snapshot():
    c = contract()
    root = Path(c["old_final_root"])
    recovery = root.parent
    base = directory_identity(recovery)
    require(not root.is_symlink(), "old final root symlink")
    final_identity = directory_identity(root) if root.exists() else None
    existing = [name for name in ("F_started.json", "F_result.json", "F_completed.json",
                                 "failure.json", "environment.json", "public_replay.json")
                if (root / name).exists() or (root / name).is_symlink()]
    require(not existing, "old formal/partial namespace must be reconciled: " + repr(existing))
    return {"recovery_parent": base, "old_final_directory": final_identity,
            "old_gate": c["old_gate"], "F_marker_absent": True}

def verify_upstream(root):
    root = Path(root)
    directory_identity(root)
    tree = read_json(HERE / "UPSTREAM_TREE.json")
    require(tree["commit"] == contract()["source_commit"], "upstream commit")
    expected = {row["path"] for row in tree["files"]}
    found = set()
    directories = 0
    for directory, children, names in os.walk(root, followlinks=False):
        directories += 1
        require(directories <= 2048, "source directory count cap")
        children[:] = [n for n in children if n not in (".git", "__pycache__")]
        for name in children:
            require(not (Path(directory)/name).is_symlink(), "source directory symlink")
        for name in names:
            file = Path(directory)/name
            require(not file.is_symlink(), "source file symlink")
            found.add(str(file.relative_to(root)))
            require(len(found) <= 2048, "source file count cap")
    require(found == expected, "unregistered or missing upstream source files")
    total = 0
    digest_rows = []
    for row in tree["files"]:
        name = row["path"]
        parts = Path(name).parts
        require(not Path(name).is_absolute() and ".." not in parts and row["mode"] in ("100644", "100755"),
                "upstream file kind")
        data = read_bytes(root / name, 8 << 20)
        total += len(data)
        require(total <= contract()["limits"]["source_total_bytes_max"], "upstream byte cap")
        blob = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
        require(len(data) == row["bytes"] and blob == row["git_blob"], "upstream file differs: " + name)
        digest_rows.append([name, len(data), blob])
    return {"commit": tree["commit"], "files": len(digest_rows), "bytes": total,
            "regular_file_git_blob_table_sha256":
                hashlib.sha256(json.dumps(digest_rows, separators=(",", ":")).encode()).hexdigest(),
            "extra_untracked_files_are_not_import_authority": True}

def verify_inputs(plan):
    c = contract()
    root = Path(plan["public_cache_root"])
    directory_identity(root)
    rows = []
    for name, expected in sorted(c["fixed_public_files"].items()):
        path = root / "downloads" / name
        actual = pin(path)
        require(actual == expected, "public input differs: " + name)
        rows.append({"role": "public/" + name, "path": str(path), **actual})
    for item in c["archives"]:
        expected = {"bytes": item["bytes"], "sha256": item["archive_sha256"]}
        path = plan["archive_paths"][str(item["shard"])]
        require(pin(path) == expected, "original C archive differs or is missing")
        rows.append({"role": "archive/" + str(item["shard"]), "path": path, **expected})
    item = c["child_carrier"]
    path = HERE / item["path"]
    expected = {key:item[key] for key in ("bytes", "sha256")}
    require(pin(path) == expected, "original final-word carrier differs")
    rows.append({"role":"public_child_words", "path":str(path), **expected})
    require(sum(r["bytes"] for r in rows) <= c["limits"]["input_total_bytes"], "input byte cap")
    return rows
