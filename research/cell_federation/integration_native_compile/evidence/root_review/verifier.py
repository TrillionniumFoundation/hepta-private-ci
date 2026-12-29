#!/usr/bin/env python3
"""Independent read-only verification of the completed compile archive."""
import gzip, hashlib, json, stat, sys, zipfile
from pathlib import Path
if sys.flags.optimize:
    raise RuntimeError("optimized execution is not permitted")
ROOT=Path("/Users/qianqi/hepta-f83-continuation-20261227")
BASE=ROOT/"integration-compile-delivery-v1"
OUT=ROOT/"root-integration-compile-readback-v1"
def read(path):
    a=path.lstat()
    if not stat.S_ISREG(a.st_mode) or a.st_nlink != 1:
        raise RuntimeError("not regular single-link: "+str(path))
    raw=path.read_bytes()
    b=path.lstat()
    if any(getattr(a,k)!=getattr(b,k) for k in
           ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")):
        raise RuntimeError("changed file: "+str(path))
    return raw
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def pinned(name,size,digest):
    raw=read(BASE/name)
    if len(raw)!=size or sha(raw)!=digest:
        raise RuntimeError("pinned input differs: "+name)
    return raw
OUT.mkdir(mode=0o700)
archive_raw=pinned("INTEGRATION_COMPILE_FULL_EVIDENCE.zip",31701863,
 "c6fae3bddc8e4276419edba0135905cda4b36fddca1184b6ba156b3ff1686754")
manifest_raw=pinned("ARCHIVE_MANIFEST.json",4268806,
 "f25ac9257011cf3c585bc422844d68632a893f4d0a61914d3d4debf00bc72a1e")
compressed=pinned("ARCHIVE_MANIFEST.json.gz",637634,
 "5b5a8542c0b0140171414fca483eafbd12ae26c121a6480813680c27966f1565")
receipt_raw=pinned("DELIVERY_RECEIPT.json",5055,
 "ced9270b7e76f79ae4b5113656904e7dfaac49f7c016abd229a353dc2af53724")
if gzip.decompress(compressed)!=manifest_raw:
    raise RuntimeError("compressed manifest differs")
manifest=json.loads(manifest_raw)
rows=manifest["payloads"]
if manifest["schema"]!="integration-compile-full-archive-v1" or len(rows)!=10923:
    raise RuntimeError("schema/count differs")
names=[r["member"] for r in rows]
if len(names)!=len(set(names)) or any(n.startswith("/") or ".." in Path(n).parts for n in names):
    raise RuntimeError("unsafe or duplicate member")
checked=[]
with zipfile.ZipFile(BASE/"INTEGRATION_COMPILE_FULL_EVIDENCE.zip") as archive:
    members=archive.namelist()
    if len(members)!=len(set(members)) or set(members)!=set(names)|{"ARCHIVE_MANIFEST.json"}:
        raise RuntimeError("archive members differ")
    if archive.read("ARCHIVE_MANIFEST.json")!=manifest_raw:
        raise RuntimeError("embedded manifest differs")
    for row in rows:
        source=Path(row["source_path"])
        if not source.is_absolute() or not source.is_relative_to(ROOT):
            raise RuntimeError("source outside project")
        raw=read(source)
        archived=archive.read(row["member"])
        if len(raw)!=row["bytes"] or sha(raw)!=row["sha256"] or archived!=raw:
            raise RuntimeError("payload differs: "+row["member"])
        checked.append(dict(member=row["member"],bytes=len(raw),sha256=sha(raw)))
if read(BASE/"INTEGRATION_COMPILE_FULL_EVIDENCE.zip")!=archive_raw:
    raise RuntimeError("archive changed")
receipt=json.loads(receipt_raw)
if receipt["source_head"]!="ae92131b1a97681f06a7f43464061aa375f513bc":
    raise RuntimeError("source head differs")
if receipt["test_executions"]!=0 or receipt["model_calls"]!=0:
    raise RuntimeError("execution scope differs")
result=dict(accepted=True,archive_sha256=sha(archive_raw),
 manifest_sha256=sha(manifest_raw),delivery_receipt_sha256=sha(receipt_raw),
 payloads_verified=len(checked),payload_bytes=sum(r["bytes"] for r in checked),
 archive_members=len(members),all_source_originals_verified=True,
 all_member_bytes_sha256_crc_verified=True,source_head=receipt["source_head"],
 source_snapshot_count=receipt["source_snapshot_count"],new_compile_invocations=0,
 new_test_executions=0,new_model_calls=0,checked=checked)
(OUT/"READBACK.json").write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
print(json.dumps({k:v for k,v in result.items() if k!="checked"},sort_keys=True))
