"""Read five exact source members from the already admitted pip wheel; execute none."""
import hashlib, io, json, os, stat, time, zipfile
from pathlib import Path
start=time.monotonic()
wheel=Path("/home/qian-qi/.cache/ndu-e96-physical-runtime-recovery-282018167c22-v1/archives_resume_v1/complete_v1/pip-25.1.1-py3-none-any.whl")
root=Path("/home/qian-qi/.cache/ndu-e96-pip-source-inspection-282018167c22-v1")
expected="2b5bcfb34fdd1ec0c864cb9029e69831cf95a02570382ca56b62bef08c1cbf1d"
def need(ok,label):
    if not ok: raise ValueError(label)
def clock():
    need(time.monotonic()-start<20,"inspection_deadline")
def readwheel():
    fd=os.open(wheel,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,"rb") as f:
        before=os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and before.st_size==1468224,"wheel_metadata")
        data=f.read(1468225)
        after=os.fstat(f.fileno())
        need(before==after and len(data)==1468224 and hashlib.sha256(data).hexdigest()==expected,"whole_wheel_pin")
    clock()
    return data
raw=readwheel()
selected={
 "session.py":"pip/_internal/network/session.py",
 "distro.py":"pip/_vendor/distro/distro.py",
 "distro_init.py":"pip/_vendor/distro/__init__.py",
 "index_command.py":"pip/_internal/cli/index_command.py",
 "glibc.py":"pip/_internal/utils/glibc.py",
}
payloads={}
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    infos=z.infolist()
    need(len(infos)<=1024,"member_count")
    for name,member in selected.items():
        clock()
        rows=[i for i in infos if i.filename==member]
        need(len(rows)==1 and not rows[0].is_dir() and 0<rows[0].file_size<=131072,"exact_small_source_member")
        data=z.read(rows[0])
        need(len(data)==rows[0].file_size,"complete_member")
        data.decode("utf-8")
        payloads[name]=data
need(sum(map(len,payloads.values()))<=524288,"total_source_bytes")
root.mkdir(mode=0o700)
def write(name,data):
    clock()
    with (root/name).open("xb") as f:
        need(f.write(data)==len(data),"whole_write")
        f.flush();os.fsync(f.fileno())
    need((root/name).read_bytes()==data,"saved_source_equal")
for name,data in payloads.items(): write(name,data)
need(readwheel()==raw,"source_archive_after_equal")
manifest={"schema":"hepta.fixed-pip-source-inspection.v1","wheel":{"path":str(wheel),"bytes":1468224,"sha256":expected},"files":{name:{"member":selected[name],"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()} for name,data in payloads.items()},"target_imports":0,"installations":0,"models":0}
out=(json.dumps(manifest,sort_keys=True,separators=(",",":"))+"\n").encode()
write("MANIFEST.json",out)
clock()
print(json.dumps({"passed":True,"files":5,"source_bytes":sum(map(len,payloads.values())),"manifest":{"bytes":len(out),"sha256":hashlib.sha256(out).hexdigest()},"elapsed_seconds":time.monotonic()-start},sort_keys=True),flush=True)
clock()
