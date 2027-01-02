"""R2 create-only source staging. No Node, SDK, model, fixture or target import."""
import os
import sys
import stat
import time
import json
import hashlib
import zlib
import ast
import resource
import signal
from pathlib import PurePosixPath

ROOT = "/home/qian-qi/HeptaRuntimeTasks/wsp-original379-u2432-bd719729-v2"
PAYLOAD = ROOT + ".SOURCE_TRANSPORT.json.zlib"
PAYLOAD_BYTES = 103331
PAYLOAD_SHA = "ac38ea9235ee28f2b93076f631f57edef7664461ec3f87160d7ff432bb4c46a7"
RAW_BYTES = 635542
RAW_SHA = "48d39687ecead9e299242ccaf03b28792ae362eb6c99f1cf02a2e60b0d7b7d3f"
FREEZE_SHA = "62693f9b6806a74d7a4873a3449d768da4bf5f9cb6e94d04160310cd9d73b4c6"
SOURCE_TREE = "737f0360e7e8015210ec6e7d5e54a9c22af0de2b"
PYTHON = "/home/qian-qi/.local/share/ndu-natural-residual-env-recovery-ca8ebade3ce1-v3/venv/bin/python"
PYTHON_BYTES = 8020928
PYTHON_SHA = "e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f"
START = time.monotonic_ns()
FDS = {}
ROOT_FD = None
WRITTEN = 0

def need(ok, message):
    if not ok:
        raise ValueError(message)

def ident(s):
    return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)

def due():
    need(time.monotonic_ns() - START < 24000000000, "STAGE_WORK_CHECKPOINT")

def allwrite(fd, raw):
    at = 0
    while at < len(raw):
        n = os.write(fd, raw[at:at + 65536])
        need(n > 0, "ZERO_WRITE")
        at += n

def read_bound(name, amount, expected, collect=True):
    due()
    need(os.path.isabs(name) and os.path.normpath(name) == name and
         os.path.realpath(name) == name, "CANONICAL_BOUND_INPUT")
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        a, named = os.fstat(fd), os.lstat(name)
        need(stat.S_ISREG(a.st_mode) and stat.S_ISREG(named.st_mode) and
             a.st_size == amount and ident(a) == ident(named), "INPUT_EXTENT_IDENTITY")
        h = hashlib.sha256()
        at, parts = 0, []
        while at < amount:
            due()
            part = os.read(fd, min(65536, amount - at))
            need(bool(part), "INPUT_EOF")
            at += len(part)
            h.update(part)
            if collect:
                parts.append(part)
        need(os.read(fd, 1) == b"", "INPUT_TRAILING_BYTES")
        z, named_z = os.fstat(fd), os.lstat(name)
        need(stat.S_ISREG(z.st_mode) and stat.S_ISREG(named_z.st_mode) and
             ident(a) == ident(z) == ident(named_z) and os.path.realpath(name) == name and
             h.hexdigest() == expected, "INPUT_STABLE_FULL_SHA")
        return b"".join(parts) if collect else None
    finally:
        os.close(fd)

def parent_for(relative):
    parts = relative.split("/")
    fd = ROOT_FD
    prefix = ""
    for part in parts[:-1]:
        prefix = part if not prefix else prefix + "/" + part
        if prefix not in FDS:
            os.mkdir(part, 0o700, dir_fd=fd)
            FDS[prefix] = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
        fd = FDS[prefix]
    return fd, parts[-1]

def save(relative, raw):
    global WRITTEN
    due()
    need(len(raw) <= 1048576 and WRITTEN + len(raw) <= 1048576, "STAGE_TOTAL_BYTE_CAP")
    parent, name = parent_for(relative)
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
    WRITTEN += len(raw)
    try:
        allwrite(fd, raw)
        os.fsync(fd)
    finally:
        os.close(fd)
    need(read_bound(ROOT + "/" + relative, len(raw), hashlib.sha256(raw).hexdigest()) == raw,
         "SOURCE_IMMEDIATE_READBACK")

