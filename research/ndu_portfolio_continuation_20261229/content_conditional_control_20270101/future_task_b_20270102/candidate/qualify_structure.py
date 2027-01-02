"""Create-only, 30-second, stdlib-only structural qualification; no native invocation."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import struct
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent

class Deadline(BaseException):
    pass

def alarm(signum, frame):
    raise Deadline("fixed 30-second structural qualification deadline")

def pin(raw):
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

def read(path, maximum=2097152):
    if path.is_symlink() or not path.is_file():
        raise ValueError("regular source member")
    before=path.stat()
    if not 0 < before.st_size <= maximum:
        raise ValueError("bounded source member")
    raw=path.read_bytes()
    after=path.stat()
    fields=("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")
    if len(raw)!=before.st_size or any(getattr(before,k)!=getattr(after,k) for k in fields):
        raise ValueError("source changed during read")
    return raw

def snapshot(freeze):
    rows,names=[],set()
    for expected in freeze["files"]:
        name=expected["path"]
        rel=PurePosixPath(name)
        if rel.is_absolute() or ".." in rel.parts or name!=rel.as_posix() or name in names:
            raise ValueError("distinct contained source")
        names.add(name)
        current=HERE
        for part in rel.parts:
            current=current/part
            if current.is_symlink():
                raise ValueError("no source symlink")
        actual=pin(read(current))
        if actual!={k:expected[k] for k in ("bytes","sha256")}:
            raise ValueError("frozen member: "+name)
        rows.append(dict(path=name,**actual))
    if not 1<=len(rows)<=40:
        raise ValueError("bounded closed source inventory")
    return rows

class Guard:
    def __init__(self):
        self.forbidden_imports=self.forbidden_effects=0
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] in {"torch","numpy","scipy","sympy","sqlite3"}:
            self.forbidden_imports+=1
            raise ImportError("no tensor, model, database, or alternative numerical runtime")
        return None
    def audit(self,event,args):
        if event in {"subprocess.Popen","os.system","os.exec","os.fork","os.forkpty",
                     "os.posix_spawn","sqlite3.connect","ctypes.dlopen"} or event.startswith("socket."):
            self.forbidden_effects+=1
            raise RuntimeError("no external effect: "+event)

def write_json(path,value):
    with path.open("x") as f:
        json.dump(value,f,sort_keys=True,indent=2,allow_nan=False)
        f.write("\n")
        f.flush()
        os.fsync(f.fileno())

def main():
    began=time.perf_counter()
    p=argparse.ArgumentParser()
    p.add_argument("--freeze-sha256",required=True)
    p.add_argument("--output",required=True,type=Path)
    args=p.parse_args()
    args.output.mkdir(mode=0o700,parents=False,exist_ok=False)
    result=dict(schema="hepta.paired-future-law-structure-result.v1",passed=False,
        requested_freeze_sha256=args.freeze_sha256,source_before=None,source_after=None,
        actual_media_read=False,model_calls=0,native_calls=0,inverse_roots=0,owner_calls=0,
        no_automatic_retry=True,authenticates_real_future_bank=False)
    guard,freeze,before=Guard(),None,None
    signal.signal(signal.SIGALRM,alarm)
    signal.alarm(30)
    try:
        os.umask(0o077)
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
        resource.setrlimit(resource.RLIMIT_AS,(512<<20,512<<20))
        resource.setrlimit(resource.RLIMIT_CPU,(20,25))
        resource.setrlimit(resource.RLIMIT_FSIZE,(4<<20,4<<20))
        raw=read(HERE/"SOURCE_FREEZE.json")
        if hashlib.sha256(raw).hexdigest()!=args.freeze_sha256:
            raise ValueError("caller-pinned new qualification freeze")
        freeze=json.loads(raw)
        if freeze["schema"]!="hepta.paired-future-law-qualification-source.v1":
            raise ValueError("new independent qualification source")
        before=snapshot(freeze)
        result["source_before"]=before
        if (sys.float_info.radix,sys.float_info.mant_dig,sys.float_info.max_exp)!=(2,53,1024):
            raise ValueError("binary64 host words")
        if struct.pack(">d",0.1).hex()!="3fb999999999999a":
            raise ValueError("exact fixed beta word")
        result["environment"]=dict(python=sys.version,executable=sys.executable,
            byteorder=sys.byteorder,affinity=sorted(os.sched_getaffinity(0)),
            per_process_as=list(resource.getrlimit(resource.RLIMIT_AS)),
            total_memory_enforcement="rlimit is not cgroup")
        sys.dont_write_bytecode=True
        sys.path.insert(0,str(HERE))
        sys.meta_path.insert(0,guard)
        sys.addaudithook(guard.audit)
        from qualification_checks import run_checks
        run_checks(result)
        if guard.forbidden_imports or guard.forbidden_effects:
            raise AssertionError("forbidden operation attempted")
        result["passed"]=True
    except BaseException as error:
        result.update(passed=False,error_type=type(error).__name__,error=str(error),
                      traceback=traceback.format_exc())
    finally:
        signal.alarm(0)
        if freeze is not None and before is not None:
            try:
                after=snapshot(freeze)
                result["source_after"]=after
                if before!=after or hashlib.sha256(read(HERE/"SOURCE_FREEZE.json")).hexdigest()!=args.freeze_sha256:
                    raise ValueError("frozen source changed")
            except BaseException as error:
                result.update(passed=False,post_identity_error=type(error).__name__+":"+str(error))
        result.update(forbidden_import_attempts=guard.forbidden_imports,
            forbidden_effect_attempts=guard.forbidden_effects,
            elapsed_seconds_including_identity=time.perf_counter()-began)
        write_json(args.output/"RESULT.json",result)
    print(json.dumps(dict(passed=result["passed"],checks=len(result.get("checks",[])),
                         new_model_calls=0,new_native_calls=0),sort_keys=True))
    return 0 if result["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
