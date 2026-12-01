"""DRAFT PTQ ordinary owner: one fixed no-spawn scientific process.
Reuse the original supervisor with its sole explicit 32->64 MiB FSIZE change.
The legacy supervisor main/inventory are not invoked.
"""
import time
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import stat
import sys
import traceback
import zipfile

IDENTITY = "wsp-public-ptq-weight-only-local-4cbd-v1"
BASE = Path("/tmp/hepta_public_ptq_weight_only_local_20261201_v1")
SOURCE = BASE/"package"
INPUTS = BASE/"inputs"
OWNER = BASE/"owner"
SOURCE_FILES = ("execution/owner.py", "execution/observer.py", "execution/supervisor64.py")
WHOLE_CPU = 100
WHOLE_WALL = 150

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def raw_file(path, cap, expected=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_size > cap:
            raise ValueError("bounded regular owned object")
        with os.fdopen(fd, "rb", closefd=False) as f:
            raw = f.read(cap + 1)
        after = os.fstat(fd)
        if len(raw) > cap or any(getattr(before, k) != getattr(after, k)
            for k in ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")):
            raise ValueError("owned object changed")
        if expected is not None and pin(raw) != expected:
            raise ValueError("whole object identity: " + path.name)
        return raw
    finally:
        os.close(fd)

def write(path, obj):
    raw = (json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
    with path.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    return pin(raw)

def main():
    started = time.monotonic()
    if not sys.dont_write_bytecode:
        raise ValueError("Python -B required")
    request_path, request_sha = sys.argv[1:]
    request_raw = raw_file(Path(request_path), 65536)
    if hashlib.sha256(request_raw).hexdigest() != request_sha:
        raise ValueError("request SHA")
    q = json.loads(request_raw)
    if q != {"schema": "hepta.ptq.ordinary-request.v1", "request_id": IDENTITY,
             "source_root": str(SOURCE), "input_root": str(INPUTS), "owner_root": str(OWNER),
             "scientific_protocol": q.get("scientific_protocol"),
             "owner_protocol": q.get("owner_protocol")}:
        raise ValueError("fixed one request")
    science_raw = raw_file(SOURCE/"PROTOCOL.json", 65536, q["scientific_protocol"])
    science = json.loads(science_raw)
    owner_raw = raw_file(SOURCE/"OWNER_PROTOCOL.json", 65536, q["owner_protocol"])
    p = json.loads(owner_raw)
    if (p["status"] != "FROZEN_FOR_ONE_PUBLIC_PTQ_ORDINARY_EXECUTION"
            or p["request_id"] != IDENTITY or p["source_files"].keys() != set(SOURCE_FILES)
            or science["status"] != "FROZEN_FOR_ONE_PUBLIC_WEIGHT_ONLY_AUDIT"
            or p["scientific_protocol"] != pin(science_raw)):
        raise ValueError("frozen original protocol closure")
    if p["limits"] != {"child_cpu": [90,95], "child_wall_seconds": 125, "cleanup_seconds": 3,
            "whole_cpu_seconds": 100, "whole_wall_seconds": 150,
            "AS_bytes": 2147483648, "FSIZE_bytes": 67108864,
            "science_bytes": 67108864, "archive_bytes": 67108864,
            "closed_stream_bytes_each": 1048576}:
        raise ValueError("fixed ordinary profile")
    for name, expected in {**science["source_files"], **p["source_files"]}.items():
        raw_file(SOURCE/name, 1048576, expected)
    for name, expected in science["original_inputs"].items():
        raw_file(INPUTS/name, 1048576, expected)
    # Durable claim precedes scientific dispatch. It is not cleared on failure.
    write(BASE/"SCIENCE_DISPATCH_CLAIM.json", {"request_id":IDENTITY,
          "request_sha256":request_sha, "protocol":pin(owner_raw),
          "scientific_protocol":pin(science_raw), "status":"CLAIMED_BEFORE_DISPATCH"})
    if "supervisor64" in sys.modules:
        raise ValueError("unexpected preloaded supervisor")
    spec = importlib.util.spec_from_file_location("supervisor64", SOURCE/"execution/supervisor64.py")
    supervisor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(supervisor)
    argv = [sys.executable, "-B", str(SOURCE/"source/run.py"),
            "--protocol", str(SOURCE/"PROTOCOL.json"),
            "--protocol-sha256", q["scientific_protocol"]["sha256"],
            "--inputs", str(INPUTS), "--output", str(OWNER/"science")]
    process = supervisor.supervise(argv, OWNER, 125, child_cpu=(90,95), cleanup_seconds=3)
    final = {"schema":"hepta.ptq.ordinary-owner-final.v1", "request_id":IDENTITY,
             "request_sha256":request_sha, "status":"FAILED", "process":process,
             "scientific_status":None, "archive":None, "collection_error":None}
    # Only the known-closed writer may be read, hashed or archived.
    if process["cleanup_certain"]:
        try:
            # Exact original bytes, including whitespace, are retained.
            for name, raw in (("REQUEST.original.json",request_raw),
                              ("SCIENTIFIC_PROTOCOL.original.json",science_raw),
                              ("OWNER_PROTOCOL.original.json",owner_raw)):
                with (OWNER/name).open("xb") as f:
                    f.write(raw);f.flush();os.fsync(f.fileno())
            paths = []
            science_dir = OWNER/"science"
            if science_dir.exists():
                st = science_dir.lstat()
                if not stat.S_ISDIR(st.st_mode) or science_dir.is_symlink():
                    raise ValueError("science directory identity")
                names = {x.name for x in science_dir.iterdir()}
                if not names <= {"RETURNED_ARTIFACTS.jsonl", "RESULT.json"}:
                    raise ValueError("unexpected science object")
                for name in sorted(names):
                    path = science_dir/name
                    raw_file(path, 67108864 if name.endswith(".jsonl") else 2097152)
                    paths.append(path)
            for name in ("PROCESS_RESULT.json","STDOUT.log","STDERR.log",
                         "REQUEST.original.json","SCIENTIFIC_PROTOCOL.original.json","OWNER_PROTOCOL.original.json"):
                path = OWNER/name
                raw_file(path, 1048576)
                paths.append(path)
            if sum(x.stat().st_size for x in paths) > 67108864:
                raise ValueError("whole closed evidence cap")
            members = {str(x.relative_to(OWNER)):pin(x.read_bytes()) for x in paths}
            zpath=OWNER/"RESULTS.zip"
            with zipfile.ZipFile(zpath,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
                for path in paths:
                    z.write(path,str(path.relative_to(OWNER)))
                z.writestr("ARTIFACT_MEMBERS.json",json.dumps(members,sort_keys=True,separators=(",",":"))+"\n")
            with zpath.open("rb") as f: os.fsync(f.fileno())
            with zipfile.ZipFile(zpath) as z:
                if (len(z.infolist()) != len(members)+1
                        or set(z.namelist()) != set(members)|{"ARTIFACT_MEMBERS.json"}
                        or z.testzip() is not None):
                    raise ValueError("archive membership/CRC")
                for name, expected in members.items():
                    if pin(z.read(name)) != expected:
                        raise ValueError("archive original byte mismatch")
            archive_raw=raw_file(zpath,67108864)
            final["archive"]={**pin(archive_raw),"members":len(members)+1}
            rpath=science_dir/"RESULT.json"
            if rpath.exists():
                result=json.loads(raw_file(rpath,2097152))
                final["scientific_status"]=result.get("status")
                final["scientific_result"]=pin(raw_file(rpath,2097152))
        except BaseException:
            final["collection_error"]=traceback.format_exc(limit=12)
    else:
        final["status"]="UNKNOWN_WRITER_CLEANUP"
    usage=resource.getrusage(resource.RUSAGE_SELF)
    final["owner_self_cpu_before_final_write"]=usage.ru_utime+usage.ru_stime
    final["whole_cpu_seconds_before_final_write"]=(final["owner_self_cpu_before_final_write"]+
        process["scientific_cpu_seconds"]) if process["scientific_cost_complete"] else None
    final["whole_wall_seconds_before_final_write"]=time.monotonic()-started
    final["cost_scope"]="Owner self plus waited science once; no nested double addition. Independent observer must cover final write/exit."
    if (process["cleanup_certain"] and not process["unexpected_descendants"]
            and process["child_exit_code"]==0 and final["scientific_status"]=="COMPLETE"
            and final["archive"] is not None and final["collection_error"] is None
            and final["whole_cpu_seconds_before_final_write"]<=WHOLE_CPU
            and final["whole_wall_seconds_before_final_write"]<=WHOLE_WALL):
        final["status"]="SUCCEEDED"
    write(OWNER/"OWNER_FINAL.json",final)
    print(json.dumps({"status":final["status"],"request_id":IDENTITY,"archive":final["archive"]},sort_keys=True),flush=True)
    return 0 if final["status"]=="SUCCEEDED" else 1

if __name__=="__main__":
    raise SystemExit(main())
