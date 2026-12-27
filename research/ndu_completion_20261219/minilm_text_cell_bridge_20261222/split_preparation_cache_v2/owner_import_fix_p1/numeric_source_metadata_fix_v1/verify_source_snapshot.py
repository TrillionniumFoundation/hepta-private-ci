import hashlib, json, os, stat, sys, time
from pathlib import Path
START = time.monotonic()
def need(ok, why):
    if not ok:
        raise ValueError(why)
def clock():
    need(time.monotonic()-START < 50, "snapshot deadline")
def pin(raw):
    return {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}
def stamp(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def read(path, wanted):
    clock()
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path and not any(p.is_symlink() for p in (path,*path.parents)), "canonical regular path")
    s = path.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_uid == os.getuid() and s.st_size == wanted["bytes"] and s.st_size <= 4<<20, "fixed regular file")
    fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        need(stamp(os.fstat(fd)) == stamp(s), "opened identity")
        parts=[]
        remaining=s.st_size
        while remaining:
            clock()
            part=os.read(fd,min(65536,remaining))
            need(bool(part),"complete read")
            parts.append(part)
            remaining-=len(part)
        need(os.read(fd,1)==b"", "full EOF")
        raw=b"".join(parts)
        need(pin(raw)==wanted and stamp(os.fstat(fd))==stamp(s) and stamp(path.lstat())==stamp(s), "whole pin and stable identity")
        return raw, {"pin":wanted,"metadata":stamp(s)}
    finally:
        os.close(fd)
raw=sys.stdin.buffer.read(65537)
need(len(raw)<=65536 and len(sys.argv)==2 and hashlib.sha256(raw).hexdigest()==sys.argv[1], "fixed full config")
cfg=json.loads(raw)
ROOT=Path("/home/qian-qi/.cache/ndu-mm384-split-282018-v2")
SOURCE=ROOT/"source_v1"
need(set(cfg)=={"host","old_freeze","new_freeze","original_rows"} and cfg["host"] in ("desktop","rog"),"fixed snapshot config")
new_raw,new_row=read(SOURCE/"SOURCE_FREEZE.json",cfg["new_freeze"])
old_raw,old_row=read(ROOT/"SOURCE_FREEZE.before_numeric_sources_v1.json",cfg["old_freeze"])
old,new=json.loads(old_raw),json.loads(new_raw)
numeric=new.pop("numeric_source_files")
need(new==old and len(old["files"])==24 and len(numeric)==4,"only numeric metadata addition")
need(set(os.listdir(SOURCE))==set(old["files"])|{"SOURCE_FREEZE.json"},"exact25 source inventory")
wanted={str(SOURCE/n):p for n,p in old["files"].items()}
wanted.update({str(ROOT/"checkout_v1"/n):p for n,p in numeric.items()})
wanted[str(SOURCE/"SOURCE_FREEZE.json")]=cfg["new_freeze"]
wanted[str(ROOT/"SOURCE_FREEZE.before_numeric_sources_v1.json")]=cfg["old_freeze"]
need(len(wanted)==30 and set(cfg["original_rows"])==set(wanted)-{str(SOURCE/"SOURCE_FREEZE.json"),str(ROOT/"SOURCE_FREEZE.before_numeric_sources_v1.json")},"exact28 unchanged original inputs")
before={}
read_bytes=0
for path,p in wanted.items():
    data,row=read(path,p)
    read_bytes+=len(data)
    before[path]=row
    if path in cfg["original_rows"]:
        need(row==cfg["original_rows"][path],"same original installed source metadata and bytes")
for path,p in wanted.items():
    data,row=read(path,p)
    read_bytes+=len(data)
    need(row==before[path],"full source second read")
need(set(os.listdir(SOURCE))==set(old["files"])|{"SOURCE_FREEZE.json"},"unchanged25 inventory")
need(not any(os.path.lexists(ROOT/n) for n in ("AUTH_build_v1.json","AUTH_integration_v1.json","build_run_v1","integration_run_v1")),"no scientific stage started before corrected admission")
need(read_bytes<16<<20,"finite snapshot bytes")
print(json.dumps({"schema":"hepta.qualification.numeric-freeze-migration-verification.v1","host":cfg["host"],"passed":True,"new_freeze":cfg["new_freeze"],"old_freeze":cfg["old_freeze"],"source_files":24,"numeric_source_files":4,"readbacks":30,"unchanged_originals":28,"whole_read_passes":2,"additional_initial_freeze_reads":2,"read_bytes":read_bytes+len(new_raw)+len(old_raw),"before_after_equal":True,"files":before,"new_qualification_calls":0,"new_model_calls":0,"wall_seconds":time.monotonic()-START},sort_keys=True,separators=(",",":")))
