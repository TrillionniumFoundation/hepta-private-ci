"""Losslessly preserve the 14 fixed observation files; no model or build action."""
import hashlib, io, json, os, stat, sys, time, zipfile

CFG = json.loads("{\"root\":\"/home/qian-qi/.cache/ndu-agentd-warm-observation-282018167c22-v1\",\"source\":\"/home/qian-qi/.cache/ndu-agentd-warm-observation-282018167c22-v1/run_v1\",\"output\":\"/home/qian-qi/.cache/ndu-agentd-warm-observation-282018167c22-v1/archive_v1\",\"pins\":{\"CACHE_AFTER.json\":{\"bytes\":17579194,\"sha256\":\"07b1ba3261d795492578ee27188f2c9f2135181ed16df9fc55655f3c734f8c63\"},\"CACHE_BEFORE.json\":{\"bytes\":17579194,\"sha256\":\"03aba7f55a95c53d3b4a6678f25d00719ff7919ac6f2793af1919a08498c8bf8\"},\"INPUTS_AFTER.json\":{\"bytes\":11972,\"sha256\":\"bf17d2dce80734573ce3670cfe0b0224761a1794923ba2bdbd2fd7377b29b5a9\"},\"INPUTS_BEFORE.json\":{\"bytes\":11972,\"sha256\":\"bf17d2dce80734573ce3670cfe0b0224761a1794923ba2bdbd2fd7377b29b5a9\"},\"PROCESS_AFTER.json\":{\"bytes\":33941,\"sha256\":\"3f053515248814d9198d5b2da5905fbc93c9da509bc476576cd5931381b558cf\"},\"PROCESS_BEFORE.json\":{\"bytes\":33941,\"sha256\":\"47a3d203e28fc3948aaec54b6f822385e5f8a08174f18896e5ca89f4220516e4\"},\"RESULT.json\":{\"bytes\":10827,\"sha256\":\"2e413fd8531850d8968d709672402b86455d2f0b090613b4cb6415ae6fe0a54f\"},\"SOURCE_AFTER.json\":{\"bytes\":4776868,\"sha256\":\"3372a005302bed46039a2505da17239cc1395a00817008b366f58b3a30b3b7ac\"},\"SOURCE_BEFORE.json\":{\"bytes\":4776868,\"sha256\":\"6d15d2436feb92fe19e445e88dd1e4458a044fc5928d60490413ed2740cbae2f\"},\"TARGET_AFTER.json\":{\"bytes\":2500564,\"sha256\":\"928321104274fff0e56b3c2926d81dd47a404c417e2122b66f5300f12a0c7262\"},\"TARGET_BEFORE.json\":{\"bytes\":2500564,\"sha256\":\"a231dbc23a727836768061e611ad67aab854542da5c67a2a851bd02bcc84f139\"},\"TMP_AFTER.json\":{\"bytes\":748,\"sha256\":\"871ef5767394f9315b1e28da1371af902721f016a2ffaf9e84551660d208785e\"},\"TMP_BEFORE.json\":{\"bytes\":748,\"sha256\":\"52aadbb46ce3104738a110674b296477cbdde4ae2af695cf1cc3b81487dc5aac\"},\"OUTPUT_MANIFEST.json\":{\"bytes\":1553,\"sha256\":\"e9a7305f209f1c022b805e83438f9d82251f3006aeee7ec7c4b3c21f5d6743b0\"}},\"work_seconds\":100,\"read_cap\":268435456,\"write_cap\":67108864}")
START = time.monotonic()
IO = {"read_bytes": 0, "read_calls": 0, "write_bytes": 0, "write_calls": 0}
OPEN = {}
CLEANUP = []
FIRST = None
BEFORE = {}
AFTER = {}
MEMBERS = {}
ARCHIVE = None

def check():
    if time.monotonic() - START > CFG["work_seconds"]:
        raise RuntimeError("archive_work_deadline")

def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid,
            s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]

def add(key, fd):
    if key in OPEN:
        os.close(fd)
        raise RuntimeError("duplicate_owned_fd")
    OPEN[key] = fd
    return fd

