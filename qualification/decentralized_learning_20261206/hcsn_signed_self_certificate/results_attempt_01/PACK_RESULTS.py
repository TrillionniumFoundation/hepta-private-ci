"""Lossless publication package of completed originals; no model or solver execution."""
import time
START=time.monotonic()
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import stat
import tarfile
ROOT=Path("/home/qian-qi/hepta-hcsn-signed-certificate-dcd208d0bfcd")
OUT=ROOT/"publication-01"
OUT.mkdir(exist_ok=False)
TABLE=Path("/home/qian-qi/hepta-hcsn-interval-gain-dcd208d0bfcd/export-attempt-01/TABLES.json")
def read(path):
    st=path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:
        raise ValueError("nonregular original: "+str(path))
    return path.read_bytes()
def ident(data):
    return {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest(),
            "git_blob_sha":hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()}
def dump(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
def save(name,data):
    with (OUT/name).open("xb") as f:
        f.write(data);f.flush();os.fsync(f.fileno())
members={}
for dirname in ("source-v2","attempt-01","attempt-01-outer","postrun-review-01"):
    for path in sorted((ROOT/dirname).iterdir()):
        if path.is_file():
            members[dirname+"/"+path.name]=read(path)
members["inputs/TABLES.json"]=read(TABLE)
members["RUN_ATTEMPT_01.py"]=read(ROOT/"RUN_ATTEMPT_01.py")
audit=json.loads(members["postrun-review-01/AUDIT.json"])
if not audit["passed"] or audit["failures"]:
    raise RuntimeError("stored audit did not pass")
run=json.loads(members["attempt-01/OUTER_EXECUTION.json"])
for name,expected in run["files_before_this_receipt"].items():
    if ident(members["attempt-01/"+name])!=expected:
        raise RuntimeError("original changed: "+name)
if ident(members["inputs/TABLES.json"])["sha256"]!="536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79":
    raise RuntimeError("table changed")
files={name:ident(data) for name,data in sorted(members.items())}
file_manifest={"schema":"hepta.hcsn.signed-certificate-full-members.v1",
               "source_commit":"91bff90361a0d3cc2815d2d41a4ea88befb0469f",
               "original_and_review_members":len(files),"files":files}
manifest_bytes=dump(file_manifest)
save("ORIGINAL_FILE_MANIFEST.json",manifest_bytes)
members["ORIGINAL_FILE_MANIFEST.json"]=manifest_bytes
archive=OUT/"RESULTS.tar.gz"
with archive.open("xb") as raw:
    with gzip.GzipFile(filename="",mode="wb",fileobj=raw,compresslevel=9,mtime=0) as zipped:
        with tarfile.open(fileobj=zipped,mode="w",format=tarfile.USTAR_FORMAT) as tar:
            for name,data in sorted(members.items()):
                info=tarfile.TarInfo(name)
                info.size=len(data);info.mode=0o644;info.uid=info.gid=0
                info.uname=info.gname="";info.mtime=0
                tar.addfile(info,io.BytesIO(data))
    raw.flush();os.fsync(raw.fileno())
checked={}
with tarfile.open(archive,"r:gz") as tar:
    for entry in tar.getmembers():
        if not entry.isfile() or entry.name in checked:
            raise RuntimeError("invalid archive member")
        data=tar.extractfile(entry).read()
        if data!=members[entry.name]:
            raise RuntimeError("archive readback differs")
        checked[entry.name]=ident(data)
if set(checked)!=set(members):
    raise RuntimeError("archive member closure differs")
usage=resource.getrusage(resource.RUSAGE_SELF)
result={"schema":"hepta.hcsn.signed-certificate-archive.v1",
        "source_commit":"91bff90361a0d3cc2815d2d41a4ea88befb0469f",
        "archive":ident(read(archive)),"archive_members":len(checked),
        "all_members_lossless_readback":True,"uncompressed_member_bytes":sum(len(x) for x in members.values()),
        "member_manifest":ident(manifest_bytes),
        "packaging_wall_seconds_before_final_receipt":time.monotonic()-START,
        "packaging_cpu_user_seconds":usage.ru_utime,"packaging_cpu_system_seconds":usage.ru_stime,
        "model_forwards":0,"fits":0,"fresh_episodes":0}
save("ARCHIVE_MANIFEST.json",dump(result))
fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY)
try:os.fsync(fd)
finally:os.close(fd)
print(json.dumps(result,sort_keys=True))
