"""Restore the exact frozen observer inputs on pocket4; execute no compiler or fixture."""
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import stat
import tarfile
import time

BASE = Path.home() / "work/hcsn-audit-3c210f35677b/process_record_observer_ee6104_v1"
ARCHIVE_NAME = "observer_ee6104_formatted_source_v1.tar.gz"
ARCHIVE_SHA = "1e5b0ea3f0e6e6dae272b3b9bda4c1ae5ab11af32f2d4e9a035e1cbd29d58243"
ARCHIVE_BYTES = 3964926
MANIFEST_SHA = "d59e03222c4269836eec8c2f42b75ceecaaa7a1676112afd2440f1029ab26918"
RAW_SHA = "eaf45dd8dc21f0277a4a38c2da1924c83618e25c95926003e2767ad4a808eb9e"
QUALIFIER_SHA = "e2830d13f46628c9afb52d4665767a1aef0097b8718efaac7aeb5f8ab1c5788a"
NEXTEST_SHA = "38fd6275e111b200bbbed1bd2ae91cbb0d7edd28504879875cff2b3d96f3f311"
began = time.monotonic()
out = BASE / "pocket4_input_restore_v1"
out.mkdir(exist_ok=False)
record = {"schema":"hepta.hcsn.observer.provider-input-restore.v1","accepted":False,
          "source_archive_sha256":ARCHIVE_SHA,"historical_receipt_sha256":RAW_SHA,
          "source_runtime_ref":"ee6104c5008e589a57405c9857360b9ac10e8391",
          "failures":[],"compiler_calls":0,"fixture_test_calls":0,"qualification_launches":0,
          "deployments":0,"science_or_hia_replays":0,"source_original_mutations":0,
          "restored_source_files":0,"restored_source_bytes":0}
def save():
    (out/"RESULT.json").write_text(json.dumps(record,indent=2)+"\n")
def check_time():
    if time.monotonic()-began >= 60:
        raise TimeoutError("Fixed 60 second input restoration limit")
def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
def read_fixed(path,size,sha):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size!=size:
            raise ValueError("Exact regular input size and single link required: "+path.name)
        with os.fdopen(fd,"rb",closefd=False) as stream:
            raw=stream.read(size+1)
        after=os.fstat(fd)
        if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns):
            raise ValueError("Input changed during read: "+path.name)
        if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=sha:
            raise ValueError("Frozen input bytes differ: "+path.name)
        return raw
    finally:
        os.close(fd)
