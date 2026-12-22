"""One isolated fixed four-target SLSQP proposal child; no Torch/model imports."""
import argparse,hashlib,json,math,os,resource,signal,stat,struct,sys,time,traceback,types
from pathlib import Path
from fractions import Fraction as F
START=time.monotonic()
ROOT=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-dynamic-policy-family-v1")
OUTPUT=None
FILES=[]
READS={}
READ_BYTES=0
READ_CALLS=0
PROGRESS={"solver_calls_entered":0,"solver_calls_returned":0,"targets_completed":0,"label":None}
GROUP=None
CFG=None
PUBLISHING=False
class ChildBudgetStop(RuntimeError):
    pass
def need(ok,why):
    if not ok: raise ValueError(why)

def sha(raw): return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return (json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)+"\n").encode("ascii")

def parse(raw):
    def unique(items):
        out={}
        for k,v in items:
            need(k not in out,"duplicate JSON key");out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=unique,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("nonfinite JSON")))

def pair(x): return [str(x.numerator),str(x.denominator)]

def fraction(x): return F(int(x[0]),int(x[1]))

def regular(path,cap):
    path=Path(path)
    need(path.is_absolute() and path.resolve()==path and ".." not in path.parts,"canonical ordinary file")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap,"bounded complete regular file")
        raw=f.read(cap+1);b=os.fstat(f.fileno())
    stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(stamp(a)==stamp(b) and len(raw)==a.st_size,"stable full bytes")
    return raw

def pin_read(pin,cap=8388608):
    raw=regular(pin["path"],cap)
    need(len(raw)==pin["bytes"] and sha(raw)==pin["sha256"],"full frozen input pin")
    return raw

def library(name,raw,path):
    need(name not in sys.modules,"fresh imported library "+name)
    m=types.ModuleType(name);m.__file__=str(path);sys.modules[name]=m
    exec(compile(raw,m.__file__,"exec"),m.__dict__)
    return m


def cpu():
    return int(dict(line.split() for line in (GROUP/"cpu.stat").read_text("ascii").splitlines())["usage_usec"])/1000000

def check():
    local_cpu=time.process_time()
    limits=(320,460,930,1260) if PUBLISHING else (300,420,900,1200)
    if local_cpu>limits[0] or time.monotonic()-START>limits[1] or cpu()>limits[2] or time.monotonic()-CFG["parent_start_monotonic"]>limits[3]:
        raise ChildBudgetStop("same total warm budget and fixed isolated proposal budget")

def read(pin):
    global READ_BYTES,READ_CALLS
    check()
    raw=pin_read(pin)
    READ_BYTES+=len(raw);READ_CALLS+=1
    need(READ_BYTES<=256<<20,"finite child explicit input bytes")
    path=str(Path(pin["path"]))
    row=dict(path=path,bytes=len(raw),sha256=sha(raw))
    need(READS.setdefault(path,row)==row,"whole unchanged child input")
    return raw

def write(name,value):
    check()
    need(name and "/" not in name and name not in (".",".."),"private child leaf filename")
    raw=canonical(value)
    need(len(raw)<=2<<20 and sum(p["bytes"] for p in FILES)+len(raw)<=16<<20,"finite complete child artifacts")
    path=OUTPUT/name
    with path.open("xb") as stream:
        stream.write(raw);stream.flush();os.fsync(stream.fileno())
    need(regular(path,len(raw))==raw,"whole child artifact readback")
    pin=dict(name=name,bytes=len(raw),sha256=sha(raw));FILES.append(pin);return pin

def cell_record(target):
    return dict(label=target["label"],root_event=list(target["root_event"]),child_event=list(target["child_event"]),
        shared_theta_realization_not_yet_claimed=True,
        cells=[dict(counts=list(c["counts"]),probabilities=[pair(p) for p in c["probabilities"]],
           inequalities=[dict(coefficients=[pair(v) for v in a],lower=pair(b)) for a,b in c["inequalities"]],
           probability_distance_squared=pair(c["distance_squared"]),segment_parameter=pair(c["segment_parameter"]),
           floor=list(c["floor"]),award=list(c["award"]),award_mask=c["award_mask"]) for c in target["cells"]])

