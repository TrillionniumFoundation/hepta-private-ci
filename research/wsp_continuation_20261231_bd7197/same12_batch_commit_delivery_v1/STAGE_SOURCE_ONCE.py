"""Create-only byte/source staging. No optimizer, target module, or input decoding."""
import ast
import base64
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import resource
import signal
import stat
import sys
import time
import traceback
import zipfile
import zlib

KEY = "wsp-bd719729-same12-matched-execution-v5-batch-commit-r1"
BASE = "/home/qian-qi/HeptaRuntimeTasks/wsp-same12-batch-commit-bd719729-r1"
PARENT = "/home/qian-qi/HeptaRuntimeTasks"
FREEZE_SHA = "022e36a44b095a1e5438fdef3a4f0ab0a960f81fd07208cbfe5e1b14a9545d06"
ZIP_ID = {"bytes":511494,"sha256":"701079a22714bcccd0eb89336f9bb3f6e9cfcbb5d7a93413dd51fc0c379f6eca"}
ZLIB_ID = {"bytes":144112,"sha256":"9dc976fd6b13713db4d3c2136d0f72ddf97f5fe3d616170910252136f3b2058b"}
ORIGINAL = {
    "path":"/home/qian-qi/HeptaRuntimeTasks/wsp-same12-schur-tokens-bd719729-r1/private_inputs/ORIGINAL_STAGE_A.zip",
    "bytes":748086,
    "sha256":"6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e"}
PYTHON = {
    "path":"/home/qian-qi/.local/share/ndu-natural-residual-env-recovery-ca8ebade3ce1-v3/venv/bin/python",
    "bytes":8020928,"sha256":"e50d468e8b0adfb05733f5b87b3cff34829c4a8c1aea50c865aa8bdfe4bb150f"}
TIMEOUT = {"path":"/usr/lib/cargo/bin/coreutils/timeout",
    "bytes":11807104,"sha256":"5f38b5ed469e7b3c11ab75230de360651268d983260b5c9cea36f81a5a8ed842"}
STARTED = None
ROOT_FD = None
WRITTEN = {}
MAX_TOTAL = 4 << 20
MAX_FILES = 80

def need(ok, code):
    if not ok:
        raise ValueError(code)

def due():
    need(time.monotonic()-STARTED < 80, "SOURCE_STAGE_WORK_BOUND")

