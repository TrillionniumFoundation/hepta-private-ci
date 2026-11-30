"""One actual-runtime CPU-only regression; no private checkpoint or original data."""
import hashlib,json,os,platform,resource,signal,subprocess,sys,time,traceback
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def canonical(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def write(name,value):
    with (ROOT/name).open("xb") as h:h.write(canonical(value));h.flush();os.fsync(h.fileno())
def verify():
    p=json.loads((ROOT/"ACTUAL_PROTOCOL.json").read_bytes())
    for name,expected in p["files"].items():
        if pin((ROOT/name).read_bytes())!=expected:raise ValueError("pinned complete source "+name)
    return p
def child():
    verify();started=time.monotonic();cpu=time.process_time()
    import numpy,torch,unittest,test_decorated_collect as controls
    if (platform.python_version()!="3.14.4" or numpy.__version__!="2.4.1"
            or str(torch.__version__)!="2.11.0+rocm7.13.0" or torch.cuda.is_initialized()):
        raise ValueError("fixed actual CPU runtime; no CUDA initialization")
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(controls))
    records=controls.DecoratedCollectControls.work_records
    counts={key:sum(x.get(key,0) for x in records) for key in
        ("head_calls_completed","head_rows_completed","rank_calls_completed","rank_score_entries_completed")}
    passed=result.wasSuccessful() and result.testsRun==2 and not torch.cuda.is_initialized()
    wrapper_file=Path(torch.utils._contextlib.__file__)
    out={"schema":"hepta-actual-runtime-decorated-collect-controls-v3","status":"PASS" if passed else "FAIL",
        "tests_run":result.testsRun,"errors":len(result.errors),"failures":len(result.failures),
        "profile":{"python":platform.python_version(),"numpy":numpy.__version__,
            "torch":str(torch.__version__),"hip":torch.version.hip,"device":"cpu",
            "cuda_initialized":torch.cuda.is_initialized(),
            "contextlib_source":pin(wrapper_file.read_bytes())},
        "work_records":records,"wrapper_observation":controls.DecoratedCollectControls.wrapper_observation,
        "manufactured_counts":counts,"body_cpu_seconds":time.process_time()-cpu,
        "body_wall_seconds":time.monotonic()-started,"old_control_groups_repeated":0,
        "private_models_or_data_read":False,"actual_model_forwards":0,"actual_encoder_forwards":0,
        "actual_optimizer_updates":0,"scientific_worlds":0,"existing_CCA_refitted":False}
    verify();write("CONTROL_RESULT.json",out)
    print(json.dumps({k:v for k,v in out.items() if k!="work_records"},sort_keys=True),flush=True)
    raise SystemExit(0 if passed else 2)
def owner():
    begin=time.monotonic();cpu=time.process_time();p=verify()
    write("STARTED.json",{"schema":"hepta-create-once-actual-wrapper-regression-v3",
        "protocol":pin((ROOT/"ACTUAL_PROTOCOL.json").read_bytes()),"pid":os.getpid()})
    before=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.monotonic();timed=False
    def limits():
        resource.setrlimit(resource.RLIMIT_CPU,(30,31))
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",PYTHONHASHSEED="0",OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1",
        WSP_PUBLIC_CLASS_EXCERPT=str(ROOT/"CLASS_EXCERPT.control.py"))
    with (ROOT/"CONTROL_STDOUT.log").open("xb") as stdout,(ROOT/"CONTROL_STDERR.log").open("xb") as stderr:
        process=subprocess.Popen([sys.executable,"-B",str(ROOT/"actual_owner.py"),"--child"],cwd=ROOT,
            stdout=stdout,stderr=stderr,env=env,start_new_session=True,preexec_fn=limits)
        try:process.wait(timeout=45)
        except subprocess.TimeoutExpired:timed=True;os.killpg(process.pid,signal.SIGKILL);process.wait()
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    child_cpu=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime;wall=time.monotonic()-start
    rp=ROOT/"CONTROL_RESULT.json";value=json.loads(rp.read_bytes()) if rp.is_file() else None
    gate=not timed and child_cpu<=30 and wall<=45
    passed=(process.returncode==0 and gate and value is not None
        and value["status"]=="PASS" and value["tests_run"]==2
        and value["manufactured_counts"]=={"head_calls_completed":16,"head_rows_completed":440,
            "rank_calls_completed":6,"rank_score_entries_completed":112000})
    receipt={"schema":"hepta-actual-wrapper-regression-owner-v3","status":"QUALIFIED" if passed else "FAILED_RETAINED_PREFIX",
        "protocol":pin((ROOT/"ACTUAL_PROTOCOL.json").read_bytes()),"returncode":process.returncode,
        "timed_out":timed,"cost_gate_pass":gate,"full_child_cpu_seconds":child_cpu,"child_wall_seconds":wall,
        "whole_owner_cpu_seconds":time.process_time()-cpu+child_cpu,"whole_owner_wall_seconds":time.monotonic()-begin,
        "result":pin(rp.read_bytes()) if rp.is_file() else None,
        "stdout":pin((ROOT/"CONTROL_STDOUT.log").read_bytes()),"stderr":pin((ROOT/"CONTROL_STDERR.log").read_bytes()),
        "private_models_or_data_read":False,"actual_model_forwards":0,"actual_optimizer_updates":0,
        "old_control_groups_repeated":0}
    verify();write("OWNER_RECEIPT.json",receipt)
    print(json.dumps(receipt,sort_keys=True),flush=True)
    print((ROOT/"CONTROL_STDOUT.log").read_text(),end="",flush=True)
    print((ROOT/"CONTROL_STDERR.log").read_text(),end="",file=sys.stderr,flush=True)
    raise SystemExit(0 if passed else 2)
if __name__=="__main__":child() if sys.argv[1:]==["--child"] else owner()