def close(key):
    fd = OPEN.pop(key, None)
    if fd is not None:
        try:
            os.close(fd)
        except BaseException as e:
            CLEANUP.append({"key": key, "type": type(e).__name__, "message": str(e)})

def read(fd, n):
    check()
    if n < 0 or IO["read_bytes"] + n > CFG["read_cap"]:
        raise RuntimeError("archive_read_cap")
    out = os.read(fd, n)
    IO["read_bytes"] += len(out)
    IO["read_calls"] += 1
    return out

def write(fd, data):
    check()
    if IO["write_bytes"] + len(data) > CFG["write_cap"]:
        raise RuntimeError("archive_write_cap")
    view = memoryview(data)
    done = 0
    while done < len(view):
        check()
        n = os.write(fd, view[done:])
        if n <= 0:
            raise RuntimeError("archive_zero_write")
        IO["write_bytes"] += n
        IO["write_calls"] += 1
        done += n
    return done

class CountedFile(io.RawIOBase):
    def __init__(self, fd):
        super().__init__()
        self.fd = fd
    def seekable(self):
        return True
    def readable(self):
        return True
    def writable(self):
        return True
    def seek(self, off, whence=os.SEEK_SET):
        check()
        return os.lseek(self.fd, off, whence)
    def tell(self):
        return os.lseek(self.fd, 0, os.SEEK_CUR)
    def read(self, n=-1):
        if n is None or n < 0:
            n = os.fstat(self.fd).st_size - self.tell()
        return read(self.fd, n)
    def readinto(self, buf):
        b = self.read(len(buf))
        buf[:len(b)] = b
        return len(b)
    def write(self, data):
        return write(self.fd, data)

def source(name, sink=None):
    pin = CFG["pins"][name]
    fd = add("source_member", os.open(name, os.O_RDONLY | os.O_NOFOLLOW,
                                      dir_fd=OPEN["source_dir"]))
    try:
        s = os.fstat(fd)
        if (not stat.S_ISREG(s.st_mode) or s.st_nlink != 1
                or stat.S_IMODE(s.st_mode) != 0o600 or s.st_size != pin["bytes"]):
            raise RuntimeError("source_file_contract:" + name)
        meta = stamp(s)
        if stamp(os.stat(name, dir_fd=OPEN["source_dir"], follow_symlinks=False)) != meta:
            raise RuntimeError("source_initial_path:" + name)
        h = hashlib.sha256()
        count = 0
        while count < pin["bytes"]:
            b = read(fd, min(65536, pin["bytes"] - count))
            if not b:
                raise RuntimeError("source_short:" + name)
            count += len(b)
            h.update(b)
            if sink is not None:
                sink.write(b)
        if read(fd, 1):
            raise RuntimeError("source_extra:" + name)
        if h.hexdigest() != pin["sha256"]:
            raise RuntimeError("source_sha:" + name)
        if stamp(os.fstat(fd)) != meta:
            raise RuntimeError("source_fd_changed:" + name)
        if stamp(os.stat(name, dir_fd=OPEN["source_dir"], follow_symlinks=False)) != meta:
            raise RuntimeError("source_path_changed:" + name)
        return meta
    finally:
        close("source_member")

