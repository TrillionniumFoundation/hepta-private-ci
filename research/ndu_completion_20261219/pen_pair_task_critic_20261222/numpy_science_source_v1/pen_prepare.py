"""Create-only fixed PEN three-crate workspace and original locked sources; no subprocess."""
from pathlib import Path, PurePosixPath
from hashlib import sha256
import base64
import gzip
import io
import json
import os
import stat
import tarfile
import tomllib
import byte_inputs as bio

INFLATED_LIMIT = 128 * 1024 ** 2
MEMBER_LIMIT = 16 * 1024 ** 2
FILE_COUNT_LIMIT = 10000


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def directory(path, root, work):
    bio.require(path == root or root in path.parents, "new_owned_directory")
    if path == root:
        bio.require(path.is_dir() and path.resolve(strict=True) == path, "created_owned_root")
        return
    directory(path.parent, root, work)
    if path.exists():
        bio.require(path.resolve(strict=True) == path and path.is_dir(), "owned_plain_directory")
        return
    path.mkdir(mode=0o700)
    work["directories_created"] += 1
    bio.require(work["directories_created"] <= 4096, "directory_count_cap")
    sync_dir(path.parent)


def materialize(path, data, mode, root, work, deadline):
    bio.check_time(deadline)
    bio.require(mode in ("100644", "100755"), "regular_source_mode")
    directory(path.parent, root, work)
    row = {"path": str(path), "pin": pin(data), "mode": mode, "complete": False}
    work["writes"].append(row)
    bio.require(len(work["writes"]) <= FILE_COUNT_LIMIT + 32, "materialized_file_count")
    bio.write_new(path, data)
    os.chmod(path, 0o755 if mode == "100755" else 0o644, follow_symlinks=False)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    sync_dir(path.parent)
    observed, _, metadata = bio.read_file(path, deadline, len(data))
    bio.require(observed == row["pin"], "materialized_full_readback")
    row.update(complete=True, metadata=metadata)
    return {**observed, "mode": mode}


def unpack(raw, label, prefix, work, deadline, exact=None):
    bio.check_time(deadline)
    bio.require(prefix is not None or exact is not None, "rootless_workspace_requires_exact_tar_pin")
    row = {"name": label, "compressed": pin(raw), "inflated_bytes": 0,
           "members": 0, "files": 0, "payload_bytes": 0, "complete": False}
    work["archives"].append(row)
    allowance = min(MEMBER_LIMIT, INFLATED_LIMIT - work["inflated_bytes"])
    bio.require(0 < allowance and len(raw) <= 8 * 1024 ** 2, "gzip_input_and_remaining")
    with gzip.GzipFile(fileobj=io.BytesIO(raw), mode="rb") as stream:
        data = stream.read(allowance + 1)
        row["inflated_bytes"] = len(data)
        work["inflated_bytes"] += len(data)
        bio.require(len(data) <= allowance, "bounded_gzip_expansion")
        bio.require(stream.read(1) == b"", "gzip_complete_eof")
    row["inflated_sha256"] = sha256(data).hexdigest()
    if exact is not None:
        bio.require(pin(data) == exact, "original_whole_tar_pin")
    bio.require(len(data) % 512 == 0 and data[-1024:] == b"\0" * 1024, "tar_complete_blocks")
    files, seen = {}, set()
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
        for member in archive:
            bio.check_time(deadline)
            row["members"] += 1
            work["tar_members"] += 1
            bio.require(work["tar_members"] <= 20000, "tar_member_count")
            name = member.name.rstrip("/") if member.isdir() else member.name
            path = PurePosixPath(name)
            bio.require(name and len(name.encode("utf-8")) <= 1024 and
                str(path) == name and not path.is_absolute() and
                all(x not in ("", ".", "..", ".git") for x in path.parts) and
                "\0" not in name and "\\" not in name and name not in seen,
                "safe_unique_tar_member")
            seen.add(name)
            bio.require((prefix is None or path.parts[0] == prefix) and
                (member.isdir() or member.isfile()) and not member.issparse() and
                not member.linkname and not member.mode & 0o7000, "ordinary_tar_type_prefix")
            if member.isdir():
                bio.require(member.size == 0, "zero_directory_payload")
                continue
            bio.require((prefix is None or len(path.parts) > 1) and 0 <= member.size <= MEMBER_LIMIT and
                member.size <= INFLATED_LIMIT - work["payload_bytes"], "tar_payload_reservation")
            stream = archive.extractfile(member)
            bio.require(stream is not None, "regular_member_stream")
            with stream:
                payload = stream.read(member.size + 1)
            row["payload_bytes"] += len(payload)
            work["payload_bytes"] += len(payload)
            bio.require(len(payload) == member.size, "complete_member_payload")
            row["files"] += 1
            work["regular_members"] += 1
            bio.require(work["regular_members"] <= FILE_COUNT_LIMIT, "regular_member_cap")
            files[name] = (payload, "100755" if member.mode & 0o111 else "100644")
    bio.require(files, "nonempty_exact_archive")
    row["complete"] = True
    return files


def prepare(plan, bundles, archive_inputs, output, deadline, work):
    """Full fixed bundle validation precedes create-only workspace and vendor writes."""
    members = {}
    bio.require(set(bundles) == set(plan["source_bundles"]) and len(bundles) == 4,
                "four_fixed_source_bundles")
    for label in sorted(bundles):
        bio.check_time(deadline)
        raw = bundles[label]
        bio.require(pin(raw) == plan["source_bundles"][label] and len(raw) <= 1024 ** 2,
                    "full_bundle_source_pin")
        document = json.loads(raw)
        bio.require(type(document) is dict and set(document) == {"schema", "files"} and
                    document["schema"] == "hepta.pen-trace.source-bundle.v1" and
                    type(document["files"]) is list, "fixed_bundle_schema")
        observed = {"name": label, "pin": pin(raw), "files": 0, "bytes": 0, "complete": False}
        work["source_bundles"].append(observed)
        for row in document["files"]:
            bio.check_time(deadline)
            bio.require(type(row) is dict and set(row) == {"path", "encoding", "content", "mode"} and
                        type(row["path"]) is str and type(row["content"]) is str and
                        row["mode"] == "100644", "fixed_regular_source_member")
            name, path = row["path"], PurePosixPath(row["path"])
            bio.require(str(path) == name and not path.is_absolute() and len(path.parts) > 1 and
                        path.parts[0] == "codex-rs" and name not in members and
