#!/usr/bin/env python3
"""One compile-only event; never invokes the produced executable."""
import os,pathlib,json,hashlib,subprocess,resource,signal,time,re,sys,selectors
ROOT=pathlib.Path("/home/qian-qi/hepta-native226-matched-bp-d01ae8c518bc-v2")
CANDIDATE=ROOT/"candidate-v2"
BUILD=ROOT/"build-v3-codegen1"
MEMORY=536870912
MANIFEST_SHA="8681bb5a464107b9f7157d24964dd8690a9cc75bab1aa8470b37213a2cd7c652"
LOG_MAX=4194304
TOTAL_MAX=33554432
def digest(path):return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
def save(name,value):
    data=(json.dumps(value,indent=2)+"\n").encode()
    if len(data)>LOG_MAX:raise RuntimeError("control JSON limit")
    with (BUILD/name).open("xb") as f:f.write(data)
def verify_source():
    p=CANDIDATE/"SOURCE_MANIFEST.json"
    if digest(p)!=MANIFEST_SHA:raise RuntimeError("frozen manifest changed")
    rows=json.loads(p.read_text())["files"]
    for r in rows:
        f=CANDIDATE/r["path"]
        if f.is_symlink() or not f.is_file() or f.stat().st_size!=r["bytes"] or digest(f)!=r["sha256"]:
            raise RuntimeError("source bytes changed: "+r["path"])
    return len(rows)
def output_size():
    return sum(p.stat().st_size for p in BUILD.rglob("*") if p.is_file())
def runtime_files(exe):
    p=subprocess.run(["/usr/bin/ldd",str(exe)],capture_output=True,timeout=10)
    paths={str(pathlib.Path(exe).resolve())}
    for line in p.stdout.decode(errors="replace").splitlines():
        for name in re.findall(r"(/[^\s()]+)",line):
            q=pathlib.Path(name)
            if q.is_file():paths.add(str(q.resolve()))
    return {"ldd_exit":p.returncode,"ldd_stdout":p.stdout.decode(errors="replace"),
            "ldd_stderr":p.stderr.decode(errors="replace"),
            "files":[{"path":q,"bytes":pathlib.Path(q).stat().st_size,"sha256":digest(q)} for q in sorted(paths)]}
