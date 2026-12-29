import ast
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import stat
import sys
import time
import traceback
import zipfile

WORKSPACE = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-natural400-encoder-prefix-recovery-29c21622-20261226-v2r3")
PACKET = Path(str(WORKSPACE) + ".SOURCE_PACKET.json")
PACKET_SHA = "a2c042388883b50c076a10ea147ea088b532dbe1cf943be61118325413f3395e"
SOURCE_SHA = "04aba3bedd41cc7fab5dba4161156b0eacbf4ca0aed99fa87a5a5fd34270c88d"
started = time.monotonic()
rows, ast_rows, errors = [], [], []
body_passed = False
job_before = os.environ.get("HEPTA_RUNTIME_JOB_ID")
other_hepta = sorted(k for k in os.environ if k.startswith("HEPTA_") and k != "HEPTA_RUNTIME_JOB_ID")

def digest(data):
    return hashlib.sha256(data).hexdigest()

def require(ok, message):
    if not ok:
        raise ValueError(message)

def read_regular(path):
    st = path.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1, "Expected single-link regular file: " + str(path))
    data = path.read_bytes()
    after = path.lstat()
    require((st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns) ==
            (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "Read identity changed: " + str(path))
    return data

def write_all(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(data)
        while view:
            count = os.write(fd, view)
            if count <= 0:
                raise OSError("Non-positive write")
            view = view[count:]
        os.fsync(fd)
    finally:
        os.close(fd)
    require(read_regular(path) == data, "Byte readback mismatch: " + str(path))
    return {"path": str(path), "bytes": len(data), "sha256": digest(data)}

def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")

def sync_dir(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

raw = read_regular(PACKET)
require(len(raw) == 498917 and digest(raw) == PACKET_SHA, "Source packet mismatch")
packet = json.loads(raw)
require(packet["workspace"] == str(WORKSPACE), "Unexpected owned workspace")
require(packet["source_root"] == str(WORKSPACE / "source"), "Unexpected source root")
files = packet["source_files"]
require(type(files) is dict and len(files) == 52, "Expected exactly 52 source members")
require(packet["source_only"] is True and packet["execution_authorized"] is False, "Source-only packet required")
require(digest(files["SOURCE_MANIFEST.json"].encode("utf-8")) == SOURCE_SHA, "Manifest identity")
mf = json.loads(files["SOURCE_MANIFEST.json"])
members = {row["path"]: row for row in mf["members"]}
require(set(members) == set(files) - {"SOURCE_MANIFEST.json"}, "Manifest set mismatch")
for name, text in files.items():
    p = PurePosixPath(name)
    require(type(name) is str and not p.is_absolute() and all(part not in ("", ".", "..") for part in p.parts),
            "Invalid source relative path")
    require(type(text) is str, "Source must be exact UTF-8 text")
    if name in members:
        value = text.encode("utf-8")
        require(len(value) == members[name]["bytes"] and digest(value) == members[name]["sha256"],
                "Manifest member mismatch: " + name)

require(type(mf["members"]) is list and len(mf["members"]) == 51, "Root manifest list ABI")
require(all(type(row) is dict and set(row) == {"path", "bytes", "sha256"} for row in mf["members"]), "Root row ABI")
vendor = json.loads(files["vendor_encoder_v3/SOURCE_MANIFEST.json"])
require(type(vendor["members"]) is list and len(vendor["members"]) == 29, "Vendor manifest list ABI")
require(all(type(row) is dict and set(row) == {"path", "bytes", "sha256"} for row in vendor["members"]), "Vendor row ABI")
vm = {row["path"]: row for row in vendor["members"]}
require(len(vm) == 29 and set(vm) == {n[len("vendor_encoder_v3/"):] for n in files if n.startswith("vendor_encoder_v3/")} - {"SOURCE_MANIFEST.json"}, "Vendor set")
for n,r in vm.items():
    v = files["vendor_encoder_v3/" + n].encode("utf-8")
    require(type(r["bytes"]) is int and len(v) == r["bytes"] and digest(v) == r["sha256"], "Vendor identity")
require(set(packet["metadata_files"]) == {"OPERATOR_REQUEST_TEMPLATE.json"}, "Metadata set")
source_before = {n: {"bytes": len(v.encode("utf-8")), "sha256": digest(v.encode("utf-8"))} for n,v in files.items()}

require(not WORKSPACE.exists(), "Create-only workspace already exists")
WORKSPACE.mkdir(mode=0o700)
prep = WORKSPACE / "preparation"
prep.mkdir()
src = WORKSPACE / "source"
src.mkdir()
try:
    require(not other_hepta, "Unexpected HEPTA environment names")
    write_all(WORKSPACE / "SOURCE_PACKET.original.json", raw)
    write_all(prep / "STATIC_SCRIPT.original.py", sys.orig_argv[sys.orig_argv.index("-c") + 1].encode("utf-8"))
    for name in sorted(files):
        value = files[name].encode("utf-8")
        row = write_all(src / name, value)
        row["relative_path"] = name
        rows.append(row)
        if name.endswith(".py"):
            tree = ast.parse(value.decode("utf-8"), filename=name, mode="exec")
            compile(tree, name, "exec", dont_inherit=True, optimize=0)
            ast_rows.append({"path": name, "sha256": row["sha256"], "ast_compile_only": True})
    require(len(ast_rows) == 31, "Expected exactly 31 Python source files")
    for name, value in sorted(packet["metadata_files"].items()):
        p = PurePosixPath(name)
        require(not p.is_absolute() and len(p.parts) == 1, "Unsafe metadata path")
        write_all(prep / name, value.encode("utf-8"))
    for directory in (src / "vendor_encoder_v3", src, prep, WORKSPACE):
        sync_dir(directory)
    source_after = {}
    for n in sorted(files):
        v = read_regular(src / n)
        source_after[n] = {"bytes": len(v), "sha256": digest(v)}
    require(source_after == source_before, "Full source before/after mismatch")
    write_all(prep / "SOURCE_BEFORE_AFTER.json", json_bytes({"schema": "natural400.encoder-prefix-recovery.static-source-before-after.v1", "candidate_revision": "v2r3", "equal": True, "members": 52, "root_members": 51, "vendor_members": 29, "members_ABI": "list:path/bytes/sha256", "metadata_members": ["OPERATOR_REQUEST_TEMPLATE.json"], "before": source_before, "after": source_after}))
    require(os.environ.get("HEPTA_RUNTIME_JOB_ID") == job_before, "Job identity changed")
    body_passed = True
except BaseException as exc:
    errors.append({"stage": "materialize_or_ast", "type": type(exc).__name__, "message": str(exc),
                   "traceback": traceback.format_exc()})
usage = resource.getrusage(resource.RUSAGE_SELF)
process = {"schema": "natural400.encoder-prefix-recovery.static-process.v1",
           "status": "PASSED" if body_passed else "FAILED",
           "job_before": job_before, "job_after": os.environ.get("HEPTA_RUNTIME_JOB_ID"),
           "other_hepta_names": other_hepta, "wall_seconds": time.monotonic() - started,
           "cpu_user_seconds": usage.ru_utime, "cpu_system_seconds": usage.ru_stime,
           "max_rss_kib": usage.ru_maxrss, "candidate_imports": 0, "candidate_calls": 0,
           "model_calls": 0, "network_calls": 0, "target_reads": 0,
           "packet": {"bytes": len(raw), "sha256": digest(raw)}, "source_manifest_sha256": SOURCE_SHA,
           "completed_source_members": len(rows), "python_ast_compile_count": len(ast_rows),
           "errors": list(errors)}
for name, value in (("STATIC_PROCESS.original.json", process),
                    ("STATIC_RESULT.json", {"schema": "natural400.encoder-prefix-recovery.static-result.v1",
                                            "passed": body_passed, "source_members": rows,
                                            "python_ast_compile": ast_rows, "process": process})):
    try:
        write_all(prep / name, json_bytes(value))
    except BaseException as exc:
        errors.append({"stage": "write_" + name, "type": type(exc).__name__, "message": str(exc)})
archive_record = None
try:
    archive = WORKSPACE / "SOURCE_STATIC.original.zip"
    payload = sorted(p for p in WORKSPACE.rglob("*") if p.is_file() and p != archive)
    with zipfile.ZipFile(archive, mode="x", compression=zipfile.ZIP_STORED, allowZip64=False) as z:
        for path in payload:
            z.writestr(path.relative_to(WORKSPACE).as_posix(), read_regular(path))
    with archive.open("rb") as f:
        os.fsync(f.fileno())
    with zipfile.ZipFile(archive) as z:
        require(z.testzip() is None, "Static archive CRC mismatch")
        require(len(z.infolist()) == len(payload), "Archive membership mismatch")
        for path in payload:
            require(z.read(path.relative_to(WORKSPACE).as_posix()) == read_regular(path), "Archive payload mismatch")
    data = read_regular(archive)
    archive_record = {"path": str(archive), "bytes": len(data), "sha256": digest(data),
                      "members": len(payload), "crc_and_member_bytes_verified": True}
except BaseException as exc:
    errors.append({"stage": "static_archive", "type": type(exc).__name__, "message": str(exc)})
receipt = {"schema": "natural400.encoder-prefix-recovery.static-receipt.v1",
           "passed": body_passed and not errors, "source_root": str(src),
           "source_manifest_sha256": SOURCE_SHA, "packet_sha256": PACKET_SHA,
           "completed_source_members": len(rows), "python_ast_compile_count": len(ast_rows),
           "source_only": True, "candidate_imports": 0, "model_calls": 0, "target_reads": 0,
           "archive": archive_record, "errors": errors}
try:
    write_all(WORKSPACE / "STATIC_RECEIPT.json", json_bytes(receipt))
    sync_dir(WORKSPACE)
except BaseException as exc:
    errors.append({"stage": "receipt", "type": type(exc).__name__, "message": str(exc)})
print(json.dumps({"passed": body_passed and not errors, "source_root": str(src),
                  "source_manifest_sha256": SOURCE_SHA, "members": len(rows),
                  "ast_compile": len(ast_rows), "archive": archive_record, "errors": errors},
                 ensure_ascii=False, sort_keys=True), flush=True)
sys.exit(0 if body_passed and not errors else 1)

