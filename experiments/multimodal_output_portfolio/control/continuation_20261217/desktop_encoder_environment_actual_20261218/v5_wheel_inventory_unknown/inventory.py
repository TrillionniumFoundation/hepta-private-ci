"""Read-only inventory of fixed V5-owned wheel temporaries; no model imports or network."""
import email.parser
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import resource
import stat
import sys
import time
import zipfile
BASE="/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python"
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v5")
LOCK_SHA="c772eb3e27f65dac718c10edf74c2b89447ad17f47587f6845bc30db8b015621"
RECEIPT_SHA="d1b0ffe39cf8175ec51ac016e75745691cfc953042093b923d0357ead704e369"
START=time.monotonic()
R={"schema":"hepta.encoder.v5-owned-wheel-inventory.v1","complete":False,"entries":[],
   "input_tree_modified":False,"network_requests":0,"model_imported":False}
ROW_BYTES=0
def need(ok,why):
    if not ok:raise RuntimeError(why)
def check():need(time.monotonic()-START<45,"CHECKPOINT_DEADLINE")
def stamp(s):
    return {k:str(getattr(s,k)) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")}
def small(path,limit,expected=None):
    need(path.resolve()==path and not path.is_symlink(),"NO_SYMLINK_INPUT")
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW),"rb") as f:
        a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_size<=limit,"SMALL_INPUT_BOUND")
        b=f.read(limit+1);z=os.fstat(f.fileno())
    need(stamp(a)==stamp(z) and len(b)==a.st_size,"SMALL_INPUT_CHANGED")
    if expected:need(hashlib.sha256(b).hexdigest()==expected,"SMALL_INPUT_SHA")
    return b
def append(row):
    global ROW_BYTES
    ROW_BYTES+=len(json.dumps(row,ensure_ascii=False,allow_nan=False).encode())
    need(len(R["entries"])<512 and ROW_BYTES<=196608,"INVENTORY_OUTPUT_BOUND")
    R["entries"].append(row)