def main():
    if BUILD.exists():raise RuntimeError("create-only build exists")
    if any("retir" in p.name.lower() for p in ROOT.glob("*")):
        raise RuntimeError("new task root has retirement marker")
    BUILD.mkdir();(BUILD/"tmp").mkdir()
    count=verify_source()
    bad=[k for k in ("RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS","LD_PRELOAD","LD_LIBRARY_PATH","RUSTC_WRAPPER","RUSTC_WORKSPACE_WRAPPER") if os.environ.get(k)]
    if bad:raise RuntimeError("implicit override keys: "+",".join(bad))
    cpu=min(os.sched_getaffinity(0));mem={}
    for line in pathlib.Path("/proc/meminfo").read_text().splitlines():
        a=line.split()
        if a[0].rstrip(":") in ("MemTotal","MemAvailable"):mem[a[0].rstrip(":")]=int(a[1])*1024
    stat=os.statvfs(ROOT);free=stat.f_bavail*stat.f_frsize
    if mem["MemAvailable"]<2*MEMORY or free<128*1024*1024:raise RuntimeError("resource readiness insufficient")
    found=subprocess.run(["/home/qian-qi/.cargo/bin/rustup","which","--toolchain","1.95.0","rustc"],check=True,capture_output=True,text=True,timeout=10)
    compiler=pathlib.Path(found.stdout.strip()).resolve()
    version=subprocess.run([str(compiler),"-Vv"],check=True,capture_output=True,text=True,timeout=10).stdout
    if "release: 1.95.0\n" not in version or "59807616e1fa2540724bfbac14d7976d7e4a3860" not in version:
        raise RuntimeError("compiler identity differs")
    binary=BUILD/"bp226"
    argv=[str(compiler),"--edition=2021","-C","opt-level=3","-C","codegen-units=1","bp226.rs","-o",str(binary)]
    save("START.json",{"phase":"compile_only","source_manifest_sha256":MANIFEST_SHA,
        "source_files":count,"argv":argv,"cwd":str(CANDIDATE/"source"),
        "rustc_version":version,"rustc_sha256":digest(compiler),"cpu_affinity":[cpu],
        "nice":os.getpriority(os.PRIO_PROCESS,0),"memory":mem,"disk_free":free,
        "limits":{"cpu_seconds_soft_hard":[60,60],"address_space_bytes":MEMORY,
          "wall_seconds":90,"compile_file_size_bytes":8388608,"log_file_bytes":LOG_MAX,
          "new_output_bytes":TOTAL_MAX,"total_output_enforcement":"monitored and final gate, not filesystem reservation"},
        "model_calls":0,"cargo_calls":0})
    def limits():
        os.sched_setaffinity(0,{cpu})
        resource.setrlimit(resource.RLIMIT_AS,(MEMORY,MEMORY))
        resource.setrlimit(resource.RLIMIT_CPU,(60,60))
        resource.setrlimit(resource.RLIMIT_FSIZE,(8388608,8388608))
        resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
    env=os.environ.copy();env["TMPDIR"]=str(BUILD/"tmp")
    before=resource.getrusage(resource.RUSAGE_CHILDREN);t=time.monotonic()
    proc=subprocess.Popen(argv,cwd=CANDIDATE/"source",env=env,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,start_new_session=True,preexec_fn=limits)
    selector=selectors.DefaultSelector()
    streams={};seen={"stdout":0,"stderr":0};stored={"stdout":0,"stderr":0}
    for name,pipe in (("stdout",proc.stdout),("stderr",proc.stderr)):
        streams[name]=(BUILD/("rustc."+name)).open("xb")
        selector.register(pipe,selectors.EVENT_READ,name)
    reason=None;killed=False
    while selector.get_map() or proc.poll() is None:
        if time.monotonic()-t>90 and reason is None:reason="wall_timeout"
        if output_size()>TOTAL_MAX and reason is None:reason="total_output_limit"
        if reason is not None and not killed and proc.poll() is None:
            os.killpg(proc.pid,signal.SIGKILL);killed=True
        for key,_ in selector.select(timeout=0.1):
            block=os.read(key.fileobj.fileno(),65536)
            if not block:selector.unregister(key.fileobj);key.fileobj.close();continue
            name=key.data;seen[name]+=len(block)
            keep=block[:max(0,LOG_MAX-stored[name])]
            streams[name].write(keep);streams[name].flush();stored[name]+=len(keep)
            if len(keep)!=len(block) and reason is None:reason="log_output_limit"
    code=proc.wait();elapsed=time.monotonic()-t
    for f in streams.values():f.close()
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    result={"status":"COMPILE_PASS" if code==0 and reason is None and binary.is_file() else "COMPILE_FAIL",
        "compiler_exit":code,"stop_reason":reason,"wall_seconds":elapsed,
        "cpu_user_seconds":after.ru_utime-before.ru_utime,
        "cpu_system_seconds":after.ru_stime-before.ru_stime,
        "children_peak_rss_kib_including_metadata":after.ru_maxrss,
        "source_files_after":verify_source(),"source_manifest_sha256":MANIFEST_SHA,
        "stream_seen_bytes":seen,"stream_stored_bytes":stored,
        "model_calls":0,"forward_calls":0,"training_calls":0}
    if result["status"]=="COMPILE_PASS":
        result["binary"]={"path":str(binary),"bytes":binary.stat().st_size,"sha256":digest(binary),
                          "device":binary.stat().st_dev,"inode":binary.stat().st_ino}
        save("RUNTIME_PIN.json",{"schema":"native226.compiled-elf-runtime.v1","binary":result["binary"],
          "compiler":{"path":str(compiler),"sha256":digest(compiler),"version":version},
          "native_elf_dependencies":runtime_files(binary),"source_manifest_sha256":MANIFEST_SHA})
    for name in ("rustc.stdout","rustc.stderr"):
        p=BUILD/name;result[name]={"bytes":p.stat().st_size,"sha256":digest(p)}
    result["output_bytes_before_result"]=output_size()
    if result["output_bytes_before_result"]+4096>TOTAL_MAX:
        result["status"]="COMPILE_FAIL";result["stop_reason"]="final_output_limit"
    save("RESULT.json",result);print(json.dumps(result))
    return 0 if result["status"]=="COMPILE_PASS" else 1
try:sys.exit(main())
except Exception as e:
    if BUILD.is_dir() and not (BUILD/"LAUNCHER_ERROR.json").exists():
        save("LAUNCHER_ERROR.json",{"status":"LAUNCHER_ERROR","error":str(e),"model_calls":0})
    raise
