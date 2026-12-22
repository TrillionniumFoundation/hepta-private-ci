#!/usr/bin/env python3
"""Bounded once-only process control; no numerical algorithm in this module."""
from pathlib import Path
import hashlib,json,math,os,resource,signal,stat,subprocess,selectors,sys,time,traceback
ROOT=Path("/home/qian-qi/hepta-p15-interval-sse-d01ae8c518bc-v1")
BUNDLE=ROOT/"candidate-v2"
INPUTS=ROOT/"input-bundle-v1"
INPUT_MANIFEST_SHA="6a218c38a1be149398d186f943992faa04e762c9cae02fd8af9e5c6c9d553eb5"
MANIFEST_SHA="2de518c3f92a27d264ab062c5e5829b875036f96a6f57f812f779a72125e04c1"
AS=512*1024*1024
SCIENCE_FILE=4*1024*1024
CPU_SECONDS=60
WALL_SECONDS=90
if not __debug__:raise RuntimeError("Python -O is outside the execution contract")

def json_read(path):
    return json.loads(path.read_bytes(),parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))

def json_new(path,value):
    data=(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    if len(data)>SCIENCE_FILE:raise RuntimeError("control output file cap")
    with path.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())

def cgroup_root():
    for line in Path("/proc/self/cgroup").read_text().splitlines():
        if line.startswith("0::"):
            return Path("/sys/fs/cgroup")/line.split("::",1)[1].lstrip("/")
    raise RuntimeError("unified managed cgroup is required")

def cgroup_value(root,name):
    path=root/name
    return path.read_text().strip() if path.is_file() else None

def cgroup_cpu(root):
    return int(dict(line.split() for line in (root/"cpu.stat").read_text().splitlines())["usage_usec"])/1e6

def file_pin(path,budget=None):
    path=Path(path)
    before=path.stat()
    if not stat.S_ISREG(before.st_mode):raise RuntimeError("nonregular input "+str(path))
    h=hashlib.sha256()
    with path.open("rb") as stream:
        opened=os.fstat(stream.fileno())
        if (opened.st_dev,opened.st_ino)!=(before.st_dev,before.st_ino):
            raise RuntimeError("input identity changed at open")
        for block in iter(lambda:stream.read(1048576),b""):
            h.update(block)
            if budget is not None:budget.check()
        after=os.fstat(stream.fileno())
    if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):
        raise RuntimeError("input changed while hashing")
    return dict(path=str(path),resolved=str(path.resolve()),bytes=before.st_size,
      sha256=h.hexdigest(),device=before.st_dev,inode=before.st_ino,mode=oct(stat.S_IMODE(before.st_mode)))

def require_pin(path,expected,budget=None,exact_inode=False):
    actual=file_pin(path,budget)
    for name in ("bytes","sha256"):
        if actual[name]!=expected[name]:raise RuntimeError("file pin mismatch "+str(path)+" "+name)
    if exact_inode:
        for name in ("resolved","device","inode","mode"):
            if name in expected and actual[name]!=expected[name]:
                raise RuntimeError("runtime physical identity "+str(path)+" "+name)
    return actual

