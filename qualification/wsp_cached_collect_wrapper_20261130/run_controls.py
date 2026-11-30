"""One bounded CPU qualification of public manufactured cached-evaluation controls."""
import hashlib,json,os,platform,resource,signal,subprocess,sys,time,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def pin(raw):return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def canonical(x):return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()
def protocol():
    p=json.loads((ROOT/"PROTOCOL.json").read_bytes())
    for name,expected in p["source_files"].items():
        if pin((ROOT/name).read_bytes())!=expected:raise ValueError("fixed source "+name)
    return p
def child():
    p=protocol()
    for name,spec in p["dependencies"].items():
        if pin((ROOT/name).read_bytes())!={k:spec[k] for k in ("bytes","sha256")}:raise ValueError("public dependency "+name)
    import numpy,torch,unittest,test_decorated_collect as controls
    start=time.monotonic();cpu=time.process_time()
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(controls))
    records=controls.DecoratedCollectControls.work_records
    out={"schema":"hepta-manufactured-decorated-collect-controls-v3","status":"PASS" if result.wasSuccessful() else "FAIL",
        "tests_run":result.testsRun,"errors":len(result.errors),"failures":len(result.failures),
        "python":platform.python_version(),"numpy":numpy.__version__,"torch":str(torch.__version__),
        "work_records":records,"wrapper_observation":controls.DecoratedCollectControls.wrapper_observation,"cpu_seconds":time.process_time()-cpu,"wall_seconds":time.monotonic()-start,
        "manufactured_head_calls_completed":sum(x.get("head_calls_completed",0) for x in records),
        "manufactured_rank_calls_completed":sum(x.get("rank_calls_completed",0) for x in records),
        "manufactured_rank_score_entries_completed":sum(x.get("rank_score_entries_completed",0) for x in records),
        "private_models_or_data_read":False,"actual_model_forwards":0,"actual_encoder_forwards":0,
        "actual_optimizer_updates":0,"scientific_worlds":0,"production_adoption":False}
    with (ROOT/"CONTROL_RESULT.json").open("xb") as h:h.write(canonical(out));h.flush();os.fsync(h.fileno())
    print(json.dumps({k:v for k,v in out.items() if k!="work_records"},sort_keys=True),flush=True)
    raise SystemExit(0 if result.wasSuccessful() and result.testsRun==2 else 2)
def owner():
    begin=time.monotonic();cpu=time.process_time();p=protocol()
    sources=[]
    for name,spec in p["dependencies"].items():
        request=urllib.request.Request("https://raw.githubusercontent.com/TrillionniumFoundation/hepta-private-ci/"+spec["commit"]+"/"+spec["path"],
            headers={"User-Agent":"hepta-decorated-collect-public-controls"})
        with urllib.request.urlopen(request,timeout=20) as stream:raw=stream.read(65537)
        if pin(raw)!={k:spec[k] for k in ("bytes","sha256")}:raise ValueError("complete public dependency "+name)
        with (ROOT/name).open("xb") as h:h.write(raw)
        sources.append({"name":name,**pin(raw)})
    before=resource.getrusage(resource.RUSAGE_CHILDREN);start=time.monotonic();timed=False
    def limits():
        resource.setrlimit(resource.RLIMIT_CPU,(30,31));resource.setrlimit(resource.RLIMIT_AS,(4<<30,4<<30))
        os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",PYTHONHASHSEED="0",OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",WSP_PUBLIC_CLASS_EXCERPT=str(ROOT/"CLASS_EXCERPT.control.py"))
    with (ROOT/"CONTROL_STDOUT.log").open("xb") as stdout,(ROOT/"CONTROL_STDERR.log").open("xb") as stderr:
        process=subprocess.Popen([sys.executable,"-B",str(ROOT/"run_controls.py"),"--child"],cwd=ROOT,
            stdout=stdout,stderr=stderr,env=env,start_new_session=True,preexec_fn=limits)
        try:process.wait(timeout=45)
        except subprocess.TimeoutExpired:timed=True;os.killpg(process.pid,signal.SIGKILL);process.wait()
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    child_cpu=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime;wall=time.monotonic()-start
    result_path=ROOT/"CONTROL_RESULT.json"
    value=json.loads(result_path.read_bytes()) if result_path.is_file() else None
    gate=not timed and child_cpu<=30 and wall<=45
    passed=process.returncode==0 and gate and value is not None and value["status"]=="PASS" and value["tests_run"]==2
    receipt={"schema":"hepta-decorated-collect-controls-owner-v3","status":"QUALIFIED" if passed else "FAILED_RETAINED_PREFIX",
        "commit":subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
        "protocol":pin((ROOT/"PROTOCOL.json").read_bytes()),"dependencies":sources,
        "returncode":process.returncode,"timed_out":timed,"cost_gate_pass":gate,
        "full_child_cpu_seconds":child_cpu,"child_wall_seconds":wall,
        "whole_owner_cpu_seconds":time.process_time()-cpu+child_cpu,"whole_owner_wall_seconds":time.monotonic()-begin,
        "result":pin(result_path.read_bytes()) if result_path.is_file() else None,
        "private_models_or_data_read":False,"actual_model_forwards":0,"actual_optimizer_updates":0}
    protocol()
    with (ROOT/"OWNER_RECEIPT.json").open("xb") as h:h.write(canonical(receipt));h.flush();os.fsync(h.fileno())
    print(json.dumps(receipt,sort_keys=True),flush=True)
    print((ROOT/"CONTROL_STDOUT.log").read_text(),end="",flush=True)
    print((ROOT/"CONTROL_STDERR.log").read_text(),end="",file=sys.stderr,flush=True)
    raise SystemExit(0 if passed else 2)
if __name__=="__main__":
    child() if sys.argv[1:]==["--child"] else owner()
