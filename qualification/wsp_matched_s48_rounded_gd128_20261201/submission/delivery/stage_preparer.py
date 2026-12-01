"""One bounded byte-only staging of the approved private matched-GD package.

This program never imports the staged account/science code and never calls a
provider. The sole H operator supplies the already materialized exact package.
"""
import time
START = time.monotonic()
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import stat
import sys
import traceback
import zipfile

PACKAGE = {"bytes": 400290, "sha256": "6249dd7bbf008167ca96efe3ad60cfdf7b9f37ec471ef77321ed109f3af6b4b7"}
BASE = Path("/var/tmp/hepta_matched_s48_gd128_kaggle_4cbd_20261201_v1")
ENTRY = {"bytes": 1495, "sha256": "797fe0ce417d83d02fea6bb6a07f3099bdbce9ff9d3fc1ad2e12f2ff2d7b117a"}
PAYLOAD = {"bytes": 345142, "sha256": "cfb71239270d04c0fc30196f0df4df0eccc679b8cce7b137123634c087d434d7"}
FILES = {
    "PROTOCOL.json": ENTRY, "payload.py": PAYLOAD,
    "account_run.py": {"bytes": 7444, "sha256": "f52e54a63cf5a06cccb4b36c9097bf7479e32068e7272c753bc927a549429866"},
    "kaggle_jobs.py": {"bytes": 66760, "sha256": "5d509f9dff6498aadae56527752f70aeede62388f67b5e43605ede88c5fb85ef"},
    "kaggle_transport.py": {"bytes": 23691, "sha256": "99e44c8054eab22534399de3eef9088fcbb98406f64726ab99241d6b5054566c"},
    "kaggle_create_only.py": {"bytes": 20433, "sha256": "f13ec37599606245c8563b1e538f4575ea6299e1d5e081fd7092d59d339434e0"},
}


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        a = os.fstat(fd)
        if not stat.S_ISREG(a.st_mode) or a.st_size > limit:
            raise ValueError("STAGE_REGULAR_FILE_BOUND")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(limit + 1)
        b = os.fstat(fd)
        keys = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
        if len(raw) > limit or any(getattr(a, k) != getattr(b, k) for k in keys):
            raise ValueError("STAGE_SOURCE_CHANGED")
        return raw
    finally:
        os.close(fd)


def sync(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def put(path, raw):
    with path.open("xb") as stream:
        if stream.write(raw) != len(raw):
            raise OSError("STAGE_SHORT_WRITE")
        stream.flush(); os.fsync(stream.fileno())
    sync(path.parent)
    if read(path, len(raw)) != raw:
        raise ValueError("STAGE_COMPLETE_READBACK")
    return pin(raw)


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def main():
    os.umask(0o077)
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2097152, 2097152))
    package_path = Path(sys.argv[1])
    data = read(package_path, 1048576)
    if pin(data) != PACKAGE:
        raise ValueError("STAGE_EXACT_PRIVATE_PACKAGE")
    BASE.mkdir(mode=0o700, exist_ok=False)
    sync(BASE.parent)
    put(BASE / "STAGE_CLAIM.json", encoded({"status": "CLAIMED", "package": PACKAGE,
        "scientific_calls": 0, "provider_calls": 0, "no_retry_on_unknown": True}))
    result = {"schema": "hepta-matched-gd128-private-stage-v1", "status": "FAILED",
              "package": PACKAGE, "files": {}, "scientific_calls": 0, "provider_calls": 0,
              "private_array_decodes": 0, "no_retry_on_unknown": True}
    try:
        objects = {}
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            infos = archive.infolist()
            if len(infos) != 20 or sum(x.file_size for x in infos) > 2097152:
                raise ValueError("STAGE_PACKAGE_EXTENT")
            for info in infos:
                n, p = info.filename, PurePosixPath(info.filename)
                if (n in objects or info.is_dir() or p.is_absolute() or ".." in p.parts
                        or str(p) != n or "\\" in n or info.flag_bits & 1
                        or info.file_size > 524288):
                    raise ValueError("STAGE_MEMBER_DOMAIN")
                objects[n] = archive.read(info)
        manifest = json.loads(objects["PACKAGE_MEMBERS.json"])
        if manifest != {n: pin(b) for n, b in objects.items() if n != "PACKAGE_MEMBERS.json"}:
            raise ValueError("STAGE_ALL_PACKAGE_MEMBERS")
        if {n[len("account/"):] for n in objects if n.startswith("account/")} != set(FILES):
            raise ValueError("STAGE_EXACT_SIX_ACCOUNT_FILES")
        for name, expected in FILES.items():
            if pin(objects["account/" + name]) != expected:
                raise ValueError("STAGE_APPROVED_ACCOUNT_BYTES")
        protocol = json.loads(objects["account/PROTOCOL.json"])
        if (protocol["status"] != "FROZEN_FOR_ONE_PRIVATE_MATCHED_GD128_KAGGLE_REQUEST"
                or protocol["request_id"] != "wsp-matched-s48-gd128-4cbd-kaggle-v1"
                or protocol["payload"] != PAYLOAD):
            raise ValueError("STAGE_FINAL_FROZEN_ENTRY")
        target = BASE / "account"
        target.mkdir(mode=0o700, exist_ok=False); sync(BASE)
        for name in sorted(FILES):
            result["files"][name] = put(target / name, objects["account/" + name])
        if result["files"] != FILES:
            raise ValueError("STAGE_SIX_COMPLETE_SAVED_PINS")
        result.update(status="PREPARED", package_members=20, all_package_crc_sha=True,
                      source_commit="f2a435093f2761b4f0ddb0fe7a30b81c4fbd9922",
                      account_protocol=ENTRY, payload=PAYLOAD,
                      stage_root=str(BASE), account_alias_publicly_disclosed=False)
    except BaseException as exc:
        result["error"] = {"type": type(exc).__name__, "message": str(exc)[:2048]}
        put(BASE / "STAGE_FAILURE.txt", traceback.format_exc().encode()[:32768])
        raise
    finally:
        result.update(self_cpu_before_final=time.process_time(), wall_before_final=time.monotonic() - START,
                      final_receipt_and_process_exit_tail_unmeasured=True,
                      external_terminal_required=True)
        put(BASE / "STAGING_RESULT.json", encoded(result))
        print(json.dumps(result, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
