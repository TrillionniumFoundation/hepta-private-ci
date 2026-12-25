import hashlib,json,os,stat,time,zipfile
from pathlib import Path
START=time.monotonic()
ROOT=Path("/home/qian-qi/.cache/ndu-hia-mixed96-model-snapshot-source-282018167c22-v1/run_v1")
OUT=Path("/home/qian-qi/.cache/ndu-hia-mixed96-model-snapshot-archive-282018167c22-v1")
def check():
    if time.monotonic()-START>=45: raise RuntimeError("archive_deadline")
def read_pin(path,pin):
    check()
    before=path.lstat()
    if path.resolve(strict=True)!=path or not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size!=pin["bytes"] or before.st_size>16777216:
        raise ValueError("source_extent")
    with path.open("rb") as f:
        opened=os.fstat(f.fileno())
        raw=f.read(pin["bytes"]+1)
        after=os.fstat(f.fileno())
    named=path.lstat()
    fields=("st_dev","st_ino","st_mode","st_nlink","st_size","st_mtime_ns","st_ctime_ns")
    if any(len({getattr(s,k) for s in (before,opened,after,named)})!=1 for k in fields):
        raise ValueError("source_changed")
    if len(raw)!=pin["bytes"] or hashlib.sha256(raw).hexdigest()!=pin["sha256"]:
        raise ValueError("source_pin")
    check()
    return raw
manifest_pin={"bytes":101799,"sha256":"4edfaff2524c8cd154a546a3a30e4e19b2512ffa745f3cea9d6bef26241175e5"}
result_pin={"bytes":7796,"sha256":"d18abc5bf2dd55da8eb939174a9ea64a83c94169c2c3976383a474a4dbe87458"}
manifest=json.loads(read_pin(ROOT/"OUTPUT_MANIFEST.json",manifest_pin))
result=json.loads(read_pin(ROOT/"RESULT.json",result_pin))
if result["passed"] is not True or manifest["count"]!=562 or manifest["bytes"]!=10323181:
    raise ValueError("fixed_actual_result")
expected=dict(manifest["files"])
expected.update({"OUTPUT_MANIFEST.json":manifest_pin,"RESULT.json":result_pin})
if len(expected)!=564 or sum(v["bytes"] for v in expected.values())!=10432776:
    raise ValueError("whole_output_inventory")
for name in expected:
    p=Path(name)
    if p.is_absolute() or p.as_posix()!=name or ".." in p.parts:
        raise ValueError("member_path")
actual=set()
for directory,dirs,files in os.walk(ROOT,followlinks=False):
    if any((Path(directory)/n).is_symlink() for n in dirs): raise ValueError("directory_link")
    actual.update((Path(directory)/n).relative_to(ROOT).as_posix() for n in files)
if actual!=set(expected): raise ValueError("whole_file_set")
OUT.mkdir()
archive=OUT/"HIA_Mixed96_Actual_v1.zip"
with archive.open("xb") as stream:
    with zipfile.ZipFile(stream,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=False) as z:
        for name,pin in sorted(expected.items()):
            raw=read_pin(ROOT/name,pin)
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o100444<<16
            z.writestr(info,raw,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
            if stream.tell()>33554432: raise ValueError("archive_32MiB_cap")
    stream.flush()
    os.fsync(stream.fileno())
check()
with zipfile.ZipFile(archive,"r") as z:
    if z.namelist()!=sorted(expected) or len(z.infolist())!=564:
        raise ValueError("complete_archive_members")
    for name,pin in sorted(expected.items()):
        check()
        raw=z.read(name)
        if len(raw)!=pin["bytes"] or hashlib.sha256(raw).hexdigest()!=pin["sha256"]:
            raise ValueError("archive_member_readback")
raw=archive.read_bytes()
if len(raw)>33554432: raise ValueError("archive_final_32MiB_cap")
receipt={"schema":"hepta.hia.mixed96.actual-archive.v1","metadata_only":True,
 "original_job":"1a2a80f7a9b-d253-1c3ca","original_exit_code":0,
 "source_root":str(ROOT),"source_files":564,"source_bytes":10432776,
 "each_source_and_decompressed_member_full_sha_equal":True,
 "archive":{"name":archive.name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()},
 "original_RESULT":result_pin,"original_OUTPUT_MANIFEST":manifest_pin,
 "zip_header_time":"1980-01-01T00:00:00 fixed for deterministic packaging; not original mtime",
 "new_scientific_calls":0,"new_native_calls":0,"original_files_changed":False}
body=(json.dumps(receipt,sort_keys=True,separators=(",",":"))+"\n").encode()
with (OUT/"ARCHIVE_RECEIPT.json").open("xb") as f:
    f.write(body)
    f.flush()
    os.fsync(f.fileno())
if (OUT/"ARCHIVE_RECEIPT.json").read_bytes()!=body: raise ValueError("receipt_readback")
fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY)
try: os.fsync(fd)
finally: os.close(fd)
check()
print(json.dumps({"archive":receipt["archive"],"receipt":{"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest()},"files":564,"metadata_only":True},sort_keys=True),flush=True)
check()