def solve(core,trees,seed_raw,origin_raw,layout):
    global READ_BYTES,READ_CALLS
    import numpy as np
    import scipy
    from scipy.optimize import minimize
    need(sys.version_info[:3]==(3,12,3) and sys.byteorder=="little" and
         np.__version__=="1.26.4" and scipy.__version__=="1.17.0" and "torch" not in sys.modules,
         "same already installed private numerical environment; no model imports")
    observed=[]
    modules={minimize.__module__}|{name for name in sys.modules if name.startswith("scipy.optimize") and "slsqp" in name}
    need(len(modules)>=2,"actual loaded SLSQP implementation and minimize dispatcher")
    for name in sorted(modules):
        path=Path(sys.modules[name].__file__).resolve(strict=True)
        need(path.is_file() and str(path).startswith(str(Path(scipy.__file__).resolve().parent)+"/"),
             "actual SciPy installation module file")
        raw=regular(path,8<<20)
        READ_BYTES+=len(raw);READ_CALLS+=1
        need(READ_BYTES<=256<<20,"finite observed implementation read bytes")
        pin=dict(path=str(path),bytes=len(raw),sha256=sha(raw))
        READS[str(path)]=pin;observed.append(dict(module=name,**pin))
    write("NUMERICAL_ENVIRONMENT.json",dict(numpy=np.__version__,scipy=scipy.__version__,
        observed_used_solver_files=observed,binary_hashes_recorded_before_and_after=True,
        full_solver_binary_preregistered_hash_claimed=False,installations_performed=0,
        solver_is_proposal_not_feasibility_or_optimality_certificate=True))
    radius,squared=core.admit_origin_budget(seed_raw,origin_raw,layout,check)
    nodes=core.frozen_nodes(trees)
    start=core.policy_values(seed_raw,layout)
    original=core.policy_values(origin_raw,dict(layout,sha256=core.ORIGIN))
    need(pair(radius)==CFG["remaining_policy_ball_squared"],"same exact parent original-radius budget")
    records=[]
    def one_minimize(*args,**kwargs):
        check();PROGRESS["solver_calls_entered"]+=1
        need(PROGRESS["solver_calls_entered"]<=4,"four unique actual numerical solver entries")
        value=minimize(*args,**kwargs)
        PROGRESS["solver_calls_returned"]+=1
        return value
    for label,_,_ in core.FROZEN_TARGETS:
        check();PROGRESS["label"]=label
        before=dict(cpu=cpu(),process_cpu=time.process_time(),wall=time.monotonic()-START)
        row=dict(label=label,status="not_completed",solver_report=None,actual_native_F32_accepted=False)
        try:
            target=core.build_frozen_target(nodes,label)
            row["target_plan"]=write(label+"_TARGET.json",cell_record(target))
            row["target_counts"]=[list(c["counts"]) for c in target["cells"]]
            report=core.solve_target_chart(start,original,radius,nodes,target,np,one_minimize,check)
            row["solver_report"]=report
            row["status"]="numerical_proposal" if report["success"] else "numerical_rejection"
        except ChildBudgetStop:
            raise
        except Exception as error:
            row["status"]="numerical_exception"
            row["error"]=dict(type=type(error).__name__,message=str(error),traceback=traceback.format_exc()[-12000:])
        row["before"]=before
        row["after"]=dict(cpu=cpu(),process_cpu=time.process_time(),wall=time.monotonic()-START)
        pin=write(label+"_RESULT.json",row);records.append(dict(label=label,result=pin,status=row["status"]))
        PROGRESS["targets_completed"]+=1
    need(PROGRESS["targets_completed"]==4 and "torch" not in sys.modules,"all fixed targets retained")
    return records