def main():
    global ARCHIVE
    if os.path.realpath(CFG["source"]) != CFG["source"]:
        raise RuntimeError("source_directory_alias")
    sd = add("source_dir", os.open(CFG["source"], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW))
    source_meta = stamp(os.fstat(sd))
    if set(os.listdir(sd)) != set(CFG["pins"]):
        raise RuntimeError("source_membership")
    os.mkdir(CFG["output"], 0o700)
    od = add("output_dir", os.open(CFG["output"], os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW))
    fd = add("archive", os.open("ORIGINAL_OUTPUTS.zip",
        os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=od))
    counted = CountedFile(fd)
    with zipfile.ZipFile(counted, "w", compression=zipfile.ZIP_DEFLATED,
                         compresslevel=6, allowZip64=False) as archive:
        for name in sorted(CFG["pins"]):
            check()
            zi = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = (stat.S_IFREG | 0o600) << 16
            with archive.open(zi, "w") as entry:
                BEFORE[name] = source(name, entry)
    os.fsync(fd)
    if CLEANUP:
        raise RuntimeError("source_close_error")
    counted.seek(0)
    with zipfile.ZipFile(counted, "r") as archive:
        if sorted(archive.namelist()) != sorted(CFG["pins"]):
            raise RuntimeError("zip_membership")
        for name, pin in sorted(CFG["pins"].items()):
            h = hashlib.sha256()
            n = 0
            with archive.open(name, "r") as entry:
                while True:
                    check()
                    b = entry.read(65536)
                    if not b:
                        break
                    n += len(b)
                    if n > pin["bytes"]:
                        raise RuntimeError("zip_member_overflow:" + name)
                    h.update(b)
            if n != pin["bytes"] or h.hexdigest() != pin["sha256"]:
                raise RuntimeError("zip_roundtrip:" + name)
            MEMBERS[name] = dict(pin, crc_verified=True, raw_bytes_equal=True)
    for name in sorted(CFG["pins"]):
        AFTER[name] = source(name)
        if AFTER[name] != BEFORE[name]:
            raise RuntimeError("source_after_metadata:" + name)
    if stamp(os.fstat(sd)) != source_meta or set(os.listdir(sd)) != set(CFG["pins"]):
        raise RuntimeError("source_directory_changed")
    os.lseek(fd, 0, os.SEEK_SET)
    digest = hashlib.sha256()
    total = 0
    while True:
        b = read(fd, 65536)
        if not b:
            break
        total += len(b)
        digest.update(b)
    fs = os.fstat(fd)
    if total != fs.st_size or not stat.S_ISREG(fs.st_mode) or fs.st_nlink != 1:
        raise RuntimeError("archive_file_contract")
    ARCHIVE = {"path": CFG["output"] + "/ORIGINAL_OUTPUTS.zip",
               "bytes": total, "sha256": digest.hexdigest(), "metadata": stamp(fs)}
    close("archive")
    os.fsync(od)
    close("source_dir")
    if CLEANUP:
        raise RuntimeError("archive_cleanup_errors")

try:
    main()
except BaseException as e:
    FIRST = {"type": type(e).__name__, "message": str(e)}
finally:
    for key in list(OPEN):
        if key != "output_dir":
            close(key)
    if CLEANUP and FIRST is None:
        FIRST = {"type": "RuntimeError", "message": "archive_cleanup_errors"}

result = {"schema": "hepta.agentd-observation.lossless-pack.v1",
          "complete": FIRST is None and len(MEMBERS) == len(CFG["pins"]),
          "source": CFG["source"], "archive": ARCHIVE, "members": MEMBERS,
          "before": BEFORE, "after": AFTER, "first_error": FIRST,
          "cleanup_errors": list(CLEANUP), "IO_before_receipt": dict(IO),
          "source_writes": 0, "model_calls": 0, "Cargo_calls": 0}
receipt_error = None
try:
    raw = (json.dumps(result, sort_keys=True, separators=(",", ":")) + "\n").encode()
    if len(raw) > 65536:
        raise RuntimeError("receipt_size")
    if "output_dir" not in OPEN:
        raise RuntimeError("output_directory_unavailable")
    fd = add("receipt", os.open("PACK_RESULT.json",
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=OPEN["output_dir"]))
    write(fd, raw)
    os.fsync(fd)
    close("receipt")
    os.fsync(OPEN["output_dir"])
except BaseException as e:
    receipt_error = {"type": type(e).__name__, "message": str(e)}
finally:
    for key in list(OPEN):
        close(key)
ok = result["complete"] and not CLEANUP and receipt_error is None
print(json.dumps({"complete": ok, "archive": ARCHIVE,
                  "receipt_error": receipt_error, "cleanup_errors": CLEANUP},
                 sort_keys=True, separators=(",", ":")), flush=True)
sys.exit(0 if ok else 1)