def real_files(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Real restored source directory required")
    actual=set();pending=[root]
    while pending:
        with os.scandir(pending.pop()) as entries:
            for entry in entries:
                mode=entry.stat(follow_symlinks=False).st_mode
                path=Path(entry.path)
                if stat.S_ISDIR(mode):pending.append(path)
                elif stat.S_ISREG(mode):actual.add(path.relative_to(root).as_posix())
                else:raise ValueError("Restored source contains nonregular entry")
    return actual

save()
try:
    record["affinity"]=sorted(os.sched_getaffinity(0))
    record["disk_free_before"]=shutil.disk_usage(BASE).free
    if record["disk_free_before"]<6442450944:
        raise RuntimeError("Unchanged initial 6 GiB free disk gate")
    raw=read_fixed(BASE/"RAW6_PREPARATION.json",328445,RAW_SHA)
    prep=json.loads(raw)
    if prep["accepted"] is not False or prep["runtime_ref"]!="ee6104c5008e589a57405c9857360b9ac10e8391":
        raise ValueError("Historical failed preparation must retain its original identity")
    record["historical_preparation_accepted"]=prep["accepted"]
    expected={row["path"]:{k:row[k] for k in ("bytes","sha256","git_blob")} for row in prep["files"]}
    expected.update(prep["formatted"])
    modes={row["path"]:int(row["mode"],8)&0o777 for row in prep["files"]}
    modes.update({path:0o644 for path in prep["formatted"] if path not in modes})
    if len(expected)!=922 or sum(row["bytes"] for row in expected.values())!=25775925:
        raise ValueError("Exact source cardinality and byte total differ")
    packed=read_fixed(BASE/ARCHIVE_NAME,ARCHIVE_BYTES,ARCHIVE_SHA)
    expected_manifest={"schema":"hepta.hcsn.observer.transported-snapshot.v1",
                       "runtime_ref":"ee6104c5008e589a57405c9857360b9ac10e8391",
                       "formatted_source_ref":"cc54160cc26b078e40b036b5f15f0f4360ed388f",
                       "original_receipt_sha256":RAW_SHA,
                       "files":{p:{**expected[p],"mode":modes[p]} for p in sorted(expected)}}
    names={"SNAPSHOT_MANIFEST.json"}|{"raw6_snapshot/"+p for p in expected}
    seen=set();payloads={}
    with tarfile.open(fileobj=io.BytesIO(packed),mode="r:gz") as archive:
        for member in archive:
            check_time()
            if member.name not in names or member.name in seen or not member.isfile() or member.issym() or member.islnk():
                raise ValueError("Unexpected, duplicate or nonregular archive member")
            if PurePosixPath(member.name).as_posix()!=member.name or ".." in PurePosixPath(member.name).parts or member.name.startswith("/"):
                raise ValueError("Unsafe member path")
            seen.add(member.name)
            if len(seen)>923:raise ValueError("Too many archive members")
            cap=181621 if member.name=="SNAPSHOT_MANIFEST.json" else expected[member.name[len("raw6_snapshot/"):]]["bytes"]
            if member.size!=cap:raise ValueError("Exact member size differs")
            extracted=archive.extractfile(member)
            if extracted is None:raise ValueError("Regular member stream unavailable")
            with extracted:
                content=extracted.read(cap+1)
            if len(content)!=cap:raise ValueError("Member content size differs")
            if member.name=="SNAPSHOT_MANIFEST.json":
                if hashlib.sha256(content).hexdigest()!=MANIFEST_SHA or json.loads(content)!=expected_manifest:
                    raise ValueError("Frozen manifest or historical source binding differs")
                record["manifest"]=identity(content)
            else:
                path=member.name[len("raw6_snapshot/"):]
                if identity(content)!=expected[path] or member.mode!=modes[path]:
                    raise ValueError("Member bytes or executable mode differs")
                payloads[path]=content
    if seen!=names or set(payloads)!=set(expected):
        raise ValueError("Exact archive source membership differs")
    source=BASE/"raw6_snapshot"
    source.mkdir(exist_ok=False)
    for path in sorted(payloads):
        check_time()
        target=source/path
        target.parent.mkdir(parents=True,exist_ok=True)
        fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW|os.O_CLOEXEC,modes[path])
        try:
            with os.fdopen(fd,"wb",closefd=False) as stream:
                stream.write(payloads[path]);stream.flush();os.fsync(fd)
            os.fchmod(fd,modes[path])
        finally:
            os.close(fd)
        record["restored_source_files"]+=1
        record["restored_source_bytes"]+=len(payloads[path])
    if real_files(source)!=set(expected):raise ValueError("Restored exact source membership differs")
    for path in sorted(expected):
        check_time()
        raw_file=read_fixed(source/path,expected[path]["bytes"],expected[path]["sha256"])
        if identity(raw_file)!=expected[path] or stat.S_IMODE((source/path).stat().st_mode)!=modes[path]:
            raise ValueError("Restored source final byte or mode mismatch")
    record["source_after"]={"files":922,"bytes":25775925,"all_hashes_and_modes_match":True}
    record["qualifier"]=identity(read_fixed(BASE/"qualify_observer_e2830d13.py",21733,QUALIFIER_SHA))
    record["nextest_archive"]=identity(read_fixed(BASE/"nextest_0137_transfer_v1.tar.gz",11729134,NEXTEST_SHA))
    read_fixed(BASE/"RAW6_PREPARATION.json",328445,RAW_SHA)
    read_fixed(BASE/ARCHIVE_NAME,ARCHIVE_BYTES,ARCHIVE_SHA)
    record["disk_free_after"]=shutil.disk_usage(BASE).free
    check_time()
    record["accepted"]=True
except BaseException as exc:
    record["failures"].append({"type":type(exc).__name__,"message":str(exc)})
finally:
    record["elapsed_seconds"]=time.monotonic()-began
    save();print(json.dumps(record),flush=True)
raise SystemExit(0 if record["accepted"] else 1)
