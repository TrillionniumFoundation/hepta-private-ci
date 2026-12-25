import hashlib,json,os,runpy,stat,sys
from pathlib import Path
ROOT=Path("/home/qian-qi/wsp-r22-t6-common-bias-ef7f2d66edc9-v1")
os.umask(0o077)
raw=sys.stdin.buffer.read(1048577)
if len(raw)>1048576:raise ValueError("source packet limit")
packet=json.loads(raw)
if packet["schema"]!="hepta.wsp.r22.t6.source-packet.v1" or packet["root"]!=str(ROOT):
    raise ValueError("fixed source destination")
files=packet["files"]
lockraw=files["SOURCE_LOCK.json"].encode()
locksha=hashlib.sha256(lockraw).hexdigest()
if locksha!=packet["source_lock_sha256"] or locksha!="69b586a5b2338c3aba503aaa88cfe79a1b2f4faf5dca1b6b717366690458fd6b":
    raise ValueError("frozen source lock")
lock=json.loads(lockraw)
if set(files)!=set(lock["files"])|{"SOURCE_LOCK.json"} or len(files)!=32:
    raise ValueError("complete source member set")
for name,text in files.items():
    p=Path(name)
    if p.is_absolute() or ".." in p.parts or len(p.parts)>2:
        raise ValueError("relative source domain")
    b=text.encode()
    if len(b)>262144:raise ValueError("source member cap")
    if name!="SOURCE_LOCK.json":
        if {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}!=lock["files"][name]:
            raise ValueError("source identity "+name)
exe=Path(sys.executable).resolve()
s=exe.stat()
if not stat.S_ISREG(s.st_mode) or s.st_size!=21233840 or s.st_nlink!=2:
    raise ValueError("existing interpreter identity shape")
with exe.open("rb") as f:h=hashlib.file_digest(f,"sha256").hexdigest()
if h!="869ff4b1d2d51e48d4b8cbba2decabccf5a4dc1c57c3890079dd486070eb6dff" or exe.stat()!=s:
    raise ValueError("existing interpreter SHA/stability")
if os.statvfs(ROOT.parent).f_bavail*os.statvfs(ROOT.parent).f_frsize<536870912:
    raise ValueError("source staging disk reserve")
ROOT.mkdir(mode=0o700)
source=ROOT/"source";source.mkdir(mode=0o700)
(source/"vendor").mkdir(mode=0o700)
for name,text in files.items():
    p=source/name
    with p.open("xb") as f:f.write(text.encode());f.flush();os.fsync(f.fileno())
for name,text in files.items():
    if (source/name).read_bytes()!=text.encode():raise ValueError("source readback")
receipt={"schema":"hepta.wsp.r22.t6.source-staged.v1","source_lock_sha256":locksha,
    "source_members":len(files),"packet_bytes":len(raw),"packet_sha256":hashlib.sha256(raw).hexdigest(),
    "scientific_payload_decodes_during_staging":0}
with (ROOT/"SOURCE_STAGE.json").open("x") as f:json.dump(receipt,f,sort_keys=True);f.write("\n");f.flush();os.fsync(f.fileno())
print(json.dumps(receipt),flush=True)
binding=json.loads(files["vendor/RUNTIME_BINDING.json"])
sys.path.extend(binding["dependency_paths"])
sys.argv=[str(source/"run_bias.py")]
runpy.run_path(str(source/"run_bias.py"),run_name="__main__")
