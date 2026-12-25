"""Create-only original workspace and exact locked directory sources; no subprocess."""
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


def prepare(plan, archive_b64, candidate, archive_inputs, output, deadline, work):
    """All mutable paths are below a newly created output; archives remain read-only."""
    workspace, vendor, cargo_home = output / "workspace", output / "vendor", output / "cargo_home"
    for path in (workspace, vendor, cargo_home, output / "target", output / "tmp"):
        path.mkdir(mode=0o700)
        work["directories_created"] += 1
        sync_dir(path.parent)
    compact = archive_b64[:-1]
    bio.require(archive_b64.endswith(b"\n") and b"\n" not in compact and
        b"\r" not in compact, "canonical_original_archive_base64")
    compressed = base64.b64decode(compact, validate=True)
    bio.require(pin(compressed) == plan["original_archive"]["pin"], "original_compressed_archive")
    members = unpack(compressed, "original_workspace", None, work, deadline,
                     plan["original_archive"]["uncompressed"])
    observed = {name: {**pin(raw), "mode": mode} for name, (raw, mode) in members.items()}
    bio.require(observed == plan["workspace_before"] and len(observed) == 91 and
        sum(p["bytes"] for p in observed.values()) == 776975, "original_full_91_file_tree")
    lock = tomllib.loads(members["codex-rs/Cargo.lock"][0].decode("utf-8"))
    registry = sorted((p["name"], p["version"], p["source"], p["checksum"])
                      for p in lock["package"] if "source" in p)
    expected_registry = sorted((r["name"], r["version"],
        "registry+https://github.com/rust-lang/crates.io-index", r["pin"]["sha256"])
        for r in plan["archives"])
    bio.require(registry == expected_registry and len(registry) == 24,
                "all_original_locked_registry_dependencies")
    for name, (raw, mode) in members.items():
        materialize(workspace / name, raw, mode, output, work, deadline)
    work["workspace_before"] = bio.tree_identities(workspace, plan["workspace_before"], deadline)
    target = workspace / plan["test_path"]
    original = members[plan["test_path"]][0]
    bio.require(pin(candidate) == plan["test_candidate"] and candidate.startswith(original),
                "only_original_tests_plus_exact_frozen_extension")
    backup = output / "original_tests.rs"
    bio.require(not backup.exists() and not backup.is_symlink(), "new_test_backup")
    os.rename(target, backup)
    work["original_test_backup"] = {"path": str(backup), "pin": pin(original)}
    sync_dir(target.parent)
    sync_dir(output)
    materialize(target, candidate, "100644", output, work, deadline)
    work["workspace_after"] = bio.tree_identities(workspace, plan["workspace_after"], deadline)
    bio.require(len(work["workspace_after"]) == 91 and
        sum(p["bytes"] for p in work["workspace_after"].values()) == 784203,
        "exact_candidate_tree_count_and_bytes")
    vendor_expected = {}
    for spec in plan["archives"]:
        bio.check_time(deadline)
        raw = archive_inputs[spec["path"]]
        bio.require(pin(raw) == spec["pin"], "exact_original_locked_archive")
        prefix = spec["name"] + "-" + spec["version"]
        contents = unpack(raw, prefix, prefix, work, deadline)
        manifest = tomllib.loads(contents[prefix + "/Cargo.toml"][0].decode("utf-8"))
        bio.require(manifest["package"]["name"] == spec["name"] and
                    manifest["package"]["version"] == spec["version"],
                    "unpacked_locked_package_name_version")
        sums = {}
        for name, (payload, mode) in contents.items():
            relative = PurePosixPath(name).relative_to(prefix).as_posix()
            bio.require(relative != ".cargo-checksum.json", "no_archive_checksum_file_override")
            vendor_expected[name] = materialize(vendor / name, payload, mode, output, work, deadline)
            sums[relative] = sha256(payload).hexdigest()
        checksum = (json.dumps({"package": spec["pin"]["sha256"], "files": sums},
                              sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        name = prefix + "/.cargo-checksum.json"
        bio.require(len(checksum) <= 1024 ** 2, "directory_source_checksum_bound")
        vendor_expected[name] = materialize(vendor / name, checksum, "100644", output, work, deadline)
        work["vendor_packages"].append({"name": spec["name"], "version": spec["version"],
            "archive": spec["pin"], "source_files": len(sums), "checksum_file": pin(checksum)})
    work["vendor_before"] = bio.tree_identities(vendor, vendor_expected, deadline)
    config = ('[net]\noffline = true\n[source.crates-io]\nreplace-with = "golden-locked-local"\n'
        '[source.golden-locked-local]\ndirectory = ' + json.dumps(str(vendor)) + '\n').encode()
    work["cargo_config"] = materialize(cargo_home / "config.toml", config,
                                      "100644", output, work, deadline)
    work["prepared"] = True
    return workspace, vendor_expected, config


def new_work():
    return {"prepared": False, "directories_created": 0, "inflated_bytes": 0,
        "payload_bytes": 0, "tar_members": 0, "regular_members": 0, "archives": [],
        "writes": [], "vendor_packages": [], "workspace_before": None,
        "workspace_after": None, "vendor_before": None, "cargo_config": None}
