"""After whole-group cleanup only: pack fixed original native-leaf files."""
import hashlib
import json
import os
from pathlib import Path
import stat
import zipfile

ALLOWED={"REQUEST.bin","CLAIM_BEFORE_FORK.json","NATIVE.bin","STDERR.log","PROCESS.json"}
def pin(raw): return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def pack(root,destination):
    root=Path(root);destination=Path(destination)
    if not root.exists(): return None
    if root.is_symlink() or not root.is_dir(): raise ValueError("owned native root")
    folders=sorted(root.iterdir())
    if len(folders)>160: raise ValueError("native attempt cap")
    members={};total=0
    for ordinal,folder in enumerate(folders):
        if folder.name!=format(ordinal,"04d") or folder.is_symlink() or not folder.is_dir():
            raise ValueError("fixed contiguous native attempt directories")
        for path in sorted(folder.iterdir()):
            st=path.lstat()
            if (path.name not in ALLOWED or not stat.S_ISREG(st.st_mode)
                    or st.st_nlink!=1 or st.st_size>1<<20):
                raise ValueError("bounded native leaf prefix")
            raw=path.read_bytes()
            if len(raw)!=st.st_size: raise ValueError("stable native prefix length")
            total+=len(raw)
            if total>20<<20: raise ValueError("whole native prefix20MiB")
            members[folder.name+"/"+path.name]=raw
    manifest={n:pin(b) for n,b in members.items()}
    with zipfile.ZipFile(destination,"x",compression=zipfile.ZIP_DEFLATED) as z:
        for n,b in members.items(): z.writestr(n,b)
        z.writestr("NATIVE_MEMBER_PINS.json",json.dumps(manifest,sort_keys=True,separators=(",",":")))
    with destination.open("rb") as stream: os.fsync(stream.fileno())
    fd=os.open(destination.parent,os.O_RDONLY|os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    with zipfile.ZipFile(destination) as z:
        if set(z.namelist())!=set(manifest)|{"NATIVE_MEMBER_PINS.json"} or z.testzip() is not None:
            raise ValueError("whole native archive")
        for n,b in members.items():
            if z.read(n)!=b: raise ValueError("native archive byte readback")
    raw=destination.read_bytes()
    if len(raw)>20<<20: raise ValueError("native ZIP20MiB")
    return dict(pin(raw),members=len(manifest)+1,original_bytes=total,
        scope="Entire fixed native prefix; successful and failed returned frames remain original.")
