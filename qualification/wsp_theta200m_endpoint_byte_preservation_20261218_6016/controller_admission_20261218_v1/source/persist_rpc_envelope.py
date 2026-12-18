"""Persist an exact bounded ASCII RPC envelope, append-only and idempotent by offset.
No response parsing, receiver invocation, network, archive or model operation.
A partial envelope remains named and is never represented as a complete ingress.
"""
import fcntl, hashlib, json, os, pathlib, re, stat, sys
ROOT = pathlib.Path("/tmp/wsp601614-theta-archive-recovery-20261218-v2/endpoints_transfer/batch_transport_v1/rpc_payloads")
MAX_TOTAL = 2 * 1024 * 1024
MIN_FREE = 64 * 1024 * 1024

def need(ok, message):
    if not ok:
        raise ValueError(message)

def main():
    need(len(sys.argv) == 5, "filename offset total ASCII segment")
    name, offset_s, total_s, segment = sys.argv[1:]
    need(re.fullmatch(r"batch_[0-9]{4,}_attempt_[0-9]{4,}\.json", name) is not None, "fixed basename")
    offset, total = int(offset_s), int(total_s)
    data = segment.encode("ascii")
    need(0 < len(data) <= 60000 and 0 <= offset < total <= MAX_TOTAL and offset + len(data) <= total, "bounded segment")
    v = os.statvfs(ROOT)
    need(v.f_bavail * v.f_frsize >= MIN_FREE + len(data), "unchanged 64MiB floor")
    directory = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    fd = None
    try:
        flags = os.O_RDWR | os.O_NOFOLLOW
        if offset == 0:
            try:
                fd = os.open(name, flags | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=directory)
                os.fsync(directory)
            except FileExistsError:
                fd = os.open(name, flags, dir_fd=directory)
        else:
            fd = os.open(name, flags, dir_fd=directory)
        fcntl.flock(fd, fcntl.LOCK_EX)
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= total, "regular single-link bounded envelope")
        appended = False
        if before.st_size == offset:
            wrote = os.pwrite(fd, data, offset)
            need(wrote == len(data), "complete append; a partial failed append must be retained")
            os.fsync(fd)
            appended = True
        else:
            need(before.st_size >= offset + len(data), "no hole or partial overwrite")
        need(os.pread(fd, len(data), offset) == data, "exact segment readback")
        after = os.fstat(fd)
        complete = after.st_size == total
        result = {"path": str(ROOT/name), "offset": offset, "segment_bytes": len(data),
                  "segment_sha256": hashlib.sha256(data).hexdigest(), "appended": appended,
                  "stored_bytes": after.st_size, "expected_bytes": total, "complete": complete,
                  "dev": after.st_dev, "inode": after.st_ino}
        if complete:
            raw = os.pread(fd, total, 0)
            need(len(raw) == total, "complete envelope readback")
            result["sha256"] = hashlib.sha256(raw).hexdigest()
        print(json.dumps(result, sort_keys=True))
    finally:
        if fd is not None:
            os.close(fd)
        os.close(directory)

if __name__ == "__main__":
    main()
