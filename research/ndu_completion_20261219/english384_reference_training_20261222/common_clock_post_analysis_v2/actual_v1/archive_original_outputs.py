import os, sys, json, time, stat, hashlib, gzip
START = time.monotonic()
LIMIT = START + 100
opened = []
written = []
def need(value, message):
    if not value:
        raise RuntimeError(message)
def clock():
    need(time.monotonic() < LIMIT, "bounded archive deadline")
def unique(items):
    obj = {}
    for key, value in items:
        need(key not in obj, "duplicate JSON key")
        obj[key] = value
    return obj
def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_uid, s.st_gid, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns]
def parent(path):
    need(path.startswith("/") and all(x not in ("", ".", "..") for x in path.split("/")[1:]), "absolute canonical path")
    parts = path.split("/")[1:]
    fd = os.open("/", os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
    try:
        for part in parts[:-1]:
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=fd)
            os.close(fd)
            fd = nxt
        return fd, parts[-1]
    except BaseException:
        os.close(fd)
        raise
def read(path, expected):
    clock()
    directory, name = parent(path)
    fd = None
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=directory)
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_uid == os.getuid(), "owned regular input")
        need(before.st_size == expected["size"], "fixed input size")
        version = ":".join(str(x) for x in (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns))
        need("version" not in expected or version == expected["version"], "original input version when already observed")
        chunks = []
        remaining = before.st_size
        while remaining:
            clock()
            part = os.read(fd, min(1 << 20, remaining))
            need(bool(part), "complete input read")
            chunks.append(part)
            remaining -= len(part)
        need(os.read(fd, 1) == b"", "input EOF")
        raw = b"".join(chunks)
        need(stamp(before) == stamp(os.fstat(fd)), "input stable while read")
        need(pin(raw) == {"bytes": expected["size"], "sha256": expected["sha256"]}, "whole input SHA")
        return raw, stamp(before)
    finally:
        if fd is not None:
            os.close(fd)
        os.close(directory)
def put(directory, name, raw):
    clock()
    need(len(raw) <= 8 << 20, "bounded transport output")
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600, dir_fd=directory)
    try:
        view = memoryview(raw)
        offset = 0
        while offset < len(view):
            clock()
            count = os.write(fd, view[offset:offset+(1 << 20)])
            need(count > 0, "complete archive write")
            offset += count
        os.fsync(fd)
    finally:
        os.close(fd)
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=directory)
    try:
        h = hashlib.sha256()
        total = 0
        while True:
            clock()
            part = os.read(fd, 1 << 20)
            if not part:
                break
            total += len(part)
            h.update(part)
        need({"bytes": total, "sha256": h.hexdigest()} == pin(raw), "transport complete readback")
    finally:
        os.close(fd)
    written.append(name)
    return pin(raw)
raw_config = sys.stdin.buffer.read(16385)
need(len(raw_config) <= 16384 and len(sys.argv) == 2, "bounded fixed config")
need(hashlib.sha256(raw_config).hexdigest() == sys.argv[1], "exact config SHA")
cfg = json.loads(raw_config, object_pairs_hook=unique)
need(set(cfg) == {"host", "inputs", "destination", "original_H"}, "fixed config keys")
need(cfg["host"] == "rog" and set(cfg["inputs"]) == set(["COMPILED_LR_AND_LEDGER.json","DEPLOYMENT_MARGIN_DIAGNOSIS.json","EPOCH_BEFORE.json","EPOCH_OBSERVATIONS.json","FINAL_GRADIENT_AND_GAP.json","OUTPUT_MANIFEST.json","POST_ANALYSIS.json","REGRET_ATTRIBUTION.json","RESULT.json","SCIENCE_STATE.json"]), "fixed host and ten original post outputs")
base = "/dev/shm/ndu-english384-common-clock-post-282018167c22-v1/run_v1/"
dest = "/home/qian-qi/.cache/ndu-post-artifacts-282018167c22-v1"
need(cfg["destination"] == dest and all(v["path"] == base+k for k,v in cfg["inputs"].items()), "fixed install transport paths")
need(sum(v["size"] for v in cfg["inputs"].values()) <= 24 << 20, "fixed input bytes cap")
files = {}
before = {}
for name, info in cfg["inputs"].items():
    raw, meta = read(info["path"], info)
    files[name] = {"pin": pin(raw), "utf8": raw.decode("utf-8"), "metadata": meta}
    need(files[name]["utf8"].encode("utf-8") == raw, "lossless UTF8")
    before[name] = meta
bundle = json.dumps({"schema":"hepta.original-post-output-bundle.v1", "host":cfg["host"], "original_H":cfg["original_H"], "files":files}, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"
need(len(bundle) <= 32 << 20, "raw bundle cap")
archive = gzip.compress(bundle, compresslevel=6, mtime=0)
directory, leaf = parent(dest)
out = None
try:
    os.mkdir(leaf, 0o700, dir_fd=directory)
    out = os.open(leaf, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC, dir_fd=directory)
    compressed_pin = put(out, "ORIGINAL_OUTPUTS.json.gz", archive)
    for name, info in cfg["inputs"].items():
        raw, meta = read(info["path"], info)
        need(meta == before[name] and raw.decode("utf-8") == files[name]["utf8"], "unchanged complete original after archive")
    receipt = {"schema":"hepta.original-post-output-archive.v1", "host":cfg["host"], "original_H":cfg["original_H"], "passed":True, "archive":compressed_pin, "uncompressed":pin(bundle), "input_pins":{k:v["pin"] for k,v in files.items()}, "original_files_unchanged":True, "input_whole_reads":20, "science_calls":0, "wall_seconds":time.monotonic()-START}
    receipt_raw = json.dumps(receipt, sort_keys=True, separators=(",", ":")).encode() + b"\n"
    receipt_pin = put(out, "ARCHIVE_RECEIPT.json", receipt_raw)
    os.fsync(out)
    os.fsync(directory)
finally:
    if out is not None:
        os.close(out)
    os.close(directory)
print(json.dumps({"passed":True, "destination":dest, "receipt":receipt, "receipt_pin":receipt_pin, "created":written}, sort_keys=True, separators=(",", ":")))
