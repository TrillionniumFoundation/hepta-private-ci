"""Two explicit manifest schemas; original manifests are never rewritten."""

import hashlib
import json
from pathlib import Path, PurePosixPath


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def valid_sha(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def valid_name(value):
    return (isinstance(value, str) and value and not PurePosixPath(value).is_absolute()
            and "\\" not in value and all(part not in ("", ".", "..") for part in value.split("/")))


def verify_records(root, records, *, excluded=()):
    root = Path(root)
    require(not root.is_symlink() and root.is_dir(), "A regular source directory is required")
    require(type(records) is dict and records and all(valid_name(name) for name in records),
            "Source entries must have unique safe relative names")
    observed = set()
    for path in root.rglob("*"):
        require(not path.is_symlink() and (path.is_dir() or path.is_file()), "Aliased or special source member")
        if path.is_file():
            observed.add(path.relative_to(root).as_posix())
    require(not set(records).intersection(excluded) and observed == set(records) | set(excluded),
            "Source has extra or missing members")
    for name, record in records.items():
        require(type(record) is dict and set(record) <= {"bytes", "sha256"}
                and "sha256" in record and valid_sha(record["sha256"]), "Invalid source identity entry")
        path = root / name
        require(sha(path) == record["sha256"], "Source hash changed: " + name)
        if "bytes" in record:
            require(type(record["bytes"]) is int and record["bytes"] >= 0
                    and path.stat().st_size == record["bytes"], "Source size changed: " + name)
    return len(records)


def verify_manifest(root, manifest, expected, *, schema):
    """Caller selects hash_map or size_hash_list; no implicit coercion/fallback."""
    root = Path(root)
    require(valid_name(manifest) and valid_sha(expected), "A pinned manifest and hash are required")
    require(sha(root / manifest) == expected, "Manifest identity differs")
    declared = read(root / manifest)["files"]
    if schema == "hash_map":
        require(type(declared) is dict and all(valid_sha(value) for value in declared.values()),
                "Expected the original files-to-hash map schema")
        records = {name: {"sha256": value} for name, value in declared.items()}
    elif schema == "size_hash_list":
        require(type(declared) is list and declared and all(type(row) is dict
                and set(row) == {"path", "bytes", "sha256"} for row in declared),
                "Expected the original path/bytes/hash list schema")
        require(all(valid_name(row["path"]) for row in declared)
                and len({row["path"] for row in declared}) == len(declared), "Repeated or unsafe list member")
        records = {row["path"]: {"bytes": row["bytes"], "sha256": row["sha256"]} for row in declared}
    else:
        raise ValueError("An explicitly supported source-manifest schema is required")
    count = verify_records(root, records, excluded=(manifest,))
    return {"manifest_sha256": expected, "schema": schema, "members": count}
