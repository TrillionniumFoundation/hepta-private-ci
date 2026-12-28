"""Exact source ZIP admission and create-only unpack; no imports of its members."""
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import time
import zipfile


def safe(path):
    path = Path(path)
    if not path.is_absolute() or ".." in path.parts or any(x.is_symlink() for x in (path, *path.parents)):
        raise ValueError("unsafe_unpack_path")
    return path


def unpack(root, zip_path, expected):
    started, cpu = time.monotonic(), time.process_time()
    root, zip_path = safe(root), safe(zip_path)
    if not root.is_dir() or not zip_path.is_file() or zip_path.stat().st_size != expected["zip_bytes"]:
        raise ValueError("zip_path_or_extent")
    raw = zip_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected["zip_sha256"]:
        raise ValueError("zip_sha256_mismatch")
    names = expected["members"]
    top = {Path(n).parts[0] for n in names}
    if top != {"physical_owner_bundle_v4", "physical_transport_bundle_v7"}:
        raise ValueError("unexpected_bundle_roots")
    receipt_path = root / "PHYSICAL_V7_UNPACK_RESULT.json"
    for target in [receipt_path, *(root / n for n in top)]:
        safe(target)
        if target.exists() or target.is_symlink():
            raise ValueError("unpack_target_already_exists")
    payloads = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if archive.namelist() != sorted(names):
            raise ValueError("zip_member_set_or_order")
        for name, spec in names.items():
            rel, info = Path(name), archive.getinfo(name)
            if rel.is_absolute() or ".." in rel.parts or info.is_dir() or stat.S_ISLNK(info.external_attr >> 16):
                raise ValueError("zip_member_type")
            if info.file_size != spec["bytes"] or spec["bytes"] > 262144:
                raise ValueError("zip_member_extent")
            data = archive.read(name)
            if len(data) != spec["bytes"] or hashlib.sha256(data).hexdigest() != spec["sha256"]:
                raise ValueError("zip_member_sha256")
            payloads[name] = data
    for name in sorted(top): (root / name).mkdir(mode=0o700)
    for name, data in payloads.items():
        path = root / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        safe(path)
        with path.open("xb") as out:
            out.write(data); out.flush(); os.fsync(out.fileno())
        if path.read_bytes() != data: raise ValueError("unpack_readback_mismatch")
    for directory in sorted({(root / n).parent for n in payloads}, key=str):
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)
    result = {"schema":"pft.physical-ce.v7-unpack.v1", "zip_sha256":expected["zip_sha256"],
        "zip_bytes":len(raw), "members":names, "source_root":str(root),
        "all_member_bytes_read_back":True, "provider_execution_performed":False,
        "wall_seconds":time.monotonic()-started, "cpu_seconds":time.process_time()-cpu}
    record = (json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode()
    with receipt_path.open("xb") as out:
        out.write(record); out.flush(); os.fsync(out.fileno())
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    return {"path":str(receipt_path),"bytes":len(record),"sha256":hashlib.sha256(record).hexdigest(),"members":len(names)}


if __name__ == "__main__":
    print(json.dumps(unpack(sys.argv[1],sys.argv[2],json.loads(sys.argv[3])),sort_keys=True))
