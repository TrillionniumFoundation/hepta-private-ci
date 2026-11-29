import base64, hashlib, json, os, re, stat, sys, time
from pathlib import Path

ROOT = Path("/home/qq/.local/share/hepta-research/laya-s3-fixed-prefix-qualification-20261129-v2")
payload = json.loads(base64.b64decode(sys.argv[1], validate=True))
receipt_name = payload["receipt"]
assert re.fullmatch(r"[A-Z0-9_]+[.]json", receipt_name)
assert 1 <= len(payload["files"]) <= 8
assert len({x["name"] for x in payload["files"]}) == len(payload["files"])
started = time.monotonic()
root_fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
pins = []
def write_one(name, raw):
    assert re.fullmatch(r"[A-Z0-9_]+[.]json", name)
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=root_fd)
    try:
        view = memoryview(raw)
        while view:
            written = os.write(fd, view)
            assert written > 0
            view = view[written:]
        os.fsync(fd)
    finally:
        os.close(fd)
    os.fsync(root_fd)
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=root_fd)
    try:
        before = os.fstat(fd)
        assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1
        data = bytearray()
        while True:
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            data.extend(chunk)
        after = os.fstat(fd)
        assert (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
        assert bytes(data) == raw
    finally:
        os.close(fd)
    return {"path": str(ROOT / name), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
try:
    for row in payload["files"]:
        raw = base64.b64decode(row["base64"], validate=True)
        assert len(raw) == row["bytes"] and hashlib.sha256(raw).hexdigest() == row["sha256"]
        json.loads(raw)
        pins.append(write_one(row["name"], raw))
    receipt = {"schema": "hepta.laya.scorer3.final-binding-byte-preparation.v1",
               "status": "PASS_CREATE_ONLY_BYTES_NO_SCIENCE",
               "files": pins, "scientific_children": 0, "suffix_calls": 0,
               "encoder_calls": 0, "label_decodes": 0, "parameter_writes": 0,
               "wall_before_receipt_seconds": time.monotonic() - started}
    raw = (json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    published = write_one(receipt_name, raw)
    print(json.dumps({"status": receipt["status"], "receipt": published, "files": len(pins)}, allow_nan=False))
finally:
    os.close(root_fd)