def main():
    global OUTPUT,GROUP,CFG,PUBLISHING,READ_BYTES,READ_CALLS
    parser=argparse.ArgumentParser();parser.add_argument("--input",required=True);parser.add_argument("--input-sha256",required=True)
    args=parser.parse_args();error=None;result=None;code=1
    def alarm(_signal,_frame): raise ChildBudgetStop("fixed isolated solver time budget")
    signal.signal(signal.SIGALRM,alarm);signal.signal(signal.SIGXCPU,alarm)
    resource.setrlimit(resource.RLIMIT_CPU,(320,321))
    resource.setrlimit(resource.RLIMIT_AS,(1073741824,1073741824))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0));resource.setrlimit(resource.RLIMIT_FSIZE,(8<<20,8<<20))
    try:
        path=Path(args.input)
        need(path==ROOT/"actual_one"/"solver_request"/"INPUT.json","one fixed current child request")
        raw=regular(path,262144);READ_BYTES+=len(raw);READ_CALLS+=1;need(sha(raw)==args.input_sha256,"whole child request")
        CFG=parse(raw)
        need(CFG["schema"]=="N8.fixed-four-policy-child-input.v1" and
             CFG["task_root"]==str(ROOT) and CFG["private_tmp"]==str(ROOT/"tmp") and
             CFG["target_labels"]==["joint_catalog_winner","mean_preferred_witness","ndu_preferred_witness","resource_catalog_tie_reference"],
             "one frozen target family")
        entries=[line[3:] for line in Path("/proc/self/cgroup").read_text("ascii").splitlines() if line.startswith("0::")]
        need(len(entries)==1 and ".." not in Path(entries[0]).parts,"one own cgroup")
        GROUP=Path("/sys/fs/cgroup")/entries[0].lstrip("/")
        need(str(GROUP)==CFG["parent_cgroup_directory"] and sorted(os.sched_getaffinity(0))==[5] and
             os.getpriority(os.PRIO_PROCESS,0)==15 and
             {n:(GROUP/n).read_text("ascii").strip() for n in ("cpu.max","memory.max","memory.swap.max")}==
             {"cpu.max":"100000 100000","memory.max":"2147483648","memory.swap.max":"0"},
             "same parent CPU placement and resource envelope")
        need(math.isfinite(CFG["parent_start_monotonic"]) and 0<CFG["parent_start_monotonic"]<=START,
             "real inherited whole-task monotonic origin")
        temporary=ROOT/"tmp";info=temporary.lstat();space=os.statvfs(temporary)
        need(os.environ.get("TMPDIR")==str(temporary) and temporary.resolve()==temporary and
             stat.S_ISDIR(info.st_mode) and info.st_uid==os.geteuid() and stat.S_IMODE(info.st_mode)==0o700 and
             space.f_bavail*space.f_frsize>=512<<20 and space.f_favail>=128,
             "owned private TMP and capacity before numerical imports")
        import tempfile
        tempfile.tempdir=None;need(Path(tempfile.gettempdir())==temporary,"private numeric temporary files")
        for name in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","NUMEXPR_NUM_THREADS","VECLIB_MAXIMUM_THREADS"):
            need(os.environ.get(name)=="1","one numerical library thread")
        OUTPUT=ROOT/"actual_one"/"solver_child";OUTPUT.mkdir(exist_ok=False)
        READS[str(path)]=dict(path=str(path),bytes=len(raw),sha256=sha(raw))
        signal.setitimer(signal.ITIMER_REAL,max(0.01,420-(time.monotonic()-START)))
        need(Path(CFG["source"]["path"])==Path(__file__).resolve(),"one child source")
        read(CFG["source"])
        need(Path(sys.executable).resolve(strict=True)==Path(CFG["python"]["path"]).resolve(strict=True),
             "fixed private installed solver interpreter")
        read(dict(CFG["python"],path=str(Path(CFG["python"]["path"]).resolve(strict=True))))
        core=library("dynamic_policy_event_core",read(CFG["core"]),CFG["core"]["path"])
        seed_raw=read(CFG["checkpoint"]);origin_raw=read(CFG["origin"]);layout=parse(read(CFG["layout"]))
        trees=[parse(read(pin)) for pin in CFG["trees"]]
        result=solve(core,trees,seed_raw,origin_raw,layout)
        for pin in tuple(READS.values()): read(pin)
        code=0
    except BaseException as failure:
        error=dict(type=type(failure).__name__,message=str(failure),traceback=traceback.format_exc()[-16000:])
    finally:
        PUBLISHING=True
        signal.setitimer(signal.ITIMER_REAL,max(0.01,460-(time.monotonic()-START)))
        if OUTPUT is not None:
            try:
                r=write("RESULT.json",dict(schema="N8.fixed-four-policy-child-result.v1",
                    status="complete" if code==0 else "failed",exit_code=code,error=error,targets=result,
                    progress=PROGRESS,whole_parent_cgroup_cpu_seconds=cpu(),
                    child_process_cpu_seconds=time.process_time(),wall_seconds=time.monotonic()-START,
                    raw_encoder_forwards=0,model_calls=0,VJP_calls=0,
                    source_and_input_readset=list(READS.values()),
                    explicit_input_bytes_read=READ_BYTES,explicit_input_read_calls=READ_CALLS,
                    proposal_only=True))
                m=write("MANIFEST.json",dict(schema="N8.fixed-four-policy-child-manifest.v1",
                    status="complete" if code==0 else "failed",exit_code=code,
                    result=r,files=list(FILES),progress=PROGRESS,original_failed_prefix_retained=True))
                print(canonical(dict(status="complete" if code==0 else "failed",result=r,manifest=m)).decode().strip(),flush=True)
            except BaseException as publication_error:
                print(json.dumps(dict(publication_failed=str(publication_error),error=error,original_exit=code)),flush=True);code=code or 1
        else:
            print(json.dumps(dict(admission_failed_before_child_output=True,error=error)),flush=True)
        signal.setitimer(signal.ITIMER_REAL,0)
    return code

if __name__=="__main__":
    raise SystemExit(main())
