"""Single ROOT-owned fresh metadata carrier and original bounded scientific entry."""
import time
BOOT_START=time.monotonic()
import hashlib,json,os,re,stat,subprocess,sys
from pathlib import Path
os.umask(0o077)
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-dynamic-policy-family-v1")
EXE="/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python"
def need(ok,why):
    if not ok: raise ValueError(why)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def parse(raw):
    def unique(pairs):
        out={}
        for k,v in pairs:
            need(k not in out,"duplicate metadata key");out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite")))
def read(path,size,digest):
    path=Path(path)
    need(path.is_absolute() and path.resolve()==path and 0<=size<=8388608,"canonical bounded complete pin")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and a.st_size==size,"complete ordinary pinned file")
        raw=f.read(size+1);b=os.fstat(f.fileno())
    stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(stamp(a)==stamp(b) and len(raw)==size and sha(raw)==digest,"stable complete identity")
    return raw
need(len(sys.argv)==4 and sys.argv[1].isdecimal() and re.fullmatch("[0-9a-f]{64}",sys.argv[2])
     and re.fullmatch("[0-9a-f]{32}",sys.argv[3]),"frozen bundle bytes/hash/nonce")
size,digest,nonce=int(sys.argv[1]),sys.argv[2],sys.argv[3]
need(0<size<=524288,"below documented H stdin ceiling")
raw=sys.stdin.buffer.read(size+1)
need(len(raw)==size and sha(raw)==digest,"one complete frozen metadata bundle")
bundle=parse(raw)
need(bundle["schema"]=="dynamic-policy-family-bundle.v1" and bundle["task_root"]==str(ROOT)
     and len(bundle["files"])==5,"exact five new metadata members")
expected=("INPUT.json","source/dynamic_policy_event_core.py","source/target_free_path_runtime.py",
          "source/solve_policy_events.py","source/run_dynamic_policy.py")
need(tuple(row["name"] for row in bundle["files"])==expected,"complete frozen member order")
bodies={}
for row in bundle["files"]:
    body=row["content"].encode("utf-8")
    need(len(body)==row["bytes"] and sha(body)==row["sha256"] and len(body)<=262144,"every complete member pin")
    bodies[row["name"]]=body
cfg=parse(bodies["INPUT.json"])
need(cfg["schema"]=="dynamic-policy-family-execution.v1" and cfg["phase"]=="warm"
     and cfg["task_root"]==str(ROOT) and cfg["output_root"]==str(ROOT/"actual_one")
     and cfg["python"]["path"]==EXE and cfg["cpu_affinity"]==[5]
     and cfg["budget"]["service_seconds"]==1270 and cfg["budget"]["memory_bytes"]==2147483648
     and cfg["budget"]["cpu_quota_percent"]==100 and cfg["budget"]["swap_bytes"]==0,
     "fixed original budget and concrete new task")
need(set(cfg["event_sources"])=={"dynamic_policy_event_core.py","target_free_path_runtime.py",
    "solve_policy_events.py","run_dynamic_policy.py"},"exact four new scientific modules")
for name,pin in cfg["event_sources"].items():
    body=bodies["source/"+name]
    need(pin["path"]==str(ROOT/"source"/name) and pin["bytes"]==len(body) and pin["sha256"]==sha(body),
         "frozen INPUT binds exact scientific sources")
    compile(body,str(ROOT/"source"/name),"exec")
old_root=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-terminal-common-theta-family-v1")
old_names=["neural_media_codecs.py","neural_media_model.py","neural_media_tree.py","recursive_ndu_adjoint.py","neural_ndu_bridge.py","shared_ndu_step.py","worker_helpers.py","actual_ndu_assessment.py","empirical_entropic_interval.py","primal32_adjoint64.py","joint_ndu_bundle.py","anchored_norm_matrix.py","collect_common_objectives.py","contract_common_objectives.py","certify_target_objectives.py","common_seed_admission.py","common_actual_family.py","common_selection.py","run_common_theta.py","solve_common_targets.py","terminal_gradient_admission.py"]
need(set(cfg["sources"])==set(old_names),"complete21 unchanged original library closure")
old_pins=[]
for name in old_names:
    pin=cfg["sources"][name]
    need(Path(pin["path"])==old_root/"source"/name,"fixed original read-only source location")
    body=read(pin["path"],pin["bytes"],pin["sha256"])
    compile(body,pin["path"],"exec");old_pins.append(pin)
wrapper=cfg["anchor"]["wrapper_source"]
need(wrapper["path"]=="/home/qian-qi/HeptaRuntimeTasks/ndu-head-bias-joint-v1/source/run_joint_bias.py",
     "actual N7 outer-wrapper source reference")
compile(read(wrapper["path"],wrapper["bytes"],wrapper["sha256"]),wrapper["path"],"exec")
need(sys.version_info[:3]==(3,12,3),"same Python syntax compiler")
parent=ROOT.parent
need(parent.resolve()==parent and parent.is_dir() and parent.stat().st_uid==os.geteuid()
     and not ROOT.exists() and not ROOT.is_symlink(),"new canonical owned task; never replay or overwrite")
capacity=os.statvfs(parent)
need(capacity.f_bavail*capacity.f_frsize>=3221225472 and capacity.f_favail>=2048,
     "task filesystem capacity before private output and TMP creation")
