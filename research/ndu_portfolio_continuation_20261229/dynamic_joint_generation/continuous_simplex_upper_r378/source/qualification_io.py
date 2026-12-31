"""Create-only bounded evidence with reserved final receipt space."""
import hashlib
import json
import os
import traceback
from pathlib import Path
from fixed_spec import FILE_BYTES,OUTPUT_BYTES,FINAL_RESERVE,MAX_OUTPUT_FILES
from saved_inputs import read_regular

def encode(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False)+"\n").encode()

def error_record(error):
    rendered = "".join(traceback.format_exception(type(error),error,error.__traceback__))
    return {"type":type(error).__name__,"message":str(error)[:4096],
            "traceback":rendered[:65536],"traceback_truncated":len(rendered)>65536}

class Evidence:
    def __init__(self,path):
        self.root = Path(path)
        self.root.mkdir(mode=0o700,parents=False,exist_ok=False)
        self.reserved = 0
        self.attempts = []
        self.seals = {}
        self.io_failures = []

    def write(self,name,value,final=False):
        if "/" in name or "\\" in name or name in (".","..") or len(name)>128:
            raise ValueError("flat bounded artifact name")
        if name in self.seals or any(x["name"]==name for x in self.attempts):
            raise FileExistsError("artifact already attempted")
        payload = encode(value)
        if len(payload)>FILE_BYTES or (final and len(payload)>FINAL_RESERVE):
            raise ValueError("artifact fixed file/reserved byte cap")
        limit = OUTPUT_BYTES if final else OUTPUT_BYTES-FINAL_RESERVE
        if self.reserved+len(payload)>limit or len(self.attempts)>=MAX_OUTPUT_FILES:
            raise ValueError("artifact fixed total byte/file cap")
        attempt = {"name":name,"reserved_bytes":len(payload),"opened":False,
                   "written_bytes":0,"closed":False,"readback_equal":False}
        self.attempts.append(attempt)
        self.reserved += len(payload)
        fd = None
        primary = None
        path = self.root/name
        try:
            fd = os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            attempt["opened"] = True
            view = memoryview(payload)
            while view:
                n = os.write(fd,view)
                if n<=0:
                    raise OSError("non-progressing artifact write")
                attempt["written_bytes"] += n
                view = view[n:]
            os.fsync(fd)
        except BaseException as error:
            primary = error
        finally:
            if fd is not None:
                try:
                    os.close(fd)
                    attempt["closed"] = True
                except BaseException as error:
                    self.io_failures.append({"name":name,"phase":"close","error":error_record(error)})
                    if primary is None:
                        primary = error
                    else:
                        primary.add_note("additional artifact close failure: "+repr(error))
        if primary is not None:
            self.io_failures.append({"name":name,"phase":"write","error":error_record(primary)})
            raise primary
        try:
            copied = read_regular(path,FILE_BYTES)
            if copied != payload:
                raise OSError("artifact full readback mismatch")
            attempt["readback_equal"] = True
        except BaseException as error:
            self.io_failures.append({"name":name,"phase":"readback","error":error_record(error)})
            raise
        seal = {"bytes":len(payload),"sha256":hashlib.sha256(payload).hexdigest()}
        self.seals[name] = seal
        return seal

    def read(self,name):
        if name not in self.seals:
            raise ValueError("only completed sealed artifact may be read")
        data = read_regular(self.root/name,FILE_BYTES)
        seal = self.seals[name]
        if len(data)!=seal["bytes"] or hashlib.sha256(data).hexdigest()!=seal["sha256"]:
            raise ValueError("sealed artifact identity changed")
        return json.loads(data)

    def snapshot(self):
        return {"reserved_bytes":self.reserved,"ordinary_limit":OUTPUT_BYTES-FINAL_RESERVE,
                "final_reserve":FINAL_RESERVE,"attempts":[dict(x) for x in self.attempts],
                "sealed_files":dict(self.seals),"io_failures":list(self.io_failures)}

def source_snapshot(root):
    root = Path(root)
    freeze_raw = read_regular(root/"SOURCE_FREEZE.json",128<<10)
    freeze = json.loads(freeze_raw)
    if freeze.get("schema")!="ndu.dynamic.simplex.upper.source-freeze.v1":
        raise ValueError("source freeze schema")
    members = freeze.get("members")
    if type(members) is not list or not 1<=len(members)<=24:
        raise ValueError("bounded source member list")
    names = [r.get("name") for r in members]
    if any(type(n) is not str or "/" in n or "\\" in n for n in names) or len(set(names))!=len(names):
        raise ValueError("source member paths")
    snapshot = {}
    for row in members:
        data = read_regular(root/row["name"],256<<10)
        pin = {"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}
        if pin != {"bytes":row.get("bytes"),"sha256":row.get("sha256")}:
            raise ValueError("source identity: "+row["name"])
        snapshot[row["name"]] = pin
    snapshot["SOURCE_FREEZE.json"] = {
        "bytes":len(freeze_raw),"sha256":hashlib.sha256(freeze_raw).hexdigest()}
    return snapshot