def check_bundle(budget):
    raw=(BUNDLE/"PACKAGE_MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=MANIFEST_SHA:raise RuntimeError("source package manifest")
    manifest=json.loads(raw);seen=set()
    for row in manifest["files"]:
        rel=Path(row["path"])
        if rel.is_absolute() or ".." in rel.parts or str(rel)!=row["path"] or row["path"] in seen:
            raise RuntimeError("manifest path")
        seen.add(row["path"])
        path=BUNDLE/rel
        if not stat.S_ISREG(path.lstat().st_mode):raise RuntimeError("source type")
        actual=require_pin(path,row,budget)
        if actual["mode"]!=row["mode"]:raise RuntimeError("source host mode")
    actual_set={p.relative_to(BUNDLE).as_posix() for p in BUNDLE.rglob("*") if p.is_file()}
    if actual_set!=seen|{"PACKAGE_MANIFEST.json"}:raise RuntimeError("complete source set")
    return dict(manifest_sha256=MANIFEST_SHA,files=len(actual_set),bytes=sum(r["bytes"] for r in manifest["files"])+len(raw))


def check_inputs(budget):
    raw=(INPUTS/"INPUT_MANIFEST.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=INPUT_MANIFEST_SHA:raise RuntimeError("input closure manifest")
    value=json.loads(raw);seen=set()
    if len(value["files"])!=46:raise RuntimeError("input closure member count")
    for row in value["files"]:
        rel=Path(row["path"])
        if rel.is_absolute() or ".." in rel.parts or str(rel)!=row["path"] or row["path"] in seen:
            raise RuntimeError("input closure relative path")
        seen.add(row["path"]);path=INPUTS/rel
        if not stat.S_ISREG(path.lstat().st_mode):raise RuntimeError("input closure type")
        actual=require_pin(path,row,budget)
        if actual["mode"]!=row["mode"]:raise RuntimeError("input closure mode")
    actual_set={p.relative_to(INPUTS).as_posix() for p in INPUTS.rglob("*") if p.is_file()}
    if actual_set!=seen|{"INPUT_MANIFEST.json"}:raise RuntimeError("complete fixed input closure")
    return dict(manifest_sha256=INPUT_MANIFEST_SHA,files=len(actual_set),
        bytes=sum(r["bytes"] for r in value["files"])+len(raw))

def check_runtime(path,expected_sha,budget):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected_sha:raise RuntimeError("runtime manifest identity")
    value=json.loads(raw)
    for row in value["files"]:require_pin(Path(row["path"]),row,budget,exact_inode=True)
    return dict(manifest=str(path),sha256=expected_sha,files=len(value["files"]),bytes=sum(r["bytes"] for r in value["files"]))

def check_controls(expected_sha,budget):
    path=ROOT/"control-v1"/"CONTROL_MANIFEST.json"
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected_sha:raise RuntimeError("control source manifest")
    value=json.loads(raw)
    for row in value["files"]:
        rel=Path(row["path"])
        if rel.is_absolute() or ".." in rel.parts or str(rel)!=row["path"]:
            raise RuntimeError("control relative path")
        require_pin(path.parent/rel,row,budget)
    return dict(manifest_sha256=expected_sha,files=len(value["files"]))

def output_inventory(root,per_file,total):
    rows=[];size=0
    for p in sorted(root.rglob("*")):
        s=p.lstat()
        if stat.S_ISDIR(s.st_mode):continue
        if not stat.S_ISREG(s.st_mode):raise RuntimeError("output special file")
        if s.st_size>per_file:raise RuntimeError("output per-file cap")
        size+=s.st_size
        if size>total:raise RuntimeError("retained output total cap")
        rows.append(dict(path=p.relative_to(root).as_posix(),bytes=s.st_size))
    return rows,size

class Budget:
    def __init__(self,run,per_file,total):
        self.run=run;self.per_file=per_file;self.total=total
        self.started=time.monotonic();self.self_started=time.process_time()
        self.cg=cgroup_root();self.cg_initial=cgroup_cpu(self.cg);self.cg_started=0.0
        self.child_cpu=0.0;self.stages=[];self.child=None;self.signal=None
        quota=cgroup_value(self.cg,"cpu.max")
        memory=cgroup_value(self.cg,"memory.max")
        if quota is None or memory is None or memory=="max" or int(memory)>AS:
            raise RuntimeError("managed MemoryMax not bound")
        q,period=quota.split()
        if q=="max" or int(q)>int(period):raise RuntimeError("managed CPUQuota above one CPU")
        if 0 not in os.sched_getaffinity(0):raise RuntimeError("CPU0 unavailable")
        os.sched_setaffinity(0,{0})
        current=os.getpriority(os.PRIO_PROCESS,0)
        if current<19:os.nice(19-current)
        resource.setrlimit(resource.RLIMIT_AS,(AS,AS))
        resource.setrlimit(resource.RLIMIT_CPU,(CPU_SECONDS,CPU_SECONDS))
        self.initial_cgroup={n:cgroup_value(self.cg,n) for n in ("cpu.max","memory.max","memory.current","memory.peak","cpuset.cpus.effective")}
        for name in ("LD_PRELOAD","LD_LIBRARY_PATH","PYTHONPATH","PYTHONHOME","RUSTFLAGS","RUSTC_WRAPPER"):
            if name in os.environ:raise RuntimeError("unexpected environment name "+name)
        for sig in (signal.SIGTERM,signal.SIGINT):signal.signal(sig,self.on_signal)
    def on_signal(self,number,frame):
        self.signal=number
        if self.child is not None:
            try:os.killpg(self.child.pid,signal.SIGTERM)
            except ProcessLookupError:pass
        raise InterruptedError("managed signal "+str(number))
    def check(self):
        if time.monotonic()-self.started>WALL_SECONDS:raise TimeoutError("whole runner wall budget")
        if cgroup_cpu(self.cg)-self.cg_started>CPU_SECONDS:raise TimeoutError("whole cgroup CPU budget")
    def measures(self):
        usage=resource.getrusage(resource.RUSAGE_SELF)
        return dict(wall_seconds=time.monotonic()-self.started,
          runner_cpu_seconds=time.process_time()-self.self_started,
          completed_child_cpu_seconds=self.child_cpu,
          cgroup_cpu_seconds=cgroup_cpu(self.cg)-self.cg_started,
          cgroup_cpu_at_budget_initialization=self.cg_initial,
          cgroup_cpu_scope="cumulative actual managed unit CPU since creation; includes interpreter/control startup",
          runner_peak_rss_kib=usage.ru_maxrss,
          cgroup_memory_peak_bytes=cgroup_value(self.cg,"memory.peak"),
          memory_peak_scope="actual managed job cgroup since its creation; runner peak includes imports",
          cpu_affinity=sorted(os.sched_getaffinity(0)),nice=os.getpriority(os.PRIO_PROCESS,0))
    def run_stage(self,name,argv,env_extra=None):
        self.check()
        used=cgroup_cpu(self.cg)-self.cg_started
        child_cpu_limit=int(math.floor(CPU_SECONDS-used))
        if child_cpu_limit<1:raise TimeoutError("no remaining child CPU")
        began=time.monotonic()
        stdout=self.run/(name+".stdout")
        stderr=self.run/(name+".stderr")
        environment=os.environ.copy();environment["PYTHONDONTWRITEBYTECODE"]="1"
        if env_extra:environment.update(env_extra)
        def limits():
            os.sched_setaffinity(0,{0})
            resource.setrlimit(resource.RLIMIT_AS,(AS,AS))
            resource.setrlimit(resource.RLIMIT_CPU,(child_cpu_limit,child_cpu_limit))
            resource.setrlimit(resource.RLIMIT_FSIZE,(self.per_file,self.per_file))
        status=None;usage=None;failure=None;timed_out=False;logs_complete=False
        seen={"stdout":0,"stderr":0};stored={"stdout":0,"stderr":0}
        with stdout.open("xb") as out,stderr.open("xb") as err:
            child=subprocess.Popen(argv,cwd=ROOT,env=environment,stdin=subprocess.DEVNULL,
               stdout=subprocess.PIPE,stderr=subprocess.PIPE,preexec_fn=limits,
               start_new_session=True,close_fds=True)
            self.child=child
            selector=selectors.DefaultSelector()
            for label,pipe,destination in [("stdout",child.stdout,out),("stderr",child.stderr,err)]:
                os.set_blocking(pipe.fileno(),False)
                selector.register(pipe,selectors.EVENT_READ,(label,destination))
            try:
                while True:
                    if status is None:
                        pid,status_now,usage_now=os.wait4(child.pid,os.WNOHANG)
                        if pid:status=status_now;usage=usage_now
                    for key,_ in selector.select(0.02):
                        chunk=os.read(key.fileobj.fileno(),65536)
                        if not chunk:
                            selector.unregister(key.fileobj);key.fileobj.close();continue
                        label,destination=key.data
                        seen[label]+=len(chunk)
                        room=max(0,SCIENCE_FILE-stored[label])
                        if room:
                            kept=chunk[:room];destination.write(kept);stored[label]+=len(kept)
                        if len(chunk)>room:raise RuntimeError("4MiB "+label+" limit; retained prefix")
                    if status is not None and not selector.get_map():
                        logs_complete=True;break
                    self.check()
                    output_inventory(self.run,self.per_file,self.total)
            except BaseException as exc:
                failure=type(exc).__name__+": "+str(exc);timed_out=isinstance(exc,TimeoutError)
                try:os.killpg(child.pid,signal.SIGTERM)
                except ProcessLookupError:pass
                deadline=time.monotonic()+1.0
                while status is None and time.monotonic()<deadline:
                    pid,status_now,usage_now=os.wait4(child.pid,os.WNOHANG)
                    if pid:status=status_now;usage=usage_now;break
                    time.sleep(0.01)
                if status is None:
                    try:os.killpg(child.pid,signal.SIGKILL)
                    except ProcessLookupError:pass
                    _,status,usage=os.wait4(child.pid,0)
            finally:
                for key in list(selector.get_map().values()):
                    selector.unregister(key.fileobj);key.fileobj.close()
                selector.close();self.child=None
            child.returncode=os.waitstatus_to_exitcode(status)
            out.flush();err.flush();os.fsync(out.fileno());os.fsync(err.fileno())
        stage=dict(name=name,argv=argv,pid=child.pid,exit_code=child.returncode,
          wall_seconds=time.monotonic()-began,user_cpu_seconds=usage.ru_utime,
          system_cpu_seconds=usage.ru_stime,cpu_seconds=usage.ru_utime+usage.ru_stime,
          peak_rss_kib=usage.ru_maxrss,peak_rss_scope="wait4 rusage for this direct child and waited descendants; not claimed simultaneous aggregate peak",
          child_cpu_limit_seconds=child_cpu_limit,timed_out=timed_out,
          control_failure=failure,stdout=str(stdout),stderr=str(stderr),
          log_bytes_seen=seen,log_bytes_stored=stored,logs_complete=logs_complete)
        self.child_cpu+=stage["cpu_seconds"];self.stages.append(stage)
        json_new(self.run/(name+".PROCESS_RESULT.json"),stage)
        if failure is not None:raise RuntimeError("stage control failure: "+failure)
        if child.returncode:raise RuntimeError("stage exit "+str(child.returncode))
        self.check()
        return stage

def seal_inventory(run,per_file,total):
    rows,size=output_inventory(run,per_file,total)
    for row in rows:
        row["sha256"]=file_pin(run/row["path"])["sha256"]
    return dict(files=rows,retained_bytes=size,
      scope="all actual files before final control receipt, including partial native/checker faces")

def finish(run,budget,result,per_file,total):
    try:
        result["complete_output_before_final_control"]=seal_inventory(run,per_file,total)
    except BaseException as exc:
        result["status"]="FAILED"
        result["output_inventory_error"]=type(exc).__name__+": "+str(exc)
    if budget is not None:
        try:budget.check()
        except BaseException as exc:
            result["status"]="FAILED"
            result["final_resource_budget_error"]=type(exc).__name__+": "+str(exc)
        result["stages"]=budget.stages
        result["actual_resources_before_final_control"]=budget.measures()
        result["initial_managed_cgroup"]=budget.initial_cgroup
        result["received_signal"]=budget.signal
    result["cost_scope"]="runner precheck, actual children, full output enumeration and postcheck; final JSON write follows this timestamp and remains in outer managed job"
    json_new(run/"RESULT.json",result)
    return 0 if result["status"]=="SUCCEEDED" else 1