def body(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")

def digest(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def unique(items):
    out = {}
    for k,v in items:
        need(k not in out, "DUPLICATE_KEY")
        out[k] = v
    return out

def parse(raw):
    return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda x: (_ for _ in ()).throw(ValueError("NONFINITE_JSON")))

def relative(name):
    need(type(name) is str and 0 < len(name) <= 240, "RELATIVE_LENGTH")
    p = PurePosixPath(name)
    need(not p.is_absolute() and str(p)==name and all(x not in ("",".","..") for x in p.parts), "RELATIVE_PATH")
    return p.parts

def safe_absolute(path):
    p = Path(path)
    need(p.is_absolute() and str(p)==path and ".." not in p.parts, "ABSOLUTE_PATH")
    for item in (p,*p.parents):
        need(not item.is_symlink(), "NO_SYMLINK_PATH")
    return p

def stable_keys(s):
    return tuple(getattr(s,k) for k in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns","st_mode","st_nlink"))

def stable_file(path, expected, keep=False, maximum=32<<20, require_single_link=True):
    p = safe_absolute(path)
    fd = os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and (not require_single_link or before.st_nlink==1) and 0<=before.st_size<=maximum, "REGULAR_BOUND_INPUT")
        h,count,parts = hashlib.sha256(),0,[]
        while True:
            due()
            chunk = os.read(fd,65536)
            if not chunk: break
            count += len(chunk)
            need(count<=maximum,"STREAM_CAP")
            h.update(chunk)
            if keep: parts.append(chunk)
        after,named = os.fstat(fd),p.lstat()
        need(stable_keys(before)==stable_keys(after)==stable_keys(named) and count==before.st_size,"STABLE_FD_NAME")
        result={"bytes":count,"sha256":h.hexdigest()}
        need(result==expected,"EXACT_STREAM_IDENTITY")
        return (b"".join(parts) if keep else None),{"path":str(p),**result,"stat":list(stable_keys(after))}
    finally:
        os.close(fd)

def open_parent(parts):
    fd=os.dup(ROOT_FD)
    try:
        for part in parts[:-1]:
            new=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            os.close(fd);fd=new
        return fd
    except BaseException:
        os.close(fd)
        raise

def create_dir(parts):
    fd=os.dup(ROOT_FD)
    try:
        for part in parts:
            try:
                os.mkdir(part,mode=0o700,dir_fd=fd)
                os.fsync(fd)
            except FileExistsError:
                pass
            new=os.open(part,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=fd)
            os.close(fd);fd=new
    finally:
        os.close(fd)

def create(name, raw):
    due()
    parts=relative(name)
    need(type(raw) is bytes and len(raw)<=1<<20,"ONE_STAGE_FILE_CAP")
    need(name not in WRITTEN and len(WRITTEN)<MAX_FILES
         and sum(x["bytes"] for x in WRITTEN.values())+len(raw)<=MAX_TOTAL,"STAGE_ACCOUNTING_CAP")
    parent=open_parent(parts)
    try:
        fd=os.open(parts[-1],os.O_RDWR|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=parent)
        try:
            view=memoryview(raw)
            while view:
                due();n=os.write(fd,view)
                need(n>0,"WRITE_PROGRESS");view=view[n:]
            os.fsync(fd)
            before=os.fstat(fd);os.lseek(fd,0,os.SEEK_SET)
            h,count=hashlib.sha256(),0
            while True:
                due();chunk=os.read(fd,65536)
                if not chunk:break
                need(chunk==raw[count:count+len(chunk)],"FULL_EXACT_BYTE_READBACK")
                h.update(chunk);count+=len(chunk)
            after=os.fstat(fd)
            named=os.stat(parts[-1],dir_fd=parent,follow_symlinks=False)
            need(stable_keys(before)==stable_keys(after)==stable_keys(named)
                 and stat.S_ISREG(after.st_mode) and after.st_nlink==1
                 and count==len(raw) and h.hexdigest()==digest(raw)["sha256"],"STAGE_FINAL_READBACK")
        finally:os.close(fd)
        os.fsync(parent)
    finally:os.close(parent)
    WRITTEN[name]=digest(raw)
    return WRITTEN[name]

def inventory():
    result={}
    for parent,dirs,files in os.walk(BASE,followlinks=False):
        due()
        for name in dirs:
            st=(Path(parent)/name).lstat()
            need(stat.S_ISDIR(st.st_mode),"ONLY_REAL_DIRECTORIES")
        for name in files:
            p=Path(parent)/name;rel=p.relative_to(BASE).as_posix()
            need(rel in WRITTEN,"NO_UNKNOWN_STAGE_FILE")
            stable_file(str(p),WRITTEN[rel],maximum=1<<20)
            result[rel]=WRITTEN[rel]
    need(result==WRITTEN,"EXACT_STAGE_FILE_SET")
    return result

def decode_source(stdin_raw):
    need(len(stdin_raw)<=1<<20,"STDIN_CAP")
    request=parse(stdin_raw)
    need(set(request)=={"schema","execution_id","source_freeze_sha256","zlib_base64","original_archive"}
         and request["schema"]=="hepta.same12.batch-source-stage-input.v1"
         and request["execution_id"]==KEY and request["source_freeze_sha256"]==FREEZE_SHA
         and request["original_archive"]==ORIGINAL,"FIXED_STAGE_REQUEST")
    text=request["zlib_base64"]
    need(type(text) is str and len(text)<=300000,"BASE64_CAP")
    compressed=base64.b64decode(text,validate=True)
    need(digest(compressed)==ZLIB_ID,"ZLIB_PIN")
    decoder=zlib.decompressobj()
    raw=decoder.decompress(compressed,ZIP_ID["bytes"]+1)
    need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
         and digest(raw)==ZIP_ID,"ONE_ZLIB_FRAME_EXACT_ZIP")
    files={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries=z.infolist()
        need(len(entries)==68 and len(z.namelist())==len(set(z.namelist())),"EXACT68_ZIP")
        for item in entries:
            relative(item.filename)
            mode=item.external_attr>>16
            need(not item.is_dir() and stat.S_ISREG(mode) and stat.S_IMODE(mode)==0o600
                 and item.compress_type==zipfile.ZIP_STORED and not item.flag_bits&1
                 and item.file_size<=1<<20,"FROZEN_REGULAR_ZIP_MEMBER")
            content=z.read(item)
            need(len(content)==item.file_size,"ZIP_FULL_CRC_READ")
            files[item.filename]=content
    need(sum(map(len,files.values()))==502728,"FIXED_DECOMPRESSED_TOTAL")
    freeze_raw=files["SOURCE_FREEZE.json"]
    need(digest(freeze_raw)=={"bytes":10403,"sha256":FREEZE_SHA},"SOURCE_FREEZE_PIN")
    freeze=parse(freeze_raw)
    need(freeze["schema"]=="hepta.same12.source-freeze.v5" and freeze["execution_id"]==KEY
         and len(freeze["files"])==67 and set(files)==set(freeze["files"])|{"SOURCE_FREEZE.json"},"FREEZE_CLOSURE")
    for name,expected in freeze["files"].items():
        need(digest(files[name])==expected,"EVERY_SOURCE_SHA")
    parsed=[]
    for name in sorted(files):
        if name.endswith(".py"):
            ast.parse(files[name],filename=name)
            parsed.append(name)
    need(len(parsed)==42 and sum(name.startswith("source/") for name in parsed)==34,"FIXED_AST_COUNT")
    return raw,files,parsed

def stop(signum, frame):
    os._exit(124 if signum==signal.SIGALRM else 152 if signum==signal.SIGXCPU else 143)

def main():
    global STARTED,ROOT_FD
    STARTED=time.monotonic()
    for sig in (signal.SIGALRM,signal.SIGTERM,signal.SIGXCPU):signal.signal(sig,stop)
    signal.setitimer(signal.ITIMER_REAL,85)
    os.umask(0o077)
    for kind,limits in ((resource.RLIMIT_CPU,(25,30)),(resource.RLIMIT_AS,(256<<20,256<<20)),(resource.RLIMIT_FSIZE,(4<<20,4<<20)),(resource.RLIMIT_CORE,(0,0))):
        old=resource.getrlimit(kind)
        need(all(o==resource.RLIM_INFINITY or o>=n for o,n in zip(old,limits)),"NO_INHERITED_LIMIT_INCREASE")
        resource.setrlimit(kind,limits)
    cpus=os.sched_getaffinity(0);need(bool(cpus),"AVAILABLE_CPU");os.sched_setaffinity(0,{min(cpus)})
    if os.getpriority(os.PRIO_PROCESS,0)<15:os.nice(15-os.getpriority(os.PRIO_PROCESS,0))
    need(sys.version_info[:3]==(3,12,3) and sys.flags.isolated==1 and sys.dont_write_bytecode
         and sys.executable==PYTHON["path"] and str(Path(sys.executable).resolve(strict=True))==PYTHON["path"],"EXACT_COPIED_INVOCATION")
    stdin_raw=sys.stdin.buffer.read((1<<20)+1)
    raw_zip,files,parsed=decode_source(stdin_raw)
    _,py_before=stable_file(PYTHON["path"],{k:PYTHON[k] for k in ("bytes","sha256")},require_single_link=False)
    _,timeout_before=stable_file(TIMEOUT["path"],{k:TIMEOUT[k] for k in ("bytes","sha256")},require_single_link=False)
    original,original_before=stable_file(ORIGINAL["path"],{k:ORIGINAL[k] for k in ("bytes","sha256")},keep=True,maximum=1<<20)
    parent=safe_absolute(PARENT)
    need(parent.is_dir() and not os.path.lexists(BASE),"FRESH_STAGE_BASE")
    fs=os.statvfs(parent);need(fs.f_bavail*fs.f_frsize>=64<<20,"SOURCE_STAGE_FREE_SPACE")
    parent_fd=os.open(parent,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        os.mkdir(Path(BASE).name,mode=0o700,dir_fd=parent_fd)
        os.fsync(parent_fd)
        ROOT_FD=os.open(Path(BASE).name,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=parent_fd)
    finally:os.close(parent_fd)
    try:
        for folder in ("package","stage_control","delivery_inputs_once"):create_dir((folder,))
        create("stage_control/STAGE_INTENT.json",body({
            "schema":"hepta.same12.batch-source-stage-intent.v1","execution_id":KEY,
            "source_freeze_sha256":FREEZE_SHA,"source_zip":ZIP_ID,
            "source_count":68,"AST_count":42,"active_python_count":34,"root_absent_before":True,
            "stdin":digest(stdin_raw),"source_only":True,"target_imports":0,"target_calls":0,
            "work_seconds":80,"alarm_seconds":85,"provider_seconds":90,
            "science_budgets_unchanged":True,"no_automatic_retry":True}))
        create("stage_control/STAGE_REQUEST_INPUT.json",stdin_raw)
        create("stage_control/RUNTIME_BEFORE.json",body({"python":py_before,"timeout":timeout_before,"original":original_before}))
        folders=set()
        for name in files:
            parts=relative("package/"+name)
            for i in range(1,len(parts)):folders.add(parts[:i])
        for parts in sorted(folders,key=lambda p:(len(p),p)):create_dir(parts)
        for name in sorted(files):create("package/"+name,files[name])
        create("delivery_inputs_once/SOURCE_PACKAGE.zip",raw_zip)
        create("delivery_inputs_once/ORIGINAL_STAGE_A.zip",original)
        _,py_after=stable_file(PYTHON["path"],{k:PYTHON[k] for k in ("bytes","sha256")},require_single_link=False)
        _,timeout_after=stable_file(TIMEOUT["path"],{k:TIMEOUT[k] for k in ("bytes","sha256")},require_single_link=False)
        _,original_after=stable_file(ORIGINAL["path"],{k:ORIGINAL[k] for k in ("bytes","sha256")},maximum=1<<20)
        need(py_before==py_after and timeout_before==timeout_after and original_before==original_after,"INPUT_RUNTIME_STABLE")
        snapshot=inventory()
        result={"schema":"hepta.same12.batch-source-stage-result.v1","execution_id":KEY,
            "source_freeze_sha256":FREEZE_SHA,"source_zip":ZIP_ID,
            "source_members":68,"bound_members":67,"AST_parsed":parsed,
            "source_exact_readback":True,"copied_archive":ORIGINAL,
            "runtime_before_after_equal":True,"runtime_after":{"python":py_after,"timeout":timeout_after},
            "inventory_before_result":snapshot,"target_imports":0,"target_calls":0,"metadata_executed":False,
            "scientific_execution_admitted":False,"science_started":False,
            "private_inputs_not_precreated":True,"elapsed_before_result":time.monotonic()-STARTED,
            "external_terminal_still_required":True}
        create("stage_control/SOURCE_STAGE_RESULT.json",body(result))
        inventory();os.fsync(ROOT_FD);due()
        print(body({"source_stage_pass":True,"source_freeze_sha256":FREEZE_SHA,
            "result":WRITTEN["stage_control/SOURCE_STAGE_RESULT.json"],
            "files":len(WRITTEN),"bytes":sum(x["bytes"] for x in WRITTEN.values()),
            "elapsed_after_fsync":time.monotonic()-STARTED,"science_started":False}).decode(),end="",flush=True)
        signal.setitimer(signal.ITIMER_REAL,0)
        return 0
    except Exception as exc:
        try:
            create("stage_control/SOURCE_STAGE_FAILURE.json",body({
                "schema":"hepta.same12.batch-source-stage-failure.v1","execution_id":KEY,
                "error":type(exc).__name__,"message":str(exc)[:2048],"traceback":traceback.format_exc()[-8192:],
                "all_created_prefix_retained":True,"science_started":False,"no_automatic_retry":True}))
        except Exception:pass
        raise
    finally:
        os.close(ROOT_FD);ROOT_FD=None

if __name__=="__main__":
    raise SystemExit(main())