read(Path(EXE).resolve(strict=True),cfg["python"]["bytes"],cfg["python"]["sha256"])
need(cfg["lp_python"]["path"]=="/home/qian-qi/HeptaRuntimeTasks/ndu-signed-kappa-lp-deps-v1/venv/bin/python",
     "same existing private numerical interpreter, no install")
read(Path(cfg["lp_python"]["path"]).resolve(strict=True),cfg["lp_python"]["bytes"],cfg["lp_python"]["sha256"])
ROOT.mkdir(mode=0o700,exist_ok=False);(ROOT/"source").mkdir(mode=0o700,exist_ok=False)
for name,body in bodies.items():
    path=ROOT/name
    with path.open("xb") as f:
        f.write(body);f.flush();os.fsync(f.fileno())
    need(read(path,len(body),sha(body))==body,"new complete metadata readback")
tmp=ROOT/"tmp";tmp.mkdir(mode=0o700,exist_ok=False);info=tmp.lstat()
need(tmp.resolve()==tmp and stat.S_ISDIR(info.st_mode) and stat.S_IMODE(info.st_mode)==0o700
     and info.st_uid==os.geteuid(),"new private TMP owner/mode")
os.environ["TMPDIR"]=str(tmp)
import tempfile
tempfile.tempdir=None
need(Path(tempfile.gettempdir())==tmp,"private TMP before first child or model import")

entries=[line[3:] for line in Path("/proc/self/cgroup").read_text("ascii").splitlines() if line.startswith("0::")]
need(len(entries)==1 and ".." not in Path(entries[0]).parts,"one own cgroup")
group=Path("/sys/fs/cgroup")/entries[0].lstrip("/");unit=group.name
need(re.fullmatch("hepta-runtime-job-[0-9a-f]+-[0-9a-f]+-[0-9a-f]+[.]service",unit)
     and 5 in os.sched_getaffinity(0),"own new H unit and available CPU5")
before={k:(group/k).read_text("ascii").strip() for k in ("cpu.max","memory.max","memory.swap.max")}
need(before["cpu.max"]=="100000 100000" and before["memory.max"]=="2147483648"
     and os.getpriority(os.PRIO_PROCESS,0)==15,"request-applied single CPU/2GiB/nice15")
env=dict(os.environ);env["XDG_RUNTIME_DIR"]="/run/user/"+str(os.getuid())
changed=subprocess.run(["/usr/bin/systemctl","--user","set-property","--runtime",unit,"MemorySwapMax=0"],
    env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=5)
need(len(changed.stdout)<=4096 and len(changed.stderr)<=4096,"finite own-unit setter output")
if changed.returncode:
    print(json.dumps(dict(metadata_only_failure=True,returncode=changed.returncode,
        stdout=changed.stdout.decode("utf-8","replace"),stderr=changed.stderr.decode("utf-8","replace"),
        scientific_model_calls=0)),flush=True)
    raise SystemExit(1)
after={k:(group/k).read_text("ascii").strip() for k in before}
need(after=={"cpu.max":"100000 100000","memory.max":"2147483648","memory.swap.max":"0"}
     and after["cpu.max"]==before["cpu.max"] and after["memory.max"]==before["memory.max"],
     "only own new unit swap property changed")
os.sched_setaffinity(0,{5})
need(os.sched_getaffinity(0)=={5},"same CPU affinity")
for key in ("ATEN_CPU_CAPABILITY","DNNL_DEFAULT_FPMATH_MODE","MKL_CBWR","MKL_DEBUG_CPU_TYPE",
            "ONEDNN_DEFAULT_FPMATH_MODE","LD_LIBRARY_PATH","LD_PRELOAD","PYTHONPATH","PYTHONHOME"):
    os.environ.pop(key,None)
os.environ.update(TMPDIR=str(tmp),PATH=str(Path(EXE).parent)+":/usr/bin:/bin",
    PYTHONNOUSERSITE="1",PYTHONDONTWRITEBYTECODE="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",
    OPENBLAS_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1",VECLIB_MAXIMUM_THREADS="1")
record=dict(schema="dynamic-policy-family-bootstrap.v1",bundle_sha256=digest,bundle_bytes=size,
    input_sha256=sha(bodies["INPUT.json"]),new_contract_nonce=nonce,own_unit=unit,
    limits=after,cpu_affinity=[5],nice=15,new_files=5,syntax_only_compiles=26,
    bootstrap_start_monotonic=BOOT_START,original21_source_pins=old_pins,actual_N7_wrapper_source=wrapper,
    metadata_stage_model_calls=0,old_sources_copied_or_modified=False,
    private_tmp=str(tmp),tmp_mode="0700",tmp_owner=info.st_uid,
    capacity_before=dict(bytes_available=capacity.f_bavail*capacity.f_frsize,inodes_available=capacity.f_favail),
    global_tmp_modified=False,old_H_units_modified=False,systemctl_calls=1,
    scientific_parent_same_H_unit=True,numerical_child_limit=1,SLSQP_call_limit=4,
    source_pins=cfg["event_sources"],original_900CPU1200wall_includes_metadata_entry=True)
with (ROOT/"ROOT_BOOTSTRAP.json").open("xb") as f:
    data=(json.dumps(record,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")
    f.write(data);f.flush();os.fsync(f.fileno())
print(json.dumps(record,sort_keys=True),flush=True)
os.chdir(ROOT)
os.execv(EXE,[EXE,"-I","-B","-u",str(ROOT/"source"/"run_dynamic_policy.py"),
             "--input",str(ROOT/"INPUT.json"),"--input-sha256",sha(bodies["INPUT.json"])])