def main():
    need(sys.executable==BASE and platform.python_version()=="3.12.3"
         and platform.system()=="Linux" and len(sys.argv)==2,"FIXED_ENTRY")
    own=small(Path(__file__),16384)
    need(hashlib.sha256(own).hexdigest()==sys.argv[1],"SOURCE_SHA")
    R["source"]={"bytes":len(own),"sha256":sys.argv[1]}
    need(ROOT.resolve()==ROOT and ROOT.is_dir() and not ROOT.is_symlink(),"FIXED_ROOT")
    lock_path=ROOT/"evidence"/"wheel_lock.original.json"
    receipt_path=ROOT/"evidence"/"environment_receipt.json"
    raw=small(lock_path,65536,LOCK_SHA);old=small(receipt_path,65536,RECEIPT_SHA)
    lock=json.loads(raw);receipt=json.loads(old)
    need(lock["schema"]=="hepta.encoder.wheelhouse-lock.v1" and len(lock["wheels"])==24
         and receipt["schema"]=="hepta.encoder.desktop-environment-preparation.v5"
         and receipt["environment_prepared"] is False and receipt["unsafe_child_group"] is False,
         "FIXED_FAILED_V5")
    expected={w["filename"]:w for w in lock["wheels"]}
    need(len(expected)==24 and sum(w["bytes"] for w in expected.values())==55350765,"FIXED_WHEEL_SET")
    R.update(lock_sha256=LOCK_SHA,failed_receipt_sha256=RECEIPT_SHA)
    stack=[(ROOT/"wheelhouse",0),(ROOT/"tmp",0)]
    hashed_bytes=0
    while stack:
        check();directory,depth=stack.pop()
        need(depth<=6 and directory.resolve()==directory and directory.is_relative_to(ROOT)
             and not directory.is_symlink(),"DIRECTORY_SCOPE")
        entries=[]
        with os.scandir(directory) as iterator:
            for e in iterator:
                need(len(entries)<512,"DIRECTORY_ENTRY_BOUND");entries.append(e)
        for e in sorted(entries,key=lambda x:x.name):
            check();p=Path(e.path);before=e.stat(follow_symlinks=False)
            row={"path":str(p.relative_to(ROOT)),"stat":stamp(before)}
            need(len(row["path"].encode())<=1024,"RELATIVE_PATH_BOUND")
            if stat.S_ISLNK(before.st_mode):
                row["kind"]="symlink_not_followed";append(row);continue
            if stat.S_ISDIR(before.st_mode):
                row["kind"]="directory";append(row);stack.append((p,depth+1));continue
            if not stat.S_ISREG(before.st_mode):
                row["kind"]="nonregular_not_opened";append(row);continue
            row.update(kind="regular",bytes=before.st_size)
            w=expected.get(e.name)
            if w is None:
                row["body_read"]=False;row["fixed_wheel"]=False;append(row);continue
            hashed_bytes+=before.st_size
            need(0<=before.st_size<=134217728 and hashed_bytes<=268435456,"HASH_INPUT_BOUND")
            with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW),"rb") as f:
                a=os.fstat(f.fileno());need(stamp(a)==stamp(before) and stat.S_ISREG(a.st_mode),"FILE_OPEN_CHANGED")
                h=hashlib.sha256();n=0
                for chunk in iter(lambda:f.read(1048576),b""):
                    check();n+=len(chunk);need(n<=a.st_size,"FILE_GROWTH");h.update(chunk)
                row.update(body_read=True,fixed_wheel=True,sha256=h.hexdigest(),
                           expected_bytes=w["bytes"],expected_sha256=w["sha256"])
                row["full_wheel_verified"]=n==w["bytes"] and h.hexdigest()==w["sha256"]
                row["metadata_verified"]=False
                if row["full_wheel_verified"]:
                    f.seek(0)
                    with zipfile.ZipFile(f) as z:
                        members=[x for x in z.infolist() if len(PurePosixPath(x.filename).parts)==2
                                 and PurePosixPath(x.filename).parts[0].endswith(".dist-info")
                                 and PurePosixPath(x.filename).parts[1]=="METADATA"]
                        need(len(members)==1 and members[0].file_size==w["metadata_bytes"]<=2097152,"WHEEL_METADATA_SIZE")
                        data=z.read(members[0])
                    need(hashlib.sha256(data).hexdigest()==w["metadata_sha256"],"WHEEL_METADATA_SHA")
                    m=email.parser.BytesParser().parsebytes(data)
                    need(m["Name"].lower().replace("_","-").replace(".","-")==w["name"]
                         and m["Version"]==w["version"] and m.get("Requires-Python")==w["requires_python"]
                         and m.get_all("Requires-Dist",[])==w["requires_dist"],"WHEEL_METADATA_FIELDS")
                    row["metadata_verified"]=True
                after=os.fstat(f.fileno())
            need(stamp(a)==stamp(after) and n==a.st_size,"FILE_CHANGED_DURING_READ")
            row["stat_after"]=stamp(after);append(row)
    need(small(lock_path,65536,LOCK_SHA)==raw and small(receipt_path,65536,RECEIPT_SHA)==old,"INPUT_CHANGED")
    R.update(complete=True,hashed_bytes=hashed_bytes,
             verified_candidates=[x["path"] for x in R["entries"] if x.get("full_wheel_verified") and x.get("metadata_verified")])
if __name__=="__main__":
    code=1
    try:main();code=0
    except BaseException as exc:R["error"]=repr(exc)
    finally:
        u=resource.getrusage(resource.RUSAGE_SELF)
        R.update(elapsed_seconds=time.monotonic()-START,cpu_seconds=u.ru_utime+u.ru_stime,maxrss_bytes=u.ru_maxrss*1024)
        raw=(json.dumps(R,sort_keys=True,allow_nan=False)+"\n").encode()
        need(len(raw)<=262144,"FINAL_OUTPUT_BOUND");sys.stdout.buffer.write(raw)
    raise SystemExit(code)
