#!/usr/bin/env python3
"""Copy the completed fixed sixty-file policy experiment, without executing it."""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import stat
import sys
import time
import zipfile

SOURCE = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-policy-coordinate-preserve-20261218-v1.py")
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-policy-coordinate-inner-20261218-v1")
OUT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-policy-coordinate-preservation-20261218-v1")
MANIFEST_SHA = "b4e1b3cd0f485cf50fa85259691f9535ee62ecb48bb889f0775e0cba58c35117"
T0, C0 = time.monotonic(), time.process_time()
def need(ok, message):
    if not ok:
        raise ValueError(message)
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def fingerprint(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns, s.st_mode, s.st_nlink]
def limited(kind, soft, hard):
    old = resource.getrlimit(kind)
    new = tuple(min(a,b) if b != resource.RLIM_INFINITY else a for a,b in zip((soft,hard),old))
    resource.setrlimit(kind,new)
    return list(new)
def deadline(_s,_f):
    raise TimeoutError("50 second archive deadline")
def open_root(path):
    fd = os.open("/",os.O_RDONLY|os.O_DIRECTORY)
    try:
        for part in path.parts[1:]:
            nxt = os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            os.close(fd)
            fd = nxt
        return fd
    except BaseException:
        os.close(fd)
        raise
def read(fd, name, pin):
    need(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,95}",name) is not None,"flat name")
    need(type(pin["bytes"]) is int and 0 <= pin["bytes"] <= 4 << 20,"input cap")
    child = os.open(name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
    try:
        before = os.fstat(child)
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == pin["bytes"],"regular fixed original")
        with os.fdopen(child,"rb",closefd=False) as f:
            raw = f.read((4 << 20)+1)
        after = os.fstat(child)
        current = os.stat(name,dir_fd=fd,follow_symlinks=False)
        need(fingerprint(before) == fingerprint(after) == fingerprint(current),"stable read")
        need(len(raw) == pin["bytes"] and sha(raw) == pin["sha256"],"complete SHA")
        return raw,fingerprint(before)
    finally:
        os.close(child)
def unique(pairs):
    result = {}
    for k,v in pairs:
        need(k not in result,"duplicate JSON key")
        result[k] = v
    return result
def main():
    need(len(sys.argv) == 2 and Path(sys.argv[0]) == SOURCE and sha(SOURCE.read_bytes()) == sys.argv[1],"fixed source")
    signal.signal(signal.SIGALRM,deadline)
    signal.setitimer(signal.ITIMER_REAL,50)
    limits = {"cpu":limited(resource.RLIMIT_CPU,20,21),"fsize":limited(resource.RLIMIT_FSIZE,32 << 20,32 << 20),"core":limited(resource.RLIMIT_CORE,0,0)}
    fd = open_root(ROOT)
    try:
        mp = {"bytes":8831,"sha256":MANIFEST_SHA}
        raw,mstat = read(fd,"ARTIFACT_MANIFEST.json",mp)
        manifest = json.loads(raw,object_pairs_hook=unique)
        need(manifest["schema"] == "hepta.policy-coordinate.artifacts.v1" and manifest["complete"] is True and manifest["manifest_excludes_itself"] is True,"complete manifest")
        pins = manifest["files"]
        need(type(pins) is dict and len(pins) == 59 and "ARTIFACT_MANIFEST.json" not in pins,"59 originals plus manifest")
        need(all(k == v["name"] for k,v in pins.items()),"manifest names")
        pins = {**pins,"ARTIFACT_MANIFEST.json":mp}
        need(sum(x["bytes"] for x in pins.values()) == 10037249,"fixed complete bytes")
        OUT.mkdir(mode=0o700,exist_ok=False)
        rows = []
        archive = OUT/"originals_60.zip"
        with zipfile.ZipFile(archive,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=False) as z:
            for name in sorted(pins):
                b,observed = read(fd,name,pins[name])
                zi = zipfile.ZipInfo(name,(1980,1,1,0,0,0))
                zi.compress_type = zipfile.ZIP_DEFLATED
                zi.external_attr = (0o100600 << 16)
                z.writestr(zi,b,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
                rows.append({"name":name,"bytes":len(b),"sha256":sha(b),"stat":observed})
        for row in rows:
            b,observed = read(fd,row["name"],row)
            need(observed == row["stat"],"original unchanged at final read")
        need(read(fd,"ARTIFACT_MANIFEST.json",mp) == (raw,mstat),"manifest unchanged")
        with zipfile.ZipFile(archive) as z:
            need(len(z.infolist()) == 60 and z.testzip() is None,"all sixty ZIP CRCs")
        with open(archive,"rb") as f:
            os.fsync(f.fileno())
            data = f.read((16 << 20)+1)
        need(len(data) <= 16 << 20,"archive cap")
        receipt = {"schema":"hepta.policy.coordinate.preservation.v1","complete":True,"source_sha256":sys.argv[1],"manifest_sha256":MANIFEST_SHA,"files":rows,"original_bytes":10037249,"archive_bytes":len(data),"archive_sha256":sha(data),"archive_git_blob":hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest(),"limits":limits,"wall_seconds":time.monotonic()-T0,"cpu_seconds":time.process_time()-C0,"peak_rss_bytes":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,"science_or_archived_code_executed":False,"resource_snapshot_before_receipt":True}
        with open(OUT/"receipt.json","x",encoding="utf-8") as f:
            f.write(json.dumps(receipt,sort_keys=True,separators=(",",":"))+"\n")
            f.flush()
            os.fsync(f.fileno())
        print(json.dumps({k:receipt[k] for k in ("complete","archive_bytes","archive_sha256","original_bytes")}),flush=True)
    finally:
        os.close(fd)
if __name__ == "__main__":
    main()