def main():
    global ROOT_FD
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
    resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
    resource.setrlimit(resource.RLIMIT_FSIZE, (2097152, 2097152))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.alarm(25)
    need(len(sys.argv) == 1 and sys.executable == PYTHON, "FIXED_STAGE_INVOCATION")
    read_bound(PYTHON, PYTHON_BYTES, PYTHON_SHA, collect=False)
    packed = read_bound(PAYLOAD, PAYLOAD_BYTES, PAYLOAD_SHA)
    dec = zlib.decompressobj()
    raw = dec.decompress(packed, RAW_BYTES + 1)
    need(dec.eof and not dec.unused_data and not dec.unconsumed_tail and len(raw) == RAW_BYTES
         and hashlib.sha256(raw).hexdigest() == RAW_SHA, "ONE_ZLIB_FRAME_EXACT_RAW")
    data = json.loads(raw)
    need(data.get("schema") == "hepta.original379.r2.source-transport.v1" and
         data.get("source_root") == ROOT and data.get("source_tree") == SOURCE_TREE and
         data.get("source_freeze_sha256") == FREEZE_SHA and
         data.get("generation_admitted") is False and data.get("scientific_execution_admitted") is False,
         "FIXED_SOURCE_TRANSPORT")
    rows = data["files"]
    need(type(rows) is list and len(rows) == 43, "FIXED_SOURCE_COUNT")
    checked, names = [], set()
    parsed = 0
    for row in rows:
        name = row["path"]
        need(type(name) is str and name and not name.startswith("/") and
             "\\" not in name and "\x00" not in name and
             all(x not in ("", ".", "..") for x in name.split("/")) and
             str(PurePosixPath(name)) == name and name not in names, "RELATIVE_SOURCE_NAME")
        names.add(name)
        need(type(row["text"]) is str and type(row["bytes"]) is int and row["bytes"] >= 0,
             "SOURCE_ROW_TYPES")
        body = row["text"].encode("utf8")
        need(len(body) == row["bytes"] and len(body) <= 1048576 and
             hashlib.sha256(body).hexdigest() == row["sha256"], "SOURCE_BYTES")
        if name.endswith(".py"):
            ast.parse(body, filename=name)
            parsed += 1
        checked.append((name, body, {"path": name, "bytes": len(body), "sha256": row["sha256"]}))
    need(sum(len(body) for _, body, _ in checked) == 579163 and parsed == 7, "SOURCE_TOTAL_AND_AST_COUNT")
    bound = {name: (body, desc) for name, body, desc in checked}
    freeze_raw = bound["SOURCE_FREEZE.json"][0]
    need(hashlib.sha256(freeze_raw).hexdigest() == FREEZE_SHA, "EXACT_FREEZE")
    freeze = json.loads(freeze_raw)
    need(freeze["revision"] == 2 and freeze["files_count"] == 41 and
         freeze["source_package_id"] == "wsp-original379-u2432-bd719729-v2" and
         freeze["generation_admitted"] is False and freeze["scientific_execution_admitted"] is False,
         "FALSE_SOURCE_FREEZE")
    need({r["path"] for r in freeze["files"]} | {"SOURCE_FREEZE.json", "MANIFEST.json"} == names,
         "EXACT_FREEZE_FILE_SET")
    for desc in freeze["files"]:
        actual = bound[desc["path"]][1]
        need(desc["bytes"] == actual["bytes"] and desc["sha256"] == actual["sha256"], "FREEZE_SOURCE_IDENTITY")
    parent, leaf = os.path.split(ROOT)
    need(os.path.realpath(parent) == parent and not os.path.lexists(ROOT), "CREATE_ONLY_ROOT")
    pfd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        due()
        os.mkdir(leaf, 0o700, dir_fd=pfd)
        ROOT_FD = os.open(leaf, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=pfd)
        intent = {"schema": "hepta.original379.r2.source-stage-intent.v1", "source_tree": SOURCE_TREE,
                  "transport_bytes": PAYLOAD_BYTES, "transport_sha256": PAYLOAD_SHA,
                  "raw_bytes": RAW_BYTES, "raw_sha256": RAW_SHA, "source_freeze_sha256": FREEZE_SHA,
                  "source_count": 43, "source_bytes": 579163, "Python_AST_only": parsed,
                  "Node_author_SDK_VM_native_H_calls": 0, "generation_admitted": False,
                  "scientific_execution_admitted": False, "automatic_retry": False}
        save("SOURCE_STAGING_INTENT.json", (json.dumps(intent, sort_keys=True, indent=2) + "\n").encode())
        for name, body, _ in checked:
            save(name, body)
        for name, body, desc in checked:
            need(read_bound(ROOT + "/" + name, desc["bytes"], desc["sha256"]) == body, "ALL_SOURCE_AFTER")
        result = {**intent, "schema": "hepta.original379.r2.source-stage-result.v1",
                  "status": "STAGED_ONLY", "files": [d for _, _, d in checked],
                  "elapsed_prefix_before_result_fsync_seconds": (time.monotonic_ns() - START) / 1000000000,
                  "external_exit_required": True}
        output = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
        save("SOURCE_STAGING_RESULT.json", output)
        for prefix in sorted(FDS, key=lambda s: (s.count("/"), s), reverse=True):
            os.fsync(FDS[prefix])
        os.fsync(ROOT_FD)
        os.fsync(pfd)
        due()
        answer = {"status": "STAGED_ONLY", "source_count": 43, "source_bytes": 579163,
                  "receipt_bytes": len(output), "receipt_sha256": hashlib.sha256(output).hexdigest(),
                  "source_freeze_sha256": FREEZE_SHA, "Python_AST_only": parsed,
                  "generated_programs": 0, "external_exit_required": True}
        allwrite(1, (json.dumps(answer, sort_keys=True) + "\n").encode())
    finally:
        for fd in FDS.values():
            os.close(fd)
        if ROOT_FD is not None:
            os.close(ROOT_FD)
        os.close(pfd)

if __name__ == "__main__":
    try:
        main()
    except BaseException as exc:
        try:
            msg = {"status": "SOURCE_STAGE_FAILED", "type": type(exc).__name__, "message": str(exc)[:256],
                   "reserved_source_and_receipt_bytes": WRITTEN, "generated_programs": 0,
                   "retain_partial_root": True, "automatic_retry": False}
            allwrite(2, (json.dumps(msg, sort_keys=True) + "\n").encode()[:2048])
        finally:
            raise SystemExit(1)
