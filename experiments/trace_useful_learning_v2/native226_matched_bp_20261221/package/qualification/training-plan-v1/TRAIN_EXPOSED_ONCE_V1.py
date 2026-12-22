#!/usr/bin/env python3
"""Exactly one frozen exposed-training T event after the exact successful Q."""
import os,pathlib,json,hashlib,subprocess,resource,signal,time,sys,selectors,platform
ROOT=pathlib.Path("/home/qian-qi/hepta-native226-matched-bp-d01ae8c518bc-v2")
CANDIDATE=ROOT/"candidate-v2"
BUILD=ROOT/"build-v3-codegen1"
RUN=ROOT/"training-t-v1"
Q_DIR=ROOT/"qualification-q-v1"
Q_RESULT_SHA="09be1922b28300f21c53e9755444eb06232b54618089ebf9cf9278ab3922b1a4"
Q_NATIVE_SHA="ed36f903f5cbfb815f84e812712c25e1f61e2e5b0d902766111f7acecc1179e6"
Q_LAUNCHER_SHA="52fc64e15299051c90cc4af386c4db5dd3f396c248fd8282ad2ce6136abaf3f0"
BINARY=BUILD/"bp226"
MANIFEST_SHA="8681bb5a464107b9f7157d24964dd8690a9cc75bab1aa8470b37213a2cd7c652"
COMPILE_RESULT_SHA="f67ee269398ca3303653fd4519e3457324c0989c6369825104c76506fdb4e502"
RUNTIME_SHA="09c10cfe07a577cf3618c0be2fcf91dc162c3e39d00998952371c4eacf8333ce"
BINARY_SHA="2f3624aa4845712bc73cbdd05efbcfda48c83030a7ef2cea588d766dfac81242"
BINARY_BYTES=4533264
BINARY_DEVICE=66306
BINARY_INODE=36734972
MEMORY=536870912
FILE_MAX=4194304
TOTAL_MAX=33554432
EXPECTED={"forward_completed":800,"original166_forwards":0,"vjp_completed":768,"reverse_steps":61440}
Q_EXPECTED={"forward_completed":763,"original166_forwards":1,"vjp_completed":3,"reverse_steps":240}
ACTIVE_PROC=None
run_created_here=False
native_started=False
def digest(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
def exact(path,sha,size=None):
    p=pathlib.Path(path)
    if p.is_symlink() or not p.is_file():raise RuntimeError("not a regular pinned file: "+str(p))
    if size is not None and p.stat().st_size!=size:raise RuntimeError("file size differs: "+str(p))
    if digest(p)!=sha:raise RuntimeError("file SHA differs: "+str(p))
def save(name,obj):
    b=(json.dumps(obj,indent=2,ensure_ascii=False)+"\n").encode()
    if len(b)>FILE_MAX:raise RuntimeError("control JSON size")
    with (RUN/name).open("xb") as f:f.write(b);f.flush();os.fsync(f.fileno())
def verify():
    exact(CANDIDATE/"SOURCE_MANIFEST.json",MANIFEST_SHA)
    rows=json.loads((CANDIDATE/"SOURCE_MANIFEST.json").read_text())["files"]
    if len(rows)!=12:raise RuntimeError("source inventory count")
    seen=set()
    for r in rows:
        name=pathlib.PurePosixPath(r["path"])
        if name.is_absolute() or ".." in name.parts or str(name) in seen:raise RuntimeError("source path")
        seen.add(str(name));exact(CANDIDATE/name,r["sha256"],r["bytes"])
    exact(BUILD/"RESULT.json",COMPILE_RESULT_SHA)
    compile_result=json.loads((BUILD/"RESULT.json").read_text())
    if compile_result["status"]!="COMPILE_PASS" or compile_result["compiler_exit"]!=0:
        raise RuntimeError("compile was not successful")
    exact(BUILD/"RUNTIME_PIN.json",RUNTIME_SHA)
    runtime=json.loads((BUILD/"RUNTIME_PIN.json").read_text())
    if runtime["source_manifest_sha256"]!=MANIFEST_SHA or runtime["native_elf_dependencies"]["ldd_exit"]!=0:
        raise RuntimeError("runtime/source mismatch")
    exact(BINARY,BINARY_SHA,BINARY_BYTES)
    st=BINARY.stat()
    if (st.st_dev,st.st_ino)!=(BINARY_DEVICE,BINARY_INODE):
        raise RuntimeError("ELF changed physical identity")
    if runtime["binary"]!=compile_result["binary"] or runtime["binary"]["sha256"]!=BINARY_SHA:
        raise RuntimeError("ELF receipts disagree")
    for r in runtime["native_elf_dependencies"]["files"]:
        exact(r["path"],r["sha256"],r["bytes"])
    return {"source_files":len(rows),"source_manifest_sha256":MANIFEST_SHA,
            "compile_result_sha256":COMPILE_RESULT_SHA,"runtime_pin_sha256":RUNTIME_SHA,
            "binary":runtime["binary"],"native_elf_dependency_files":runtime["native_elf_dependencies"]["files"]}
def verify_qualification(identity):
    exact(Q_DIR/"RESULT.json",Q_RESULT_SHA)
    exact(Q_DIR/"science/RESULT.json",Q_NATIVE_SHA)
    exact(ROOT/"qualification-plan-v2/QUALIFY_ONCE_V2.py",Q_LAUNCHER_SHA)
    managed=json.loads((Q_DIR/"RESULT.json").read_text())
    native=json.loads((Q_DIR/"science/RESULT.json").read_text())
    if (managed["status"]!="PASS" or managed["native_exit"]!=0
        or managed["stop_reason"] is not None or managed["post_identity_error"] is not None
        or managed["native_result_error"] is not None or managed["native_result"]!=native
        or managed["source_identity_after"]!=identity):
        raise RuntimeError("exact successful Q identity/result required")
    if (native.get("mode")!="qualify" or native.get("status")!="PASS"
        or native.get("failed_checks")!=0 or native.get("error") is not None
        or not all(native.get(k)==v for k,v in Q_EXPECTED.items())):
        raise RuntimeError("Q coverage or numerical status differs")
    names=set()
    for row in managed["output_files_before_managed_result"]:
        name=pathlib.PurePosixPath(row["path"])
        if name.is_absolute() or ".." in name.parts or str(name) in names:
            raise RuntimeError("Q evidence path inventory")
        names.add(str(name));exact(Q_DIR/name,row["sha256"],row["bytes"])
    return {"q_managed_result_sha256":Q_RESULT_SHA,"q_native_result_sha256":Q_NATIVE_SHA,
            "q_launcher_sha256":Q_LAUNCHER_SHA,"q_actual_counts":{k:native[k] for k in Q_EXPECTED},
            "q_checked_files":len(names)}
def output_files():
    records=[]
    for p in sorted(RUN.rglob("*")):
        if p.is_symlink():raise RuntimeError("unexpected output symlink")
        if p.is_file():records.append((p,p.stat().st_size))
    return records
def kill_owned(proc):
    if proc.poll() is None:os.killpg(proc.pid,signal.SIGKILL)
def main():
    global ACTIVE_PROC,run_created_here,native_started
    if RUN.exists():raise RuntimeError("create-only training directory already exists")
    for base in (ROOT,BUILD):
        if any("retir" in p.name.lower() for p in base.iterdir()):
            raise RuntimeError("retirement marker in task or build")
    identity=verify()
    qualification=verify_qualification(identity)
    bad=[k for k in ("RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS","LD_PRELOAD","LD_LIBRARY_PATH","RUSTC_WRAPPER","RUSTC_WORKSPACE_WRAPPER") if os.environ.get(k)]
    if bad:raise RuntimeError("implicit override keys: "+",".join(bad))
    cpu=min(os.sched_getaffinity(0))
    mem={}
    for line in pathlib.Path("/proc/meminfo").read_text().splitlines():
        a=line.split()
        if a[0].rstrip(":") in ("MemTotal","MemAvailable"):mem[a[0].rstrip(":")]=int(a[1])*1024
    stat=os.statvfs(ROOT);free=stat.f_bavail*stat.f_frsize
    if mem["MemAvailable"]<2*MEMORY or free<128*1024*1024:raise RuntimeError("resource readiness insufficient")
    RUN.mkdir()
    run_created_here=True
    argv=[str(BINARY),"train-exposed",str(CANDIDATE/"source/inputs"),str(RUN/"science")]
    save("START.json",{"schema":"native226.bp92.managed-t.v1","status":"STARTED","mode":"train-exposed",
        "identity":identity,"qualification_binding":qualification,"argv":argv,"cwd":str(CANDIDATE/"source"),
        "cpu_affinity":[cpu],"nice":os.getpriority(os.PRIO_PROCESS,0),
        "memory_observation":mem,"disk_free":free,
        "platform":platform.platform(),"python":sys.version,
        "limits":{"cpu_seconds_soft_hard":[120,120],"address_space_bytes":MEMORY,
                  "wall_seconds":180,"single_output_file_bytes":FILE_MAX,"new_output_bytes":TOTAL_MAX,
                  "total_output_enforcement":"monitored and final gate, not filesystem reservation"},
        "expected_success_counts":EXPECTED,"training_requested":True,"automatic_retry":False})
    def limits():
        os.sched_setaffinity(0,{cpu})
        resource.setrlimit(resource.RLIMIT_CORE,(0,0))
        resource.setrlimit(resource.RLIMIT_AS,(MEMORY,MEMORY))
        resource.setrlimit(resource.RLIMIT_CPU,(120,120))
        resource.setrlimit(resource.RLIMIT_FSIZE,(FILE_MAX,FILE_MAX))
        resource.setrlimit(resource.RLIMIT_NOFILE,(128,128))
    before=resource.getrusage(resource.RUSAGE_CHILDREN);started=time.monotonic()
    proc=subprocess.Popen(argv,cwd=CANDIDATE/"source",stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                          start_new_session=True,preexec_fn=limits)
    ACTIVE_PROC=proc;native_started=True
    selector=selectors.DefaultSelector();streams={}
    seen={"stdout":0,"stderr":0};stored={"stdout":0,"stderr":0}
    for name,pipe in (("stdout",proc.stdout),("stderr",proc.stderr)):
        streams[name]=(RUN/("native."+name)).open("xb")
        selector.register(pipe,selectors.EVENT_READ,name)
    reason=None;killed=False
    while selector.get_map() or proc.poll() is None:
        if time.monotonic()-started>180 and reason is None:reason="wall_timeout"
        files=output_files()
        if sum(n for _,n in files)>TOTAL_MAX and reason is None:reason="total_output_limit"
        if any(n>FILE_MAX for _,n in files) and reason is None:reason="single_file_limit"
        if reason is not None and not killed and proc.poll() is None:
            kill_owned(proc);killed=True
        for key,_ in selector.select(timeout=0.02):
            block=os.read(key.fileobj.fileno(),65536)
            if not block:selector.unregister(key.fileobj);key.fileobj.close();continue
            name=key.data;seen[name]+=len(block);keep=block[:max(0,FILE_MAX-stored[name])]
            streams[name].write(keep);streams[name].flush();stored[name]+=len(keep)
            if len(keep)!=len(block) and reason is None:reason="log_output_limit"
    code=proc.wait();ACTIVE_PROC=None;wall=time.monotonic()-started
    for f in streams.values():f.close()
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    post_error=None
    try:
        after_identity=verify()
        if verify_qualification(after_identity)!=qualification:raise RuntimeError("Q binding changed")
    except Exception as e:post_error=str(e);after_identity=None
    science_path=RUN/"science/RESULT.json";science=None;science_error=None
    if science_path.is_file():
        try:science=json.loads(science_path.read_text())
        except Exception as e:science_error=str(e)
    else:science_error="native result absent; actual prefix files retained"
    valid=(isinstance(science,dict) and science.get("schema")=="hepta.native226.bp92.result.v1"
           and science.get("mode")=="train-exposed" and science.get("status")=="COMPLETE"
           and science.get("error") is None and science.get("failed_checks")==0
           and all(science.get(k)==v for k,v in EXPECTED.items()))
    rows=[]
    for p,n in output_files():
        rows.append({"path":str(p.relative_to(RUN)),"bytes":n,"sha256":digest(p)})
    total=sum(r["bytes"] for r in rows)
    if total+16384>TOTAL_MAX and reason is None:reason="final_output_limit"
    if any(r["bytes"]>FILE_MAX for r in rows) and reason is None:reason="final_file_limit"
    result={"schema":"native226.bp92.managed-t-result.v1",
        "status":"COMPLETE" if code==0 and reason is None and post_error is None and valid else "FAIL",
        "native_exit":code,"stop_reason":reason,"post_identity_error":post_error,
        "native_result_error":science_error,"native_result":science,
        "wall_seconds_child":wall,"cpu_user_seconds_child":after.ru_utime-before.ru_utime,
        "cpu_system_seconds_child":after.ru_stime-before.ru_stime,
        "children_peak_rss_kib":after.ru_maxrss,"children_peak_rss_kib_before_native":before.ru_maxrss,
        "stream_seen_bytes":seen,"stream_stored_bytes":stored,
        "source_identity_after":after_identity,"qualification_binding":qualification,"output_files_before_managed_result":rows,
        "output_bytes_before_managed_result":total,"training_invocations_started":int(native_started),
        "fresh_confirmation":False,"improvement_claim":False,"automatic_retry":False}
    save("RESULT.json",result);print(json.dumps(result))
    return 0 if result["status"]=="COMPLETE" else 1
if __name__=="__main__":
    try:sys.exit(main())
    except Exception as e:
        if ACTIVE_PROC is not None:
            kill_owned(ACTIVE_PROC)
            ACTIVE_PROC.wait()
        if run_created_here and RUN.is_dir() and not (RUN/"LAUNCHER_ERROR.json").exists():
            save("LAUNCHER_ERROR.json",{"status":"LAUNCHER_ERROR","error":str(e),
                 "training_invocations_started":int(native_started),"actual_native_counts":"read preserved science/RESULT.json or EVENTS prefix; not filled from plan"})
        raise
