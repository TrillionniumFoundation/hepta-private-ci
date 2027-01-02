"""Create-only byte staging from the already preserved cold-R1 archive.
Only the ten frozen members are decompressed; no JSON data, NPY or F32 is decoded.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import time
import zipfile

ARCHIVE_BYTES=7043918
ARCHIVE_SHA="8590fcf06014c23167b5ef4b9518a96b062040b51c06a860a35679f03b8c683d"

def require(x,s):
    if not x:raise ValueError(s)

def write_new(path,raw):
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        view=memoryview(raw)
        while view:
            n=os.write(fd,view);require(n>0,"WRITE_PROGRESS");view=view[n:]
        os.fsync(fd)
    finally:os.close(fd)
    require(path.read_bytes()==raw,"READBACK")

def main():
    p=argparse.ArgumentParser()
    for k in ("archive","binding","binding-sha","output"):p.add_argument("--"+k,required=True)
    a=p.parse_args();started=time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU,(10,11))
    resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
    signal.signal(signal.SIGALRM,lambda *_:os._exit(124));signal.alarm(15)
    raw=Path(a.binding).read_bytes()
    require(len(raw)<=65536 and hashlib.sha256(raw).hexdigest()==a.binding_sha,"BINDING_SHA")
    binding=json.loads(raw);files=binding["files"];require(type(files)is list and len(files)==10,"TEN_FILES")
    archive=Path(a.archive);st=archive.lstat()
    require(stat.S_ISREG(st.st_mode) and st.st_size==ARCHIVE_BYTES,"ORIGINAL_ARCHIVE_SIZE")
    fd=os.open(archive,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        before=os.fstat(fd);h=hashlib.sha256();n=0
        while True:
            b=os.read(fd,65536)
            if not b:break
            n+=len(b);require(n<=ARCHIVE_BYTES,"ARCHIVE_READ_BOUND");h.update(b)
        after=os.fstat(fd)
        require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
                (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns),
                "ARCHIVE_DURING_READ")
        require(n==ARCHIVE_BYTES and h.hexdigest()==ARCHIVE_SHA,"ORIGINAL_ARCHIVE_SHA")
        os.lseek(fd,0,os.SEEK_SET)
        with os.fdopen(os.dup(fd),"rb") as stream:
            with zipfile.ZipFile(stream) as z:
                members=z.infolist();require(len(members)==182,"ORIGINAL_CENTRAL_COUNT")
                require(len({i.filename for i in members})==len(members),"NO_DUPLICATE_MEMBERS")
                values=[];total=0
                for item in files:
                    require(time.monotonic()-started<14,"STAGING_WALL")
                    name=item["name"];require("/" not in name and name not in (".",".."),"FLAT_INPUT_NAME")
                    info=z.getinfo(item["path"])
                    require(not info.is_dir() and info.file_size==item["bytes"] and info.file_size<=1<<20
                            and not info.flag_bits&1,"SELECTED_MEMBER_BOUND")
                    raw=z.read(info);require(len(raw)==item["bytes"] and
                              hashlib.sha256(raw).hexdigest()==item["sha256"],"SELECTED_MEMBER_SHA")
                    total+=len(raw);require(total<=3<<20,"SELECTED_TOTAL")
                    values.append((name,raw,item))
        final=os.fstat(fd)
        require((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==
                (final.st_dev,final.st_ino,final.st_size,final.st_mtime_ns,final.st_ctime_ns),
                "ARCHIVE_AFTER_SELECTED_READ")
    finally:os.close(fd)
    out=Path(a.output);require(out.is_absolute() and not out.exists(),"NEW_INPUT_NAMESPACE")
    out.mkdir(mode=0o700,exist_ok=False)
    for name,raw,item in values:write_new(out/name,raw)
    receipt={"schema":"hepta.same12.f32-finite-repair.byte-stage.v1",
             "execution_id":binding["execution_id"],"archive_bytes":ARCHIVE_BYTES,
             "archive_sha256":ARCHIVE_SHA,"files":files,"selected_bytes":total,
             "JSON_data_decoded":0,"F32_decoded":0,"solver_or_model_calls":0}
    write_new(out/"BYTE_STAGING_RECEIPT.private.json",
              (json.dumps(receipt,indent=2,sort_keys=True)+"\n").encode())
    for d in (out,out.parent):
        f=os.open(d,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:os.fsync(f)
        finally:os.close(f)
    print(json.dumps({"input_root":str(out),"selected_files":10,"selected_bytes":total,
                      "wall_seconds_after_fsync":time.monotonic()-started}))
if __name__=="__main__":main()
