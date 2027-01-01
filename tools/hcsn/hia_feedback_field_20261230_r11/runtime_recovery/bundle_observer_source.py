"""Package only the exact formatted source bytes; preserve the private prior receipt separately."""
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import stat
import tarfile
import time

BASE = Path.home() / "work/hcsn-audit-3c210f35677b/process_record_observer_ee6104_v1"
RAW_SHA = "eaf45dd8dc21f0277a4a38c2da1924c83618e25c95926003e2767ad4a808eb9e"
root = BASE / "source_transport_v1"
root.mkdir(exist_ok=False)
began = time.monotonic()
record = {"schema":"hepta.hcsn.observer.source-transport-build.v1","accepted":False,
          "original_receipt_sha256":RAW_SHA,"failures":[],"source_mutations":0,
          "build_calls":0,"fixture_test_calls":0,"science_or_hia_replays":0}
def save():
    (root/"RESULT.json").write_text(json.dumps(record,indent=2)+"\n")
def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}
def enumerate_regular(repo):
    actual=set();pending=[repo]
    if repo.is_symlink() or not repo.is_dir():raise ValueError("Real source root required")
    while pending:
        with os.scandir(pending.pop()) as scan:
            for entry in scan:
                mode=entry.stat(follow_symlinks=False).st_mode
                path=Path(entry.path)
                if stat.S_ISDIR(mode):pending.append(path)
                elif stat.S_ISREG(mode):actual.add(path.relative_to(repo).as_posix())
                else:raise ValueError("Source contains symlink or nonregular entry")
    return actual
save()
try:
    raw=(BASE/"RAW6_PREPARATION.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=RAW_SHA:raise ValueError("Frozen historical receipt")
    prep=json.loads(raw)
    repo=BASE/"raw6_snapshot"
    expected={row["path"]:{k:row[k] for k in ("bytes","sha256","git_blob")} for row in prep["files"]}
    expected.update(prep["formatted"])
    modes={row["path"]:int(row["mode"],8)&0o777 for row in prep["files"]}
    modes.update({path:0o644 for path in prep["formatted"] if path not in modes})
    if len(expected)!=922 or enumerate_regular(repo)!=set(expected):raise ValueError("Exact 922-file source membership")
    if shutil.disk_usage(root).free<134217728:raise RuntimeError("Source archive needs 128 MiB free")
    data={}
    for path in sorted(expected):
        content=(repo/path).read_bytes()
        if identity(content)!=expected[path]:raise ValueError("Source differs: "+path)
        data[path]=content
        if time.monotonic()-began>=60:raise TimeoutError("Fixed source archive wall budget")
    manifest={"schema":"hepta.hcsn.observer.transported-snapshot.v1",
              "runtime_ref":"ee6104c5008e589a57405c9857360b9ac10e8391",
              "formatted_source_ref":"cc54160cc26b078e40b036b5f15f0f4360ed388f",
              "original_receipt_sha256":RAW_SHA,
              "files":{p:{**expected[p],"mode":modes[p]} for p in sorted(expected)}}
    manifest_raw=(json.dumps(manifest,sort_keys=True,separators=(",",":"))+"\n").encode()
    record["manifest"]=identity(manifest_raw)
    archive=root/"observer_ee6104_formatted_source_v1.tar.gz"
    with archive.open("xb") as dest,gzip.GzipFile(filename="",fileobj=dest,mode="wb",compresslevel=6,mtime=0) as gz:
        with tarfile.open(fileobj=gz,mode="w|",format=tarfile.PAX_FORMAT) as tar:
            entries=[("SNAPSHOT_MANIFEST.json",manifest_raw,0o644)]
            entries.extend(("raw6_snapshot/"+p,data[p],modes[p]) for p in sorted(data))
            for name,payload,mode in entries:
                info=tarfile.TarInfo(name);info.size=len(payload);info.mode=mode
                info.mtime=0;info.uid=0;info.gid=0;info.uname="";info.gname=""
                tar.addfile(info,io.BytesIO(payload))
    if enumerate_regular(repo)!=set(expected):raise ValueError("Source membership changed")
    for path in sorted(expected):
        if identity((repo/path).read_bytes())!=expected[path]:raise ValueError("Source changed after packaging")
    packed=archive.read_bytes()
    record["archive"]=identity(packed)
    if len(packed)>33554432:raise RuntimeError("Fixed archive byte limit")
    record["source_files"]=len(data)
    record["source_bytes"]=sum(len(v) for v in data.values())
    record["private_receipt_included"]=False
    if time.monotonic()-began>=60:raise TimeoutError("Fixed source archive wall budget")
    record["accepted"]=True
except BaseException as exc:
    record["failures"].append({"type":type(exc).__name__,"message":str(exc)})
finally:
    record["elapsed_seconds"]=time.monotonic()-began
    save();print(json.dumps(record),flush=True)
raise SystemExit(0 if record["accepted"] else 1)
