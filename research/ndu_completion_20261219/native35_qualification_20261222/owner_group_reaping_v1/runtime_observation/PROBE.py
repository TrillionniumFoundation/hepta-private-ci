import sys, os, stat, hashlib, json, time, ctypes, _ctypes, signal, threading
from pathlib import Path
started=time.monotonic()
def need(value, code):
    if not value: raise RuntimeError(code)
def stamp(s):
    return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_gid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
need(sys.platform=="linux" and sys.executable=="/usr/bin/python3.14", "fixed_python_linux")
need(ctypes.sizeof(ctypes.c_ulong)==ctypes.sizeof(ctypes.c_void_p), "prctl_pointer_width")
with open("/proc/self/maps","rb") as stream:
    maps=stream.read(1048577)
need(len(maps)<=1048576, "maps_limit")
mapped=set()
for line in maps.decode("utf-8").splitlines():
    parts=line.split(None,5)
    if len(parts)==6 and parts[5].startswith("/"):
        path=parts[5]
        need(not path.endswith(" (deleted)"), "deleted_mapping")
        if ".so" in Path(path).name: mapped.add(str(Path(path).resolve(strict=True)))
need(any("libffi.so" in Path(p).name for p in mapped), "actual_libffi_mapping")
need(any(Path(p).name.startswith("libc.so") for p in mapped), "actual_libc_mapping")
modules={}
paths={str(Path(sys.executable).resolve(strict=True)),*mapped}
for module in (ctypes,_ctypes,sys.modules.get("ctypes._endian")):
    if module is None: continue
    origin=str(Path(module.__file__).resolve(strict=True))
    cached=getattr(module,"__cached__",None)
    modules[module.__name__]={"origin":origin,"cached":cached,"cached_exists":bool(cached and Path(cached).is_file())}
    paths.add(origin)
    if cached and Path(cached).is_file(): paths.add(str(Path(cached).resolve(strict=True)))
need(len(paths)<=32, "runtime_file_count")
rows=[]; total=0; calls=0
for path in sorted(paths):
    need(time.monotonic()-started<12, "probe_deadline")
    st=os.lstat(path)
    need(stat.S_ISREG(st.st_mode) and 0<=st.st_size<=32*1024**2, "runtime_regular_size")
    total+=st.st_size
    need(total<=64*1024**2, "runtime_aggregate")
    fd=os.open(path,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
    try:
        before=stamp(os.fstat(fd)); need(before==stamp(st), "runtime_open_epoch")
        h=hashlib.sha256(); count=0
        while True:
            calls+=1; need(calls<=2048 and time.monotonic()-started<12, "read_budget")
            data=os.read(fd,65536)
            if not data: break
            count+=len(data); need(count<=st.st_size, "runtime_growth"); h.update(data)
        need(count==st.st_size and stamp(os.fstat(fd))==before and stamp(os.lstat(path))==before, "runtime_complete_epoch")
        rows.append({"path":path,"bytes":count,"sha256":h.hexdigest(),"metadata":before})
    finally: os.close(fd)
libc=ctypes.CDLL(None,use_errno=True)
fn=libc.prctl; fn.restype=ctypes.c_int; fn.argtypes=[ctypes.c_int]+[ctypes.c_ulong]*4
flag=ctypes.c_int(-1); ctypes.set_errno(0)
rc=fn(37,ctypes.addressof(flag),0,0,0)
need(rc==0 and flag.value in (0,1), "actual_GET_CHILD_SUBREAPER")
result={"schema":"hepta.owner.ctypes-runtime-observation.v1","passed":True,"python":sys.version,
"executable":sys.executable,"platform":sys.platform,"pointer_bytes":ctypes.sizeof(ctypes.c_void_p),
"modules":modules,"mapped_shared_objects":sorted(mapped),"files":rows,"bytes":total,"read_calls":calls,
"prctl_GET_calls":1,"prctl_SET_calls":0,"prior_subreaper":flag.value,
"single_python_thread":threading.active_count()==1,"main_thread":threading.current_thread() is threading.main_thread(),
"SIGCHLD_default":signal.getsignal(signal.SIGCHLD)==signal.SIG_DFL,
"fork_calls":0,"candidate_imports":0,"filesystem_writes":0,"network_calls":0,
"observed_seconds":time.monotonic()-started}
out=(json.dumps(result,sort_keys=True,separators=(",",":"))+"\n").encode()
need(len(out)<=65536,"stdout_limit")
sys.stdout.buffer.write(out);sys.stdout.buffer.flush()
