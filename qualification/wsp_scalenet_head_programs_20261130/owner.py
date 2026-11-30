"""One bounded actual-environment deterministic array qualification; no Torch import."""
import hashlib,importlib.metadata,json,os,platform,resource,signal,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def canonical(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def save(name,value):
    with (ROOT/name).open("xb") as h:h.write(canonical(value));h.flush();os.fsync(h.fileno())
def verify(expected):
    raw=(ROOT/"PROTOCOL.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError("frozen protocol SHA")
    p=json.loads(raw)
    for name,want in p["files"].items():
        if pin((ROOT/name).read_bytes())!=want:raise ValueError("pinned complete source "+name)
    return p
def child(expected):
    verify(expected);started=time.monotonic();cpu=time.process_time()
    import numpy,unittest,test_head_programs as controls
    profile={"python":platform.python_version(),"numpy":numpy.__version__,
             "torch_distribution":importlib.metadata.version("torch"),"torch_imported":"torch" in sys.modules}
    if profile!={"python":"3.14.4","numpy":"2.4.1","torch_distribution":"2.11.0+rocm7.13.0","torch_imported":False}:
        raise ValueError("fixed actual interpreter array-only profile")
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(controls))
    records=controls.ProgramControls.work_records
    keys=("svd_calls_attempted","svd_calls_completed","candidates_materialized",
          "correlation_products_completed","aligned_head_products_completed",
          "rotation_products_completed","orthogonality_products_completed",
          "weight_norms_completed","neural_forwards","gradient_steps","objective_evaluations")
    counts={key:sum(x.get(key,0) for x in records) for key in keys}
    passed=(result.wasSuccessful() and result.testsRun==3 and "torch" not in sys.modules
        and counts["svd_calls_attempted"]==3 and counts["svd_calls_completed"]==2
        and counts["candidates_materialized"]==30 and counts["neural_forwards"]==0
        and counts["gradient_steps"]==0 and counts["objective_evaluations"]==0)
    out={"schema":"hepta-finite-head-programs-manufactured-controls-v1",
         "status":"PASS" if passed else "FAIL","tests_run":result.testsRun,
         "failures":len(result.failures),"errors":len(result.errors),"profile":profile,
         "counts":counts,"work_records":records,"body_cpu_seconds":time.process_time()-cpu,
         "body_wall_seconds":time.monotonic()-started,
         "actual_weights_or_data":False,"actual_model_forwards":0,"gpu_calls":0,
         "candidate_quality_evaluated":False,"prior_controls_repeated":0}
    verify(expected);save("CONTROL_RESULT.json",out)
    print(json.dumps({k:v for k,v in out.items() if k!="work_records"},sort_keys=True),flush=True)
    raise SystemExit(0 if passed else 2)
def owner(expected):
    start=time.monotonic();cpu=time.process_time();verify(expected)
    save("STARTED.json",{"schema":"hepta-create-once-head-programs-control-v1","protocol_sha256":expected,"pid":os.getpid()})
    before=resource.getrusage(resource.RUSAGE_CHILDREN);child_start=time.monotonic();timed=False
    def limits():
        resource.setrlimit(resource.RLIMIT_CPU,(20,21))
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",PYTHONHASHSEED="0",OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMEXPR_NUM_THREADS="1")
    with (ROOT/"STDOUT.log").open("xb") as stdout,(ROOT/"STDERR.log").open("xb") as stderr:
        process=subprocess.Popen([sys.executable,"-B",str(ROOT/"owner.py"),"--child",expected],
            cwd=ROOT,stdout=stdout,stderr=stderr,env=env,preexec_fn=limits,start_new_session=True)
        try:process.wait(timeout=30)
        except subprocess.TimeoutExpired:timed=True;os.killpg(process.pid,signal.SIGKILL);process.wait()
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu_child=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime;wall=time.monotonic()-child_start
    rp=ROOT/"CONTROL_RESULT.json";value=json.loads(rp.read_bytes()) if rp.is_file() else None
    gate=not timed and cpu_child<=20 and wall<=30
    passed=process.returncode==0 and gate and value is not None and value["status"]=="PASS"
    out={"schema":"hepta-head-programs-manufactured-owner-v1","status":"QUALIFIED" if passed else "FAILED_RETAINED",
         "protocol_sha256":expected,"returncode":process.returncode,"timed_out":timed,"cost_gate_pass":gate,
         "full_child_cpu_seconds":cpu_child,"child_wall_seconds":wall,
         "whole_owner_cpu_seconds":time.process_time()-cpu+cpu_child,"whole_owner_wall_seconds":time.monotonic()-start,
         "result":pin(rp.read_bytes()) if rp.is_file() else None,
         "stdout":pin((ROOT/"STDOUT.log").read_bytes()),"stderr":pin((ROOT/"STDERR.log").read_bytes()),
         "actual_weights_or_data":False,"actual_model_forwards":0,"gpu_calls":0,"prior_controls_repeated":0}
    verify(expected);save("OWNER_RECEIPT.json",out)
    print(json.dumps(out,sort_keys=True),flush=True)
    print((ROOT/"STDOUT.log").read_text(),end="",flush=True)
    print((ROOT/"STDERR.log").read_text(),end="",file=sys.stderr,flush=True)
    raise SystemExit(0 if passed else 2)
if __name__=="__main__":
    if len(sys.argv)!=3 or sys.argv[1]not in ("--child","--owner"):raise ValueError("one frozen role/protocol")
    child(sys.argv[2]) if sys.argv[1]=="--child" else owner(sys.argv[2])
