import time
START=time.monotonic();CPU=time.process_time()
import hashlib,json,os,resource,signal,sys,zipfile
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(30,30));resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456));resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608));os.sched_setaffinity(0,{0})
def expire(signum,frame):raise TimeoutError("archive wall60")
signal.signal(signal.SIGALRM,expire);signal.setitimer(signal.ITIMER_REAL,60)
r=Path("/tmp/wsp601614-exposed17-envelope-diagnostic-20261218-v1")
zpath=Path("/tmp/wsp601614-exposed17-envelope-ALL_EVIDENCE-20261218-v1.private.zip")
files=sorted(p for p in r.rglob("*") if p.is_file());assert 0<len(files)<=128 and not any(p.is_symlink() for p in files)
assert not zpath.exists() and not (r/"FULL_EVIDENCE_MANIFEST.json").exists()
rows=[];contents=[];total=0
for p in files:
    before=p.stat();raw=p.read_bytes();after=p.stat()
    stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    assert stamp(before)==stamp(after)
    total+=len(raw);assert total<=8388608
    rows.append({"path":str(p.relative_to(r)),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()});contents.append(raw)
manifest={"schema":"exposed17-complete-original-evidence-manifest.v1","protocol_sha256":"189db196d416d87d93543533011683e28ee954718335705ba1d6ebe1cf367940","files":rows,"archive_only_Actor_DP_native_optimizer_entropy":0}
m=(json.dumps(manifest,sort_keys=True,indent=2)+"\n").encode()
with (r/"FULL_EVIDENCE_MANIFEST.json").open("xb") as f:f.write(m);f.flush();os.fsync(f.fileno())
with zpath.open("xb") as dest:
    with zipfile.ZipFile(dest,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for row,raw in list(zip(rows,contents))+[({"path":"FULL_EVIDENCE_MANIFEST.json"},m)]:
            info=zipfile.ZipInfo(row["path"],(2026,12,18,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o600<<16;z.writestr(info,raw)
    dest.flush();os.fsync(dest.fileno())
b=zpath.read_bytes();s=zpath.stat()
receipt={"schema":"exposed17-original-archive-receipt.v1","path":str(zpath),"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest(),"version":f"{s.st_dev}:{s.st_ino}:{s.st_size}:{s.st_mtime_ns}:{s.st_ctime_ns}","manifest_sha256":hashlib.sha256(m).hexdigest(),"files":len(rows)+1,"content_bytes":total,"CPU_seconds":time.process_time()-CPU,"wall_seconds":time.monotonic()-START,"Actor_DP_native_optimizer_entropy":0}
with Path(str(zpath)+".receipt.json").open("x") as f:json.dump(receipt,f,sort_keys=True,indent=2);f.write("\n");f.flush();os.fsync(f.fileno())
print(json.dumps(receipt,sort_keys=True),flush=True)
