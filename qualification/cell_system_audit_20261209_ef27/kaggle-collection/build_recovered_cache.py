"""Reconstruct retained data only; official provider verification remains required."""
from pathlib import Path, PurePosixPath
import hashlib
import io
import json
import os
import stat
import tarfile

REQUEST = "hc-ef93589a693b701a4c4f3974e233f900ea3725b6"
MANIFEST_SHA = "5ddd24e84bdbc5dce991eac8a01b370545f4f6e75591b47aca241cb205945fa0"
TAR_SHA = "c25006f4dcd68ec0aa3140f63a7ab958ae706cc4813eb67f8f079b0ac83d834d"
TAR_NAME = "feedback_budget_evidence.tar.gz"
MAX_BYTES = 10485760
PARTIAL = Path("/home/qian-qi/.local/state/hepta-kaggle/requests") / REQUEST / ".download-l06vh73z"
RECOVERY = Path("/home/qian-qi/hepta-feedback-recovery-ef27-20261209-v1")
CACHE = RECOVERY / "payloads"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def safe_name(name):
    if not isinstance(name, str) or not name or "\x00" in name or "\\" in name:
        raise RuntimeError("INVALID_RETAINED_PATH")
    p = PurePosixPath(name)
    if p.is_absolute() or ".." in p.parts or name != p.as_posix():
        raise RuntimeError("INVALID_RETAINED_PATH")
    return name


def read_retained(path, bound=MAX_BYTES):
    if any(parent.is_symlink() for parent in path.parents):
        raise RuntimeError("RETAINED_SOURCE_SYMLINK")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_uid != os.getuid()
                or before.st_nlink != 1 or before.st_size > bound):
            raise RuntimeError("RETAINED_SOURCE_NOT_REGULAR_OWNED_BOUNDED")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(bound + 1)
        after = os.fstat(fd)
        identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        if identity(before) != identity(after) or len(data) != before.st_size:
            raise RuntimeError("RETAINED_SOURCE_CHANGED")
        return data
    finally:
        os.close(fd)


def create_private(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


os.umask(0o077)
manifest_bytes = read_retained(PARTIAL / "hepta-execution-manifest.json")
if sha(manifest_bytes) != MANIFEST_SHA:
    raise RuntimeError("ORIGINAL_MANIFEST_PIN_CHANGED")
manifest = json.loads(manifest_bytes)
if manifest.get("schema") != "hepta-artifact-manifest-v1" or manifest.get("request_id") != REQUEST:
    raise RuntimeError("ORIGINAL_MANIFEST_IDENTITY_CHANGED")
entries = manifest.get("files")
if not isinstance(entries, list) or len(entries) != 895:
    raise RuntimeError("ORIGINAL_MANIFEST_COUNT_CHANGED")
declared = {}
for item in entries:
    name = safe_name(item["path"])
    if name in declared or type(item["bytes"]) is not int or item["bytes"] < 0:
        raise RuntimeError("ORIGINAL_MANIFEST_ENTRY_INVALID")
    if not isinstance(item["sha256"], str) or len(item["sha256"]) != 64:
        raise RuntimeError("ORIGINAL_MANIFEST_HASH_INVALID")
    declared[name] = {"bytes": item["bytes"], "sha256": item["sha256"]}
total_bytes = sum(item["bytes"] for item in declared.values())
if total_bytes != 3291250 or total_bytes + len(manifest_bytes) > MAX_BYTES:
    raise RuntimeError("ORIGINAL_MANIFEST_BUDGET_CHANGED")

archive_bytes = read_retained(PARTIAL / TAR_NAME)
if (len(archive_bytes) != 639050 or sha(archive_bytes) != TAR_SHA
        or declared[TAR_NAME] != {"bytes": len(archive_bytes), "sha256": TAR_SHA}):
    raise RuntimeError("ORIGINAL_ARCHIVE_PIN_CHANGED")
archive_members = {}
expanded = 0
with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:gz") as archive:
    for member in archive:
        if member.isdir():
            continue
        name = safe_name(member.name)
        if not member.isfile() or name in archive_members:
            raise RuntimeError("ORIGINAL_ARCHIVE_MEMBER_INVALID")
        expanded += member.size
        if expanded > MAX_BYTES:
            raise RuntimeError("ORIGINAL_ARCHIVE_EXPANSION_LIMIT")
        with archive.extractfile(member) as stream:
            data = stream.read(member.size + 1)
        if len(data) != member.size:
            raise RuntimeError("ORIGINAL_ARCHIVE_MEMBER_LENGTH")
        archive_members[name] = data

payloads = {}
sources = []
for name, expected in sorted(declared.items()):
    data, origin = None, None
    path = PARTIAL / name
    if path.is_file():
        candidate = read_retained(path, expected["bytes"])
        if {"bytes": len(candidate), "sha256": sha(candidate)} == expected:
            data = candidate
            origin = {"kind": "retained_partial", "path": str(path)}
    if data is None and name in archive_members:
        candidate = archive_members[name]
        if {"bytes": len(candidate), "sha256": sha(candidate)} == expected:
            data = candidate
            origin = {"kind": "retained_archive_member", "archive": str(PARTIAL / TAR_NAME),
                      "archive_sha256": TAR_SHA, "member": name}
    if data is None:
        raise RuntimeError("RETAINED_PAYLOAD_MISSING_OR_HASH_MISMATCH: " + name)
    payloads[name] = data
    sources.append({"path": name, **expected, "source": origin})

if RECOVERY.exists() or RECOVERY.is_symlink():
    raise RuntimeError("RECOVERY_ROOT_ALREADY_EXISTS")
if RECOVERY.parent.is_symlink() or RECOVERY.parent.stat().st_uid != os.getuid():
    raise RuntimeError("RECOVERY_PARENT_UNSAFE")
RECOVERY.mkdir(mode=0o700)
stage = RECOVERY / "payloads.pending"
stage.mkdir(mode=0o700)
for name, data in payloads.items():
    path = stage / name
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    create_private(path, data)

checked = []
for name, expected in sorted(declared.items()):
    path = stage / name
    data = read_retained(path, expected["bytes"])
    observed = {"bytes": len(data), "sha256": sha(data)}
    if observed != expected or stat.S_IMODE(path.stat().st_mode) != 0o600:
        raise RuntimeError("RECOVERED_PAYLOAD_READBACK_FAILED: " + name)
    checked.append({"path": name, **observed})
actual_paths = {p.relative_to(stage).as_posix() for p in stage.rglob("*") if p.is_file()}
if actual_paths != set(declared):
    raise RuntimeError("RECOVERED_PATH_SET_MISMATCH")
for directory in sorted([stage, *[p for p in stage.rglob("*") if p.is_dir()]],
                        key=lambda p: len(p.parts), reverse=True):
    if stat.S_IMODE(directory.stat().st_mode) != 0o700:
        raise RuntimeError("RECOVERED_DIRECTORY_MODE_MISMATCH")
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
os.rename(stage, CACHE)
create_private(RECOVERY / "original-execution-manifest.json", manifest_bytes)
record = {"schema": "hepta.retained-cache-reconstruction.v1", "request_id": REQUEST,
          "kernel_id": 150745572, "notebook_version": 1, "cache_root": str(CACHE),
          "original_manifest_sha256": MANIFEST_SHA, "source_archive_sha256": TAR_SHA,
          "payload_count": len(checked), "payload_bytes": total_bytes,
          "max_collection_bytes": MAX_BYTES, "all_paths_bytes_sha256_verified": True,
          "source_files": sources, "readback_files": checked,
          "cloud_mutation_performed": False, "science_executed": False,
          "authority": "Untrusted recovered bytes only; official fresh manifest verification is required."}
body = (json.dumps(record, sort_keys=True, indent=2) + "\n").encode()
provenance = RECOVERY / "reconstruction-provenance.json"
create_private(provenance, body)
fd = os.open(RECOVERY, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
try:
    os.fsync(fd)
finally:
    os.close(fd)
print(json.dumps({"ok": True, "cache_root": str(CACHE), "payload_count": len(checked),
                  "payload_bytes": total_bytes, "original_manifest_sha256": MANIFEST_SHA,
                  "source_archive_sha256": TAR_SHA, "provenance_path": str(provenance),
                  "provenance_sha256": sha(body), "provenance_bytes": len(body),
                  "official_provider_collection_still_required": True}, sort_keys=True))
